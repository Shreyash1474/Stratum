"""Small original fictional two-page PDF, no third-party input."""
import struct

def sample_pdf():
    objects=[b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R 4 0 R] /Count 2 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 300 400] /Contents 5 0 R /Resources << /Font << /F1 7 0 R >> >> >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 300 400] /Contents 6 0 R /Resources << /Font << /F1 7 0 R >> >> >>"]
    for stream in (b"0 0 1 rg 20 20 100 100 re f BT /F1 12 Tf 20 360 Td (Fictional sample policy page one. Review the fictional rules annually.) Tj ET",b"1 0 0 rg 50 50 160 160 re f BT /F1 12 Tf 20 360 Td (Fictional sample policy page two. Review synthetic records quarterly.) Tj ET"):
        objects.append(b"<< /Length "+str(len(stream)).encode()+b" >>\nstream\n"+stream+b"\nendstream")
    objects.append(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>")
    data=b"%PDF-1.4\n";offsets=[0]
    for i,obj in enumerate(objects,1):
        offsets.append(len(data));data+=f"{i} 0 obj\n".encode()+obj+b"\nendobj\n"
    xref=len(data);data+=f"xref\n0 {len(offsets)}\n0000000000 65535 f \n".encode()
    for offset in offsets[1:]:data+=f"{offset:010} 00000 n \n".encode()
    return data+f"trailer\n<< /Size {len(offsets)} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode()

def main():
    from app.pdf_preview import render_pdf_page,PreviewError
    data=sample_pdf()
    n,a=render_pdf_page(data,1);m,b=render_pdf_page(data,2)
    assert n==m==2 and a!=b and max(struct.unpack(">II",a[16:24]))<=1400
    for raw,page in ((data,0),(data,3),(data,501),(b"not PDF",1),(b"%PDF-invalid",1)):
        try:render_pdf_page(raw,page)
        except PreviewError as exc:assert exc.status==422
        else:raise AssertionError("Invalid input accepted")
    print("PASS: two distinct PNG pages, dimensions, invalid PDF and out-of-range rejection")
if __name__=="__main__":main()
