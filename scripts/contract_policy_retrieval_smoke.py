"""Live regression for independently retrieved policy/contract clauses without inventing links."""
import argparse,secrets,tempfile
from pathlib import Path
from uuid import uuid4
import smoke
from smoke import Client
from index_smoke import account,ready
from batch1_finish_smoke import upload

smoke.BASE="http://127.0.0.1:37880/api/v1"
A="Contract title: Supplier Agreement A\nContract ID: CON-2026-001\nAudit rights: Annual independent security audit required.\nSecurity requirements: Encryption at rest required."
B="Contract title: Supplier Agreement B\nContract ID: CON-2026-002\nAudit rights: Quarterly security audit required."
P="Policy title: Vendor Security Policy\nPolicy ID: POL-SEC-009\nAudit requirements: Annual independent security audit required.\nSecurity requirements: Encryption at rest required."
Q="Which supplier contracts require security audits and what does the cybersecurity policy require?"
EXACT="What security audits does supplier contract CON-2026-001 require, and what additional requirements are specified by cybersecurity policy POL-SEC-009?"

def main():
    parser=argparse.ArgumentParser();parser.add_argument("--generation",action="store_true");args=parser.parse_args()
    a,b=account(),account();member=Client();docs=[];conversations=[]
    email=f"compound-{uuid4().hex}@example.com"
    token=a.request("/organizations/invitations","POST",{"email":email},201)["token"]
    member.request("/auth/accept-invite","POST",{"email":email,"password":secrets.token_urlsafe(24),"token":token},201)
    def add(owner,name,source,visibility="organization"):
        with tempfile.TemporaryDirectory() as d:
            file=Path(d)/(name+".txt");file.write_text(source)
            ident=upload(owner,file,visibility=visibility)["id"];docs.append((owner,ident));ready(owner,ident);return ident
    def search(q,**scope):
        r=member.request("/intelligence/retrieve","POST",{"query":q,"workflow":"multi_hop","allow_external":False,**scope},timeout=90)
        t=r["advanced_trace"]
        assert t["branch_count"]<=7
        assert not {e["document_id"] for e in r["evidence"]}&{foreign,private,noise}
        return r,t
    try:
        x=add(a,"supplier-a",A);y=add(a,"supplier-b",B);p=add(a,"vendor-policy",P)
        foreign=add(b,"foreign-policy",P+"\nForeign only marker.")
        private=add(a,"private-policy",P+"\nPrivate only marker.","private")
        noise=add(a,"privacy-distractor","Employee contact directory\nEmail: staff@example.invalid\nContract Reference: CON-2026-001\nSupplier contracts require security audits and cybersecurity policy requirements.")

        for q in (Q,EXACT):
            r,t=search(q)
            expected={x,y,p} if q==Q else {x,p}
            assert expected<={e["document_id"] for e in r["evidence"]},t
            assert t["coverage"]["covered_groups"]==2 and t["coverage"]["status"]=="partial",t
            assert t["coverage"]["relationship_incomplete"] and not t["links"],t
        r,t=search(EXACT,document_id=x)
        assert t["coverage"]["covered_groups"]==1 and not t["links"],t
        print("PASS: independent contract and policy evidence, two explicit identifiers, absent link remains partial, scope and ACL intact")
        if args.generation:
            a.request("/organizations/generation-policy","PUT",{"allowed":True})
            r=member.request("/chat","POST",{"query":Q,"advanced_query":True,"allow_external":True},timeout=180)
            conversations.append(r["conversation_id"])
            print("Hosted result:",r["status"],r["answer"],r.get("limitations"),flush=True)
            assert r["status"]=="partially_answered",r["status"]
            assert {x,y,p}<={e["document_id"] for e in r["citations"]}
            assert not {noise,foreign,private}&{e["document_id"] for e in r["evidence_supplied"]}
            assert r["usage"].get("total_tokens",0)>0
            print("PASS: actual hosted answer cites all independent sources, omitted unrelated PII, unverified relationship remains partial")
        link=add(a,"linked-contract",A.replace("CON-2026-001","CON-2026-003")+"\nThis contract is governed by policy POL-SEC-009.")
        r,t=search("Which supplier contract CON-2026-003 requires security audits and what does the cybersecurity policy require?")
        assert any(l["verified"] and l["selected"] for l in t["links"]),t
        assert {link,p}<={e["document_id"] for e in r["evidence"]},t
        print("PASS: genuine explicit reference still traversed and selected")
    finally:
        if args.generation:a.request("/organizations/generation-policy","PUT",{"allowed":False})
        for cid in conversations:member.request("/conversations/"+cid,"DELETE")
        for owner,ident in reversed(docs):owner.request("/documents/"+ident,"DELETE")
        for c in (a,b,member):c.request("/auth/logout","POST")
    print("GROUP 3F1A CONTRACT POLICY RETRIEVAL ACCEPTANCE PASSED")
if __name__=="__main__":main()
