import hashlib
import os
import secrets
from pathlib import Path
from uuid import UUID, uuid4
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError, VerificationError, InvalidHashError
from fastapi import Cookie, Depends, FastAPI, File, Form, HTTPException, Request, Response, UploadFile
from fastapi.responses import JSONResponse
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from app.db import Session
from app.parsing import MAX_BYTES, validate
from app.tasks import parse_document, root

app = FastAPI(title="Stratum", version="0.1.0")
hasher = PasswordHasher(time_cost=2, memory_cost=32768, parallelism=1)
DUMMY_HASH = hasher.hash("not-a-real-account")
COOKIE = "stratum_session"
ORIGIN = os.environ["PUBLIC_ORIGIN"]
SECURE = os.environ.get("COOKIE_SECURE","false").lower() == "true"
DEPARTMENTS = {"Finance","HR","Legal","Procurement","Operations","Cybersecurity","Executive","General"}

@app.middleware("http")
async def local_safety(request: Request, call_next):
    if request.method in {"POST","PUT","PATCH","DELETE"}:
        origin = request.headers.get("origin")
        if origin and origin != ORIGIN:
            return JSONResponse({"detail":"Origin not allowed"},403)
        if request.headers.get("sec-fetch-site") == "cross-site":
            return JSONResponse({"detail":"Cross-site request blocked"},403)
    if request.method == "POST" and request.url.path == "/api/v1/documents":
        try:
            length = int(request.headers.get("content-length","0"))
        except ValueError:
            length = 0
        if not 0 < length <= MAX_BYTES + 65536:
            return JSONResponse({"detail":"Upload requires Content-Length and must be at most 10 MiB"},413)
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Cache-Control"] = "no-store"
    return response

class Signup(BaseModel):
    email: EmailStr
    password: str = Field(min_length=12,max_length=128)
    organization: str = Field(min_length=2,max_length=120)

class Login(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1,max_length=128)

def digest(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()

def issue(db, response: Response, user_id, org_id):
    token = secrets.token_urlsafe(32)
    db.execute(text("""INSERT INTO sessions(token_hash,user_id,organization_id,expires_at)
        VALUES(:token,:uid,:org,now()+interval '8 hours')"""),
        {"token":digest(token),"uid":user_id,"org":org_id})
    response.set_cookie(COOKIE,token,httponly=True,secure=SECURE,samesite="strict",path="/")
    return {"user_id":str(user_id),"organization_id":str(org_id)}

def principal(stratum_session: str | None = Cookie(default=None)):
    if not stratum_session or len(stratum_session)>100:
        raise HTTPException(401,"Authentication required")
    with Session() as db:
        user = db.execute(text("""SELECT s.user_id,s.organization_id,u.email,o.name AS organization,m.role
            FROM sessions s JOIN users u ON u.id=s.user_id JOIN organizations o ON o.id=s.organization_id
            JOIN memberships m ON m.user_id=s.user_id AND m.organization_id=s.organization_id
            WHERE token_hash=:token AND expires_at>now()"""),{"token":digest(stratum_session)}).mappings().first()
        if not user:
            raise HTTPException(401,"Authentication required")
        return dict(user)

@app.get("/health")
def health():
    return {"status":"ok","app":"Stratum"}

@app.get("/ready")
def ready():
    try:
        with Session() as db:
            db.execute(text("SELECT 1 FROM organizations LIMIT 1"))
        from redis import Redis
        Redis.from_url(os.environ["REDIS_URL"],socket_connect_timeout=2,socket_timeout=2).ping()
    except Exception:
        raise HTTPException(503,"Dependency unavailable")
    return {"status":"ready"}

@app.post("/api/v1/auth/register",status_code=201)
def register(body: Signup, response: Response):
    uid,org=uuid4(),uuid4()
    name=body.organization.strip()
    if len(name)<2:
        raise HTTPException(422,"Organization name too short")
    try:
        with Session.begin() as db:
            db.execute(text("INSERT INTO users(id,email,password_hash) VALUES (:id,:email,:pw)"),
                       {"id":uid,"email":str(body.email).lower(),"pw":hasher.hash(body.password)})
            db.execute(text("INSERT INTO organizations(id,name) VALUES(:id,:name)"),{"id":org,"name":name})
            db.execute(text("INSERT INTO memberships(organization_id,user_id,role) VALUES(:org,:uid,'owner')"),
                       {"org":org,"uid":uid})
            result=issue(db,response,uid,org)
    except IntegrityError:
        raise HTTPException(409,"Account could not be created")
    return result

@app.post("/api/v1/auth/login")
def login(body: Login, response: Response):
    with Session.begin() as db:
        user=db.execute(text("""SELECT u.id,u.password_hash,m.organization_id FROM users u JOIN memberships m
              ON m.user_id=u.id WHERE u.email=:email ORDER BY m.organization_id LIMIT 1"""),
              {"email":str(body.email).lower()}).mappings().first()
        try:
            valid=hasher.verify(user["password_hash"] if user else DUMMY_HASH,body.password)
        except (VerifyMismatchError,VerificationError,InvalidHashError):
            valid=False
        if not user or not valid:
            raise HTTPException(401,"Invalid credentials")
        return issue(db,response,user["id"],user["organization_id"])

@app.post("/api/v1/auth/logout")
def logout(response: Response,stratum_session: str | None=Cookie(default=None)):
    if stratum_session:
        with Session.begin() as db:
            db.execute(text("DELETE FROM sessions WHERE token_hash=:token"),{"token":digest(stratum_session)})
    response.delete_cookie(COOKIE,path="/",secure=SECURE,httponly=True,samesite="strict")
    return {"status":"signed_out"}

@app.get("/api/v1/auth/me")
def me(user=Depends(principal)):
    return user

def owned(db, doc_id, user, lock=False):
    row=db.execute(text("SELECT * FROM documents WHERE id=:id AND organization_id=:org"+(" FOR UPDATE" if lock else "")),
                   {"id":doc_id,"org":user["organization_id"]}).mappings().first()
    if not row:
        raise HTTPException(404,"Document not found")
    return dict(row)

def enqueue(doc_id):
    try:
        parse_document.delay(str(doc_id))
        return True
    except Exception:
        with Session.begin() as db:
            db.execute(text("UPDATE documents SET status='failed',error='Queue unavailable; retry later' WHERE id=:id AND status='queued'"),{"id":doc_id})
        return False

@app.post("/api/v1/documents",status_code=201)
def upload(file: UploadFile=File(...),department: str=Form("General"),user=Depends(principal)):
    if department not in DEPARTMENTS:
        raise HTTPException(422,"Invalid department")
    filename=Path((file.filename or "").replace("\\","/")).name
    if not filename or len(filename)>255 or any(ord(c)<32 for c in filename):
        raise HTTPException(422,"Invalid filename")
    data=file.file.read(MAX_BYTES+1)
    try:
        kind=validate(filename,data)
    except (ValueError,UnicodeError) as e:
        raise HTTPException(422,str(e))
    doc_id=uuid4()
    org=user["organization_id"]
    path=root / str(org) / str(doc_id)
    path.parent.mkdir(parents=True,exist_ok=True)
    sha=hashlib.sha256(data).hexdigest()
    try:
        with Session.begin() as db:
            db.execute(text("""INSERT INTO documents(id,organization_id,owner_id,filename,department,format,sha256,size_bytes,status)
                VALUES(:id,:org,:uid,:name,:dept,:kind,:hash,:size,'queued')"""),
                {"id":doc_id,"org":org,"uid":user["user_id"],"name":filename,"dept":department,"kind":kind,"hash":sha,"size":len(data)})
            with path.open("xb") as stream:
                stream.write(data)
    except IntegrityError:
        path.unlink(missing_ok=True)
        raise HTTPException(409,"Identical document already exists in this organization")
    except Exception:
        path.unlink(missing_ok=True)
        raise
    return {"id":doc_id,"status":"queued" if enqueue(doc_id) else "failed"}

@app.get("/api/v1/documents")
def listing(limit: int=50,offset: int=0,user=Depends(principal)):
    if not 1<=limit<=100 or offset<0:
        raise HTTPException(422,"Invalid pagination")
    with Session() as db:
        return [dict(row) for row in db.execute(text("""SELECT id,filename,department,format,size_bytes,status,error,created_at
            FROM documents WHERE organization_id=:org ORDER BY created_at DESC,id LIMIT :limit OFFSET :offset"""),
            {"org":user["organization_id"],"limit":limit,"offset":offset}).mappings()]

@app.get("/api/v1/documents/{doc_id}")
def detail(doc_id: UUID,user=Depends(principal)):
    with Session() as db:
        row=owned(db,doc_id,user)
        count=db.execute(text("SELECT count(*) FROM document_sections WHERE document_id=:id"),{"id":doc_id}).scalar_one()
        return {"id":row["id"],"filename":row["filename"],"department":row["department"],"format":row["format"],
                "size_bytes":row["size_bytes"],"status":row["status"],"error":row["error"],"section_count":count}

@app.get("/api/v1/documents/{doc_id}/sections")
def sections(doc_id: UUID,limit: int=50,offset: int=0,user=Depends(principal)):
    if not 1<=limit<=100 or offset<0:
        raise HTTPException(422,"Invalid pagination")
    with Session() as db:
        owned(db,doc_id,user)
        return [dict(row) for row in db.execute(text("""SELECT position,locator,content FROM document_sections
          WHERE document_id=:id ORDER BY position LIMIT :limit OFFSET :offset"""),{"id":doc_id,"limit":limit,"offset":offset}).mappings()]

@app.post("/api/v1/documents/{doc_id}/retry")
def retry(doc_id: UUID,user=Depends(principal)):
    with Session.begin() as db:
        owned(db,doc_id,user,True)
        changed=db.execute(text("""UPDATE documents SET status='queued',error=NULL,updated_at=now()
            WHERE id=:id AND (status='failed' OR (status IN ('queued','processing') AND updated_at<now()-interval '10 minutes'))"""),
            {"id":doc_id}).rowcount
        if not changed:
            raise HTTPException(409,"Document not retryable")
    return {"status":"queued" if enqueue(doc_id) else "failed"}

@app.delete("/api/v1/documents/{doc_id}")
def delete(doc_id: UUID,user=Depends(principal)):
    with Session.begin() as db:
        row=owned(db,doc_id,user,True)
        if row["status"]=="processing":
            raise HTTPException(409,"Wait for processing to finish")
        db.execute(text("DELETE FROM documents WHERE id=:id"),{"id":doc_id})
    (root / str(user["organization_id"]) / str(doc_id)).unlink(missing_ok=True)
    return {"status":"deleted"}
