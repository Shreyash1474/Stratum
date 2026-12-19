"""Generate reproducible fictional business facts; no real corporate data."""
import csv
import json
import sys
from pathlib import Path
from docx import Document
from openpyxl import Workbook
from reportlab.pdfgen import canvas

DEPARTMENTS={
    "Finance":["Quarterly report","Budget summary","Expense register","Forecast","Profit and loss"],
    "HR":["Employee handbook","Leave policy","Remote work policy","Reimbursement policy","Onboarding checklist"],
    "Legal":["Vendor agreement","NDA","Service level agreement","Renewal notice","Contract amendment"],
    "Procurement":["Vendor quotations","Supplier evaluation","Purchase order register","Procurement policy","Pricing comparison"],
    "Operations":["Standard procedure","Inventory record","Project status","Continuity plan","Performance report"],
    "Cybersecurity":["Information security policy","Incident response plan","Access control standard","Risk register","Data retention policy"],
    "Executive":["Management briefing","Board summary","Strategic plan","Business results","Cross department review"],
}
FORMATS=["pdf","docx","xlsx","csv","txt","md","html"]
def facts(dept,company,index):
    revenue=1_200_000*(index+1); previous=1_000_000*(index+1)
    expenses=800_000*(index+1)
    common={
      "Finance":[("Q2 revenue (INR)",previous),("Q3 revenue (INR)",revenue),("Q3 expenses (INR)",expenses),("Q3 operating profit (INR)",revenue-expenses),("Revenue growth (%)",20)],
      "HR":[("Annual leave days",24-index),("Remote work days per week",2),("Meal allowance INR",500),("Effective date","2026-10-01")],
      "Legal":[("Vendor","Fictional Nimbus Supply"),("Payment terms days",30+index*15),("Renewal date","2027-06-30"),("Notice period days",60)],
      "Procurement":[("Vendor A quote INR",100000*(index+1)),("Vendor B quote INR",115000*(index+1)),("Vendor A delivery days",10),("Vendor B delivery days",7)],
      "Operations":[("Units ordered",1000*(index+1)),("Units shipped",950*(index+1)),("Backlog units",50*(index+1)),("Service target (%)",95)],
      "Cybersecurity":[("Incident escalation","Notify security duty officer"),("Review interval days",90),("Retention days",365),("Access review owner","Security team")],
      "Executive":[("Q3 revenue INR",revenue),("Q3 operating profit INR",revenue-expenses),("Priority","Improve delivery and vendor governance"),("Review date","2026-12-01")]
    }
    return common[dept]
def generate(out: Path):
    out.mkdir(parents=True,exist_ok=True)
    manifest=[]
    for idx,company in enumerate(["Meridian Dynamics Group","Aster Vale Holdings"]):
        tenant=f"tenant-{idx+1}"
        for di,(dept,titles) in enumerate(DEPARTMENTS.items()):
            folder=out/tenant/dept
            folder.mkdir(parents=True,exist_ok=True)
            for n,title in enumerate(titles):
                ext=FORMATS[(di+n)%len(FORMATS)]
                doc_id=f"{tenant}-{dept.lower()}-{n+1:02}"
                path=folder/f"{doc_id}.{ext}"
                pairs=[("Document ID",doc_id),("Organization",company),("Title",title),
                       ("Classification","Fictional demonstration — not confidential"),("Version","1.0")]+facts(dept,company,idx)
                lines=[f"{k}: {v}" for k,v in pairs]
                if ext=="pdf":
                    pdf=canvas.Canvas(str(path))
                    for page,rows in enumerate([lines[:5],lines[5:]],1):
                        pdf.setFont("Helvetica-Bold",14);pdf.drawString(45,790,company)
                        pdf.setFont("Helvetica",11)
                        for j,line in enumerate(rows): pdf.drawString(45,755-j*24,line.replace("—","-"))
                        pdf.drawString(45,45,f"FICTIONAL DEMONSTRATION | Page {page}");pdf.showPage()
                    pdf.save()
                elif ext=="docx":
                    doc=Document();doc.add_heading(company,0);doc.add_heading(title,1)
                    doc.add_paragraph("FICTIONAL DEMONSTRATION")
                    table=doc.add_table(rows=0,cols=2)
                    for k,v in pairs:
                        row=table.add_row().cells;row[0].text=str(k);row[1].text=str(v)
                    doc.save(path)
                elif ext=="xlsx":
                    wb=Workbook();ws=wb.active;ws.title="Business facts";ws.append(["Metric","Value"])
                    for k,v in pairs: ws.append([k,v])
                    wb.save(path)
                elif ext=="csv":
                    with path.open("w",newline="",encoding="utf-8") as stream:
                        writer=csv.writer(stream);writer.writerow(["Metric","Value"]);writer.writerows(pairs)
                elif ext=="html":
                    from html import escape
                    path.write_text("<html><body><h1>FICTIONAL DEMONSTRATION</h1>"+"".join(f"<p>{escape(line)}</p>" for line in lines)+"</body></html>",encoding="utf-8")
                else:
                    path.write_text("FICTIONAL DEMONSTRATION\n\n"+"\n\n".join(lines),encoding="utf-8")
                manifest.append({"id":doc_id,"tenant":tenant,"department":dept,"classification":"demo","version":"1.0","path":str(path.relative_to(out)),"expected_facts":dict(pairs)})
    (out/"manifest.json").write_text(json.dumps(manifest,indent=2,ensure_ascii=False),encoding="utf-8")
    return manifest
if __name__=="__main__":
    print(f"Generated {len(generate(Path(sys.argv[1])))} fictional documents")
