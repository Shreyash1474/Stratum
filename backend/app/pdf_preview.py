"""Bounded raster-only preview; never return original PDF as inline content."""
import os
import re
import struct
import subprocess
import tempfile
import threading
from pathlib import Path

MAX_PAGE=500
MAX_DIMENSION=1400
_slots=threading.BoundedSemaphore(1)

class PreviewError(Exception):
    def __init__(self,status,message):
        super().__init__(message)
        self.status=status

def render_pdf_page(data,page):
    if not 1<=page<=MAX_PAGE:
        raise PreviewError(422,"Preview page must be between 1 and 500")
    if len(data)>10*1024*1024 or not data.startswith(b"%PDF-"):
        raise PreviewError(422,"PDF preview unavailable for this file")
    if not _slots.acquire(blocking=False):
        raise PreviewError(503,"PDF preview busy; retry shortly")
    try:
        with tempfile.TemporaryDirectory(prefix="stratum-preview-") as tmp:
            src=Path(tmp)/"source.pdf";src.write_bytes(data)
            out=Path(tmp)/"page"
            env={**os.environ,"LC_ALL":"C"}
            try:
                info=subprocess.run(["pdfinfo",str(src)],stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,
                                    check=True,timeout=5,env=env)
                match=re.search(rb"^Pages:\s+(\d+)\s*$",info.stdout,re.M)
                if not match:raise PreviewError(422,"PDF page count unavailable")
                pages=int(match.group(1))
                if page>pages:raise PreviewError(422,"Page is outside the PDF")
                subprocess.run(["pdftoppm","-f",str(page),"-l",str(page),"-scale-to",str(MAX_DIMENSION),
                                "-singlefile","-png",str(src),str(out)],stdout=subprocess.DEVNULL,
                               stderr=subprocess.DEVNULL,check=True,timeout=12,env=env)
                image=out.with_suffix(".png")
                if not 24<=image.stat().st_size<=8*1024*1024:
                    raise PreviewError(422,"PDF preview exceeds output limit")
                raw=image.read_bytes()
                if raw[:8]!=b"\x89PNG\r\n\x1a\n" or max(struct.unpack(">II",raw[16:24]))>MAX_DIMENSION:
                    raise PreviewError(422,"Invalid raster output")
                return pages,raw
            except (subprocess.SubprocessError,OSError):
                raise PreviewError(422,"PDF page could not be rendered") from None
    finally:
        _slots.release()
