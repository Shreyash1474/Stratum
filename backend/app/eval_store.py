"""Local compose operator protocol; not an HTTP API. Accepts synthetic benchmark metadata only."""
import json
import sys
from sqlalchemy import text
from app.db import Session

def encode(value):
    return json.dumps(value, allow_nan=False)

def execute(s, msg):
    def sql(query, **params):
        return s.execute(text(query), params)
    def get_run():
        r = sql("SELECT id::text,dataset_id,config,status,completion,created_at::text,updated_at::text FROM evaluation_runs WHERE id=CAST(:id AS uuid) FOR UPDATE", id=msg["id"]).mappings().one()
        return dict(r)
    op = msg["op"]
    if op == "runtime":
        from app.chunking import default_config
        from app.grounding import PROMPT_VERSION
        from app.excerpt_grounding import PROMPT_VERSION as EXCERPT_VERSION
        from dataclasses import asdict
        return {"chunking":asdict(default_config()),"prompts":[PROMPT_VERSION,EXCERPT_VERSION]}
    if op == "register":
        for d in msg["datasets"]:
            if d["designation"] != "synthetic":
                raise ValueError("Only synthetic registry entries supported")
            sql("INSERT INTO evaluation_datasets(id,checksum,metadata) VALUES(:id,:hash,CAST(:data AS jsonb)) ON CONFLICT DO NOTHING", id=d["id"],hash=d["sha256"],data=encode(d))
            stored = sql("SELECT checksum,metadata FROM evaluation_datasets WHERE id=:id",id=d["id"]).one()
            if stored[0] != d["sha256"] or stored[1] != d:
                raise ValueError("Frozen registry mismatch; create a new dataset version")
        return {"registered":len(msg["datasets"])}
    if op == "start":
        sql("INSERT INTO evaluation_runs(id,dataset_id,config,status) VALUES(CAST(:id AS uuid),:dataset,CAST(:config AS jsonb),'running')", id=msg["id"],dataset=msg["dataset"],config=encode(msg["config"]))
        return {"id":msg["id"]}
    if op == "read":
        r=get_run()
        r["attempts"]=[dict(x) for x in sql("SELECT case_id,attempt,result FROM evaluation_attempts WHERE run_id=CAST(:id AS uuid) ORDER BY case_id,attempt",id=msg["id"]).mappings()]
        return r
    if op == "resume":
        r=get_run()
        if r["config"] != msg["config"]:
            raise ValueError("Configuration differs from original run")
        sql("UPDATE evaluation_runs SET status='running',updated_at=now() WHERE id=CAST(:id AS uuid)",id=msg["id"])
        return {"resumed":True}
    if op == "append":
        r=get_run()
        case=msg["case"]
        if r["status"]!="running" or case not in r["config"]["cases"]:
            raise ValueError("Run not active or case not selected")
        n=sql("SELECT COALESCE(MAX(attempt),0)+1 FROM evaluation_attempts WHERE run_id=CAST(:id AS uuid) AND case_id=:case",id=msg["id"],case=case).scalar_one()
        sql("INSERT INTO evaluation_attempts(run_id,case_id,attempt,result) VALUES(CAST(:id AS uuid),:case,:n,CAST(:data AS jsonb))",id=msg["id"],case=case,n=n,data=encode(msg["result"]))
        return {"attempt":n}
    if op == "finish":
        get_run()
        sql("UPDATE evaluation_runs SET status=:status,completion=CAST(:completion AS jsonb),updated_at=now() WHERE id=CAST(:id AS uuid)",id=msg["id"],status=msg["status"],completion=encode(msg.get("completion",{})))
        return {"status":msg["status"]}
    if op == "compare":
        sql("INSERT INTO evaluation_experiments(id,baseline,candidate,comparison) VALUES(CAST(:id AS uuid),CAST(:baseline AS uuid),CAST(:candidate AS uuid),CAST(:data AS jsonb))",id=msg["id"],baseline=msg["baseline"],candidate=msg["candidate"],data=encode(msg["comparison"]))
        return {"id":msg["id"]}
    raise ValueError("Unknown operation")

def main():
    msg=json.load(sys.stdin)
    with Session.begin() as s:
        result=execute(s,msg)
    print(encode(result))

if __name__=="__main__":
    main()
