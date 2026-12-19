"""Bounded, source-aware parsers. OCR and malware scanning are not included in Batch 1."""
import csv
import io
import zipfile
import shutil
import subprocess
import tempfile
from pathlib import Path
from html.parser import HTMLParser
from docx import Document
from openpyxl import load_workbook
from pypdf import PdfReader

class TextHTMLParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts = []
        self.hidden = 0
    def handle_starttag(self, tag, attrs):
        if tag in {"script", "style"}:
            self.hidden += 1
    def handle_endtag(self, tag):
        if tag in {"script", "style"} and self.hidden:
            self.hidden -= 1
    def handle_data(self, data):
        if not self.hidden and data.strip():
            self.parts.append(data.strip())

FORMATS = {".pdf", ".docx", ".xlsx", ".csv", ".txt", ".md", ".html"}
MAX_BYTES = 10 * 1024 * 1024
MAX_CHARS = 1_000_000
MAX_SECTIONS = 4000

def validate(filename: str, data: bytes) -> str:
    ext = Path(filename).suffix.lower()
    if ext not in FORMATS:
        raise ValueError("Unsupported file extension")
    if not data or len(data) > MAX_BYTES:
        raise ValueError("File must contain 1 byte to 10 MiB")
    if ext == ".pdf" and not data.startswith(b"%PDF-"):
        raise ValueError("Invalid PDF signature")
    if ext in {".docx", ".xlsx"}:
        try:
            with zipfile.ZipFile(io.BytesIO(data)) as archive:
                members = archive.infolist()
                if len(members) > 2000 or sum(m.file_size for m in members) > 50 * 1024 * 1024:
                    raise ValueError("Office archive exceeds expanded size limit")
                expected = "word/document.xml" if ext == ".docx" else "xl/workbook.xml"
                if expected not in archive.namelist() or "[Content_Types].xml" not in archive.namelist():
                    raise ValueError("Incorrect Office file type")
                if any(m.flag_bits & 1 for m in members):
                    raise ValueError("Encrypted archives not supported")
        except zipfile.BadZipFile as e:
            raise ValueError("Invalid Office container") from e
    if ext in {".csv", ".txt", ".md", ".html"}:
        decoded = data.decode("utf-8-sig")
        if "\x00" in decoded:
            raise ValueError("Binary content is not accepted as text")
    return ext[1:]

def ocr_page(data: bytes, page_number: int) -> str:
    if not shutil.which("pdftoppm") or not shutil.which("tesseract"):
        raise ValueError("OCR tools unavailable")
    with tempfile.TemporaryDirectory(prefix="stratum-ocr-") as temp:
        source=Path(temp)/"source.pdf"
        source.write_bytes(data)
        prefix=Path(temp)/"page"
        subprocess.run(["pdftoppm","-f",str(page_number),"-l",str(page_number),
                        "-singlefile","-scale-to","1800","-png",str(source),str(prefix)],
                       check=True,timeout=25,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        process=subprocess.run(["tesseract",str(prefix)+".png","stdout","-l","eng","--psm","6"],
                               check=True,timeout=25,capture_output=True,text=True,
                               env={**__import__("os").environ,"OMP_THREAD_LIMIT":"1"})
        return process.stdout.strip()

def parse(filename: str, data: bytes) -> list[tuple[str,str]]:
    kind = validate(filename, data)
    sections = []
    total = 0
    def add(locator, content):
        nonlocal total
        content = str(content).strip()
        if not content:
            return
        total += len(content)
        if total > MAX_CHARS or len(sections) >= MAX_SECTIONS:
            raise ValueError("Document exceeds extraction limits")
        sections.append((str(locator)[:300], content))
    if kind == "pdf":
        reader = PdfReader(io.BytesIO(data))
        if reader.is_encrypted or len(reader.pages) > 150:
            raise ValueError("Encrypted or oversized PDF")
        ocr_count=0
        for i, page in enumerate(reader.pages, 1):
            content=(page.extract_text() or "").strip()
            if not content:
                ocr_count+=1
                if ocr_count>10:
                    raise ValueError("OCR page limit exceeded")
                content=ocr_page(data,i)
                if content:
                    add(f"Page {i} (OCR)",content)
            else:
                add(f"Page {i}",content)
    elif kind == "docx":
        doc = Document(io.BytesIO(data))
        for i, p in enumerate(doc.paragraphs, 1):
            add(f"Paragraph {i} / {p.style.name}", p.text)
        for i, table in enumerate(doc.tables, 1):
            for n, row in enumerate(table.rows, 1):
                add(f"Table {i}, row {n}", " | ".join(cell.text for cell in row.cells))
    elif kind == "xlsx":
        workbook = load_workbook(io.BytesIO(data), read_only=True, data_only=False, keep_links=False)
        try:
            from openpyxl.utils import get_column_letter
            for sheet in workbook:
                if (sheet.max_column or 0) > 150 or (sheet.max_row or 0) > 4000:
                    raise ValueError("Worksheet exceeds row or column limits")
                for i, row in enumerate(sheet.iter_rows(max_col=sheet.max_column or 150, max_row=sheet.max_row or 4000, values_only=True), 1):
                    cells = [f"{get_column_letter(j)}{i}={v}" for j,v in enumerate(row,1) if v is not None]
                    if cells:
                        add(f"{sheet.title}!A{i}:{get_column_letter(len(row))}{i}", " | ".join(cells))
        finally:
            workbook.close()
    elif kind == "csv":
        for i, row in enumerate(csv.reader(io.StringIO(data.decode("utf-8-sig"))), 1):
            add(f"CSV row {i}", " | ".join(f"column {j}={v}" for j,v in enumerate(row,1)))
    elif kind == "html":
        parser = TextHTMLParser()
        parser.feed(data.decode("utf-8-sig"))
        add("HTML body", "\n".join(parser.parts))
    else:
        for i, block in enumerate(data.decode("utf-8-sig").split("\n\n"), 1):
            add(f"Text block {i}", block)
    if not sections:
        raise ValueError("No extractable text; scanned PDF requires OCR")
    return sections
