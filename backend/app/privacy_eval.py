"""Frozen synthetic exact-span benchmark, including negatives and challenging variants."""
import json
from collections import Counter
from time import perf_counter
from app.privacy import detect_many,TYPES,VERSION,MODEL

FIXTURES=[
 ("Email: staff@example.invalid; phone: +91 00000 12345.",[("email","staff@example.invalid"),("phone","+91 00000 12345")]),
 ("Alice Morgan spoke with Daniel Rivera.",[("person","Alice Morgan"),("person","Daniel Rivera")]),
 ("National ID: DEMO-12345. Bank account: 000012345678.",[("government_id","DEMO-12345"),("bank_account","000012345678")]),
 ("Card test value 4111 1111 1111 1111.",[("payment_card","4111 1111 1111 1111")]),
 ("Employee ID: EMP-TEST42; medical record ID: MR-TEST19.",[("custom_id","EMP-TEST42"),("custom_id","MR-TEST19")]),
 ("Contract CON-2026-001 expires 2027-01-01. Revenue INR 1200000.",[]),
 ("Invalid check digit 4111 1111 1111 1112. Order INV-12345.",[]),
 ("Contact support (at) example (dot) invalid.",[("email","support (at) example (dot) invalid")]),
 ("The package arrived in London.",[]),
 ("Aadhaar: 0000 1111 2222. Telephone: 000-555-0100.",[("government_id","0000 1111 2222"),("phone","000-555-0100")]),
 ("Reference 000-55-0100.",[]),
 ("The employee listed their name as Morgan.",[("person","Morgan")]),
]
def evaluate():
    start=perf_counter()
    predictions=detect_many([s for s,_ in FIXTURES])
    tp=Counter();fp=Counter();fn=Counter();errors=[]
    for i,((source,labels),hits) in enumerate(zip(FIXTURES,predictions)):
        gold={(k,source.index(v),source.index(v)+len(v)) for k,v in labels}
        got={(h.kind,h.start,h.end) for h in hits}
        for k,_,_ in got&gold:tp[k]+=1
        for k,_,_ in got-gold:fp[k]+=1
        for k,_,_ in gold-got:fn[k]+=1
        # Record synthetic fixture indices and offsets, not raw values.
        errors.append({"fixture":i,"false_positives":sorted(got-gold),"false_negatives":sorted(gold-got)})
    def metrics(a,b,c):
        return dict(tp=a,fp=b,fn=c,precision=a/(a+b) if a+b else None,recall=a/(a+c) if a+c else None,f1=2*a/(2*a+b+c) if 2*a+b+c else None)
    return {"dataset":"stratum-privacy-synthetic-v1","synthetic":True,"rules":VERSION,"model":MODEL,
            "documents":len(FIXTURES),"elapsed_ms":(perf_counter()-start)*1000,
            "metrics":{"all":metrics(sum(tp.values()),sum(fp.values()),sum(fn.values())),**{k:metrics(tp[k],fp[k],fn[k]) for k in TYPES}},"errors":errors}
if __name__=="__main__":print(json.dumps(evaluate(),indent=2))
