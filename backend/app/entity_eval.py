"""Small frozen synthetic exact-span benchmark; not a general NER accuracy claim."""
import json
from collections import defaultdict
from time import perf_counter
from app.entities import pipeline,extract,MODEL,RULES,GENERAL,TYPES

# Explicit expected strings are unique within each example. Only the supported ontology is scored.
FIXTURES=[
 ("Alice Morgan joined Meridian Dynamics Group in London.",[("person","Alice Morgan"),("organization","Meridian Dynamics Group"),("location","London")]),
 ("On January 15, 2026, Daniel Rivera visited Paris.",[("date","January 15, 2026"),("person","Daniel Rivera"),("location","Paris")]),
 ("The meeting between Priya Shah and Atlas Systems took place in Mumbai.",[("person","Priya Shah"),("organization","Atlas Systems"),("location","Mumbai")]),
 ("Invoice INV-946 and purchase order PO-843 reference supplier SUP-43.",[("invoice_id","INV-946"),("purchase_order_id","PO-843"),("supplier_id","SUP-43")]),
 ("Contract CON-2028-002 applies under POL-SEC-011. Effective date: 2028-01-01. Expiration date: 2029-01-01.",[("contract_id","CON-2028-002"),("policy_id","POL-SEC-011"),("contract_effective_date","2028-01-01"),("contract_expiration_date","2029-01-01")]),
 ("Q4 FY2027: EUR 19,850.00, variance 12.5%. Contact review@example.com.",[("fiscal_quarter","Q4 FY2027"),("currency_amount","EUR 19,850.00"),("percentage","12.5%"),("email","review@example.com")]),
 ("Supplier-agreement and contract-review are generic document labels.",[]),
]
def evaluate():
    nlp=pipeline();counts=defaultdict(lambda:[0,0,0]);errors=[];start=perf_counter()
    for source,labels in FIXTURES:
        gold={(k,source.index(v),source.index(v)+len(v)) for k,v in labels}
        prediction={(e["entity_type"],e["start_offset"],e["end_offset"]) for e in extract(source,nlp(source))}
        for name,g,p in [("all",gold,prediction),*((k,{x for x in gold if x[0]==k},{x for x in prediction if x[0]==k}) for k in TYPES)]:
            c=counts[name];c[0]+=len(g&p);c[1]+=len(p-g);c[2]+=len(g-p)
        errors.append({"false_positives":sorted((k,source[a:b]) for k,a,b in prediction-gold),"false_negatives":sorted((k,source[a:b]) for k,a,b in gold-prediction)})
    def metrics(c):
        tp,fp,fn=c;return {"tp":tp,"fp":fp,"fn":fn,"precision":tp/(tp+fp) if tp+fp else None,
            "recall":tp/(tp+fn) if tp+fn else None,"f1":2*tp/(2*tp+fp+fn) if 2*tp+fp+fn else None}
    return {"dataset":"meridian-ner-synthetic-v1","synthetic":True,"model":MODEL,"rules":RULES,"documents":len(FIXTURES),
            "elapsed_ms":(perf_counter()-start)*1000,"metrics":{k:metrics(v) for k,v in counts.items()},"errors":errors}
if __name__=="__main__":print(json.dumps(evaluate(),indent=2))
