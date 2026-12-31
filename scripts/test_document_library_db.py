"""Real PostgreSQL integration on rollback-only synthetic records (no files/jobs)."""
from uuid import uuid4
from sqlalchemy import text
from app.db import Session
from app.main import owns_or_granted
from app.document_library import library

with Session() as db:
    try:
        org,other,owner,reader,outsider=[uuid4() for _ in range(5)]
        for id in (org,other):
            db.execute(text("INSERT INTO organizations(id,name) VALUES(:id,'Fictional catalog fixture')"),dict(id=id))
        for id,tenant in ((owner,org),(reader,org),(outsider,other)):
            db.execute(text("INSERT INTO users(id,email,password_hash) VALUES(:id,:email,'non-login-test')"),dict(id=id,email=f"{id}@example.invalid"))
            db.execute(text("INSERT INTO memberships(organization_id,user_id,role) VALUES(:org,:id,'member')"),dict(org=tenant,id=id))
        def insert(i,tenant=org,uid=owner,scope="organization",stage="ready",name=None):
            id=uuid4()
            db.execute(text("""INSERT INTO documents(id,organization_id,owner_id,filename,department,format,sha256,size_bytes,status,
             family_id,visibility,chunk_status,index_status,chunk_count,index_count,created_at)
             VALUES(:id,:org,:uid,:name,'Legal','txt',:sha,10,'ready',:id,:scope,'ready',:stage,3,:vectors,'2026-01-01T00:00:00Z')"""),
             dict(id=id,org=tenant,uid=uid,name=name or f"Fixture {i:03}.txt",sha=uuid4().hex*2,scope=scope,stage=stage,vectors=3 if stage=="ready" else 0))
            db.execute(text("INSERT INTO document_families(id,organization_id,owner_id,next_version) VALUES(:id,:org,:uid,2)"),dict(id=id,org=tenant,uid=uid))
            return id
        ids=[insert(i) for i in range(101)]
        hidden=insert(101,scope="private",stage="failed",name="Private %_ test.txt")
        insert(102,other,outsider,stage="failed")
        db.execute(text("""INSERT INTO document_classifications(document_id,status,predicted_category,manual_category)
            VALUES(:id,'predicted','invoice','supplier_agreement')"""),dict(id=ids[-1]))
        def get(uid=reader,tenant=org,**kw):
            return library(db,owns_or_granted(),dict(user_id=uid,organization_id=tenant),**kw)
        result=get(sort="name",offset=100)
        assert result["total"]==101 and len(result["items"])==1 and result["items"][0]["id"]==str(ids[-1]),result
        assert result["summary"]["total"]==101 and result["summary"]["failed"]==0 and result["summary"]["chunk_count"]==303
        assert result["summary"]["department"]=={"Legal":101}
        assert get(category="supplier_agreement")["total"]==1 and get(category="invoice")["total"]==0
        assert get(category="unclassified")["total"]==100
        assert get(q="Fixture 100",department="Legal",format="txt",version=1)["total"]==1
        from datetime import date
        assert get(uploaded_from=date(2026,1,2))["total"]==0
        assert get(q="%_")["total"]==0 and get(uid=owner,q="%_")["total"]==1
        assert get(uid=outsider,tenant=other)["total"]==1
        assert get(uid=owner)["summary"]["failed"]==1
        db.execute(text("INSERT INTO document_access_rules(document_id,user_id) VALUES(:id,:uid)"),dict(id=hidden,uid=reader))
        assert get(scope="private",stage="failed")["total"]==1 and get()["summary"]["total"]==102
        db.execute(text("DELETE FROM document_access_rules WHERE document_id=:id"),dict(id=hidden))
        assert get()["summary"]["total"]==101 and get(stage="failed")["total"]==0
        print("PASS: PostgreSQL 101+ records, deterministic pagination, literal search, manual category, UTC date, tenant and grant boundaries in counts and results")
    finally:
        db.rollback()
