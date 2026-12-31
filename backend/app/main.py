import asyncio
import json
import threading
import hashlib
import os
import secrets
from pathlib import Path
from datetime import date
from typing import Literal
from uuid import UUID, uuid4
from urllib.parse import quote
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError, VerificationError, InvalidHashError
from fastapi import Cookie, Depends, FastAPI, File, Form, HTTPException, Request, Response, UploadFile, Query
from fastapi.responses import JSONResponse, StreamingResponse
from fastapi.encoders import jsonable_encoder
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from app.db import Session
from app.parsing import MAX_BYTES, validate
from app.tasks import parse_document,enqueue_chunks,enqueue_index,cleanup_vectors
from app.embedding import EmbeddingProvider,ModelInputError,ServiceUnavailable
from app.dense import dense_search
from app.retrieval import retrieve
from app.context import build_context
from app.reranking import RerankerProvider
from app.chat import run_chat
from app.query_service import analyze as analyze_query
from app.query_intelligence import QueryAnalysis,Subquestion
from app.advanced_retrieval import advanced_context
from app import chat_store
from app.llm import Config as LLMConfig, Provider, ProviderError, Cancelled
from app.chunking import Config,STRATEGIES,default_config
from app.storage import default_driver,put,remove,read as read_document_object
from app.audit import event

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
    if request.method == "POST" and (request.url.path == "/api/v1/documents" or request.url.path.endswith("/versions")):
        try:
            length = int(request.headers.get("content-length","0"))
        except ValueError:
            length = 0
        if not 0 < length <= MAX_BYTES + 65536:
            return JSONResponse({"detail":"Upload requires Content-Length and must be at most 10 MiB"},413)
    if request.method == "POST" and (request.url.path in ("/api/v1/agent/execute","/api/v1/agent/executions","/api/v1/agent/plan") or
            (request.url.path.startswith("/api/v1/agent/executions/") and request.url.path.endswith(("/approve","/reject","/resume")))):
        try:length=int(request.headers.get("content-length","0"))
        except ValueError:length=0
        if not 0<length<=8192:return JSONResponse({"detail":"Bounded JSON body required"},413)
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
            event(db,org,uid,"auth.register")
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
        event(db,user["organization_id"],user["id"],"auth.login")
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

def owns_or_granted():
    return """d.organization_id=:org AND (d.visibility='organization' OR d.owner_id=:uid
      OR EXISTS(SELECT 1 FROM document_access_rules a WHERE a.document_id=d.id AND a.user_id=:uid))"""

def owned(db, doc_id, user, lock=False, write=False):
    clause=owns_or_granted() if not write else "d.organization_id=:org AND d.owner_id=:uid"
    row=db.execute(text("SELECT d.* FROM documents d WHERE d.id=:id AND "+clause+(" FOR UPDATE OF d" if lock else "")),
                   {"id":doc_id,"org":user["organization_id"],"uid":user["user_id"]}).mappings().first()
    if not row:
        raise HTTPException(404,"Document not found")
    return dict(row)

class Invite(BaseModel):
    email: EmailStr

class AcceptInvite(BaseModel):
    token: str = Field(min_length=30,max_length=100)
    email: EmailStr
    password: str = Field(min_length=12,max_length=128)

@app.post("/api/v1/organizations/invitations",status_code=201)
def invite(body: Invite,user=Depends(principal)):
    if user["role"]!="owner":
        raise HTTPException(403,"Owner required")
    token=secrets.token_urlsafe(32)
    with Session.begin() as db:
        db.execute(text("""INSERT INTO organization_invitations(token_hash,organization_id,email,expires_at)
          VALUES(:hash,:org,:email,now()+interval '24 hours')"""),{"hash":digest(token),"org":user["organization_id"],"email":str(body.email).lower()})
        event(db,user["organization_id"],user["user_id"],"organization.invite")
    return {"token":token,"expires_in_hours":24}

@app.post("/api/v1/auth/accept-invite",status_code=201)
def accept_invite(body: AcceptInvite,response: Response):
    uid=uuid4()
    try:
        with Session.begin() as db:
            invitation=db.execute(text("""SELECT organization_id FROM organization_invitations
                WHERE token_hash=:hash AND email=:email AND used_at IS NULL AND expires_at>now() FOR UPDATE"""),
                {"hash":digest(body.token),"email":str(body.email).lower()}).mappings().first()
            if not invitation:
                raise HTTPException(404,"Invalid or expired invitation")
            org=invitation["organization_id"]
            db.execute(text("INSERT INTO users(id,email,password_hash) VALUES(:id,:email,:pw)"),
                {"id":uid,"email":str(body.email).lower(),"pw":hasher.hash(body.password)})
            db.execute(text("INSERT INTO memberships(organization_id,user_id,role) VALUES(:org,:id,'member')"),{"org":org,"id":uid})
            db.execute(text("UPDATE organization_invitations SET used_at=now() WHERE token_hash=:hash"),{"hash":digest(body.token)})
            event(db,org,uid,"organization.join")
            return issue(db,response,uid,org)
    except IntegrityError:
        raise HTTPException(409,"Account could not be created")

def enqueue(doc_id):
    try:
        parse_document.delay(str(doc_id))
        return True
    except Exception:
        with Session.begin() as db:
            db.execute(text("UPDATE documents SET status='failed',error='Queue unavailable; retry later' WHERE id=:id AND status='queued'"),{"id":doc_id})
        return False

def upload_record(file,department,visibility,user,previous=None):
    if department not in DEPARTMENTS or visibility not in {"organization","private"}:
        raise HTTPException(422,"Invalid department or visibility")
    filename=Path((file.filename or "").replace(chr(92),"/")).name
    if not filename or len(filename)>255 or any(ord(c)<32 for c in filename):
        raise HTTPException(422,"Invalid filename")
    data=file.file.read(MAX_BYTES+1)
    try:
        kind=validate(filename,data)
    except (ValueError,UnicodeError) as e:
        raise HTTPException(422,str(e))
    doc_id=uuid4()
    org=user["organization_id"]
    sha=hashlib.sha256(data).hexdigest()
    driver=default_driver()
    cfg=default_config()
    stored=False
    try:
        with Session.begin() as db:
            family=doc_id
            version=1
            if previous is not None:
                old=owned(db,previous,user,True,True)
                family=old["family_id"]
                next_version=db.execute(text("SELECT next_version FROM document_families WHERE id=:family AND organization_id=:org FOR UPDATE"),
                    {"org":org,"family":family}).scalar_one()
                newest=db.execute(text("SELECT max(version) FROM documents WHERE organization_id=:org AND family_id=:family"),
                    {"org":org,"family":family}).scalar_one()
                if old["version"]!=newest:
                    raise HTTPException(409,"Create new versions from the latest version")
                version=next_version
                db.execute(text("UPDATE document_families SET next_version=next_version+1 WHERE id=:family"),{"family":family})
                department,visibility=old["department"],old["visibility"]
            else:
                db.execute(text("INSERT INTO document_families(id,organization_id,owner_id,next_version) VALUES(:id,:org,:uid,2)"),
                           {"id":family,"org":org,"uid":user["user_id"]})
            db.execute(text("""INSERT INTO documents(id,organization_id,owner_id,filename,department,format,sha256,size_bytes,status,family_id,version,visibility,storage_driver,chunk_strategy,chunk_max_tokens,chunk_overlap,chunk_semantic_threshold)
                VALUES(:id,:org,:uid,:name,:dept,:kind,:hash,:size,'queued',:family,:version,:visibility,:driver,:chunk_strategy,:chunk_size,:chunk_overlap,:threshold)"""),
                {"id":doc_id,"org":org,"uid":user["user_id"],"name":filename,"dept":department,"kind":kind,"hash":sha,"size":len(data),
                 "family":family,"version":version,"visibility":visibility,"driver":driver,
                 "chunk_strategy":cfg.strategy,"chunk_size":cfg.max_tokens,"chunk_overlap":cfg.overlap,"threshold":cfg.semantic_threshold})
            if previous is not None:
                db.execute(text("""INSERT INTO document_access_rules(document_id,user_id)
                  SELECT :new,user_id FROM document_access_rules WHERE document_id=:old"""),{"new":doc_id,"old":previous})
            put(driver,org,doc_id,data)
            stored=True
            event(db,org,user["user_id"],"document.version" if previous else "document.upload",doc_id)
    except IntegrityError:
        if stored:remove(driver,org,doc_id)
        raise HTTPException(409,"Identical document already uploaded or version conflict")
    except HTTPException:
        raise
    except Exception:
        # Object key is unique even when a put fails partway through.
        try:remove(driver,org,doc_id)
        except Exception:pass
        raise HTTPException(503,"Storage or database unavailable")
    return {"id":doc_id,"version":version,"status":"queued" if enqueue(doc_id) else "failed"}

@app.post("/api/v1/documents",status_code=201)
def upload(file: UploadFile=File(...),department: str=Form("General"),visibility: str=Form("organization"),user=Depends(principal)):
    return upload_record(file,department,visibility,user)

@app.post("/api/v1/documents/{doc_id}/versions",status_code=201)
def new_version(doc_id: UUID,file: UploadFile=File(...),user=Depends(principal)):
    return upload_record(file,"General","organization",user,doc_id)

@app.get("/api/v1/documents/{doc_id}/versions")
def versions(doc_id: UUID,user=Depends(principal)):
    with Session() as db:
        row=owned(db,doc_id,user)
        return [dict(r) for r in db.execute(text("SELECT d.id,d.filename,d.version,d.status,d.created_at FROM documents d WHERE d.family_id=:family AND "+owns_or_granted()+" ORDER BY d.version"),
                {"family":row["family_id"],"org":user["organization_id"],"uid":user["user_id"]}).mappings()]

class Grant(BaseModel):
    email: EmailStr

@app.get("/api/v1/documents/{doc_id}/grants")
def list_grants(doc_id: UUID,user=Depends(principal)):
    with Session() as db:
        owned(db,doc_id,user,write=True)
        return [dict(r) for r in db.execute(text("""SELECT u.id AS user_id,u.email
          FROM document_access_rules a JOIN users u ON u.id=a.user_id
          JOIN memberships m ON m.user_id=u.id AND m.organization_id=:org
          WHERE a.document_id=:id ORDER BY u.email,u.id"""),
          {"id":doc_id,"org":user["organization_id"]}).mappings()]

@app.post("/api/v1/documents/{doc_id}/grants",status_code=201)
def grant(doc_id: UUID,body: Grant,user=Depends(principal)):
    with Session.begin() as db:
        row=owned(db,doc_id,user,True,True)
        target=db.execute(text("""SELECT u.id FROM users u JOIN memberships m ON u.id=m.user_id
          WHERE m.organization_id=:org AND u.email=:email"""),{"org":user["organization_id"],"email":str(body.email).lower()}).scalar_one_or_none()
        if not target:
            raise HTTPException(404,"Organization member not found")
        db.execute(text("SELECT id FROM document_families WHERE id=:family FOR UPDATE"),{"family":row["family_id"]})
        db.execute(text("""INSERT INTO document_access_rules(document_id,user_id)
          SELECT id,:target FROM documents WHERE family_id=:family AND organization_id=:org ON CONFLICT DO NOTHING"""),
          {"family":row["family_id"],"target":target,"org":user["organization_id"]})
        event(db,user["organization_id"],user["user_id"],"document.grant",doc_id)
    return {"status":"granted","user_id":target}

@app.delete("/api/v1/documents/{doc_id}/grants/{member_id}")
def revoke(doc_id: UUID,member_id: UUID,user=Depends(principal)):
    with Session.begin() as db:
        row=owned(db,doc_id,user,True,True)
        db.execute(text("SELECT id FROM document_families WHERE id=:family FOR UPDATE"),{"family":row["family_id"]})
        db.execute(text("""DELETE FROM document_access_rules WHERE user_id=:member AND document_id IN
          (SELECT id FROM documents WHERE family_id=:family AND organization_id=:org)"""),
          {"family":row["family_id"],"org":user["organization_id"],"member":member_id})
        event(db,user["organization_id"],user["user_id"],"document.revoke",doc_id)
    return {"status":"revoked"}

@app.get("/api/v1/audit")
def audit_log(limit:int=50,offset:int=0,user=Depends(principal)):
    if user["role"]!="owner":
        raise HTTPException(403,"Owner required")
    if not 1<=limit<=100 or offset<0:
        raise HTTPException(422,"Invalid pagination")
    with Session() as db:
        return [dict(r) for r in db.execute(text("""SELECT id,actor_id,action,document_id,created_at FROM audit_events
          WHERE organization_id=:org ORDER BY id DESC LIMIT :limit OFFSET :offset"""),
          {"org":user["organization_id"],"limit":limit,"offset":offset}).mappings()]

@app.get("/api/v1/documents")
def listing(limit: int=50,offset: int=0,user=Depends(principal)):
    if not 1<=limit<=100 or offset<0:
        raise HTTPException(422,"Invalid pagination")
    with Session() as db:
        return [dict(row) for row in db.execute(text("""SELECT d.id,d.filename,d.department,d.format,d.size_bytes,d.status,d.error,d.created_at,d.family_id,d.version,d.visibility,d.chunk_status,d.chunk_count,d.chunk_strategy,d.chunk_error,d.index_status,d.index_count,d.index_model,d.index_revision,d.index_error,(d.owner_id=:uid) AS can_manage
            FROM documents d WHERE """+owns_or_granted()+" ORDER BY d.created_at DESC,d.id LIMIT :limit OFFSET :offset"),
            {"org":user["organization_id"],"uid":user["user_id"],"limit":limit,"offset":offset}).mappings()]

@app.get("/api/v1/documents/library")
def document_library(q: str=Query("",max_length=255),format: str="",department: str="",
        stage: str="all",scope: str="",category: str="",version: int|None=Query(None,ge=1),
        uploaded_from: date|None=None,sort: str="recent",limit: int=Query(10,ge=1,le=100),
        offset: int=Query(0,ge=0,le=2147483647),user=Depends(principal)):
    from app.document_library import library,CATEGORIES,SORTS
    if (format not in ("","pdf","docx","xlsx","csv","txt","md","html")
        or department not in DEPARTMENTS|{""}
        or stage not in ("all","ingestion","chunking","indexing","ready","failed","in_progress")
        or scope not in ("","organization","private")
        or category not in ("","unclassified",*CATEGORIES) or sort not in SORTS):
        raise HTTPException(422,"Invalid library filter")
    with Session() as db:
        return library(db,owns_or_granted(),user,q=q.strip(),format=format,department=department,
            stage=stage,scope=scope,category=category,version=version,uploaded_from=uploaded_from,
            sort=sort,limit=limit,offset=offset)

@app.get("/api/v1/documents/{doc_id}")
def detail(doc_id: UUID,user=Depends(principal)):
    with Session() as db:
        row=owned(db,doc_id,user)
        count=db.execute(text("SELECT count(*) FROM document_sections WHERE document_id=:id"),{"id":doc_id}).scalar_one()
        return {"id":row["id"],"filename":row["filename"],"department":row["department"],"format":row["format"],
                "size_bytes":row["size_bytes"],"created_at":row["created_at"],"status":row["status"],"error":row["error"],"section_count":count,
                "family_id":row["family_id"],"version":row["version"],"visibility":row["visibility"],"can_manage":row["owner_id"]==user["user_id"],"chunk_status":row["chunk_status"],"chunk_count":row["chunk_count"],"chunk_strategy":row["chunk_strategy"],"chunk_error":row["chunk_error"],"index_status":row["index_status"],"index_count":row["index_count"],"index_model":row["index_model"],"index_revision":row["index_revision"],"index_error":row["index_error"]}

@app.get("/api/v1/documents/{doc_id}/download")
def download_document(doc_id: UUID,user=Depends(principal)):
    # Exact version and the same ACL as extracted-source reads. Never expose a
    # storage key, presigned URL or executable inline content to the browser.
    with Session() as db:
        row=owned(db,doc_id,user)
        try:
            data=read_document_object(row["storage_driver"],user["organization_id"],doc_id)
        except Exception:
            raise HTTPException(503,"Original document unavailable")
        if len(data)!=row["size_bytes"] or hashlib.sha256(data).hexdigest()!=row["sha256"]:
            raise HTTPException(503,"Original document failed integrity verification")
    return Response(content=data,media_type="application/octet-stream",headers={
        "Content-Disposition":"attachment; filename*=UTF-8''"+quote(row["filename"],safe=""),
        "Cache-Control":"no-store","X-Content-Type-Options":"nosniff"})

@app.get("/api/v1/documents/{doc_id}/pdf-preview")
def pdf_preview(doc_id: UUID,page: int=Query(1,ge=1,le=500),user=Depends(principal)):
    from app.pdf_preview import render_pdf_page,PreviewError
    with Session() as db:
        row=owned(db,doc_id,user)
        if row["format"]!="pdf":raise HTTPException(422,"PDF documents only")
        try:
            data=read_document_object(row["storage_driver"],user["organization_id"],doc_id)
        except Exception:
            raise HTTPException(503,"Original document unavailable")
        if len(data)!=row["size_bytes"] or hashlib.sha256(data).hexdigest()!=row["sha256"]:
            raise HTTPException(503,"Original document failed integrity verification")
    try:
        pages,png=render_pdf_page(data,page)
    except PreviewError as exc:
        raise HTTPException(exc.status,str(exc)) from None
    # Recheck authorization after rendering, including concurrent revocation.
    with Session() as db:
        owned(db,doc_id,user)
    return Response(content=png,media_type="image/png",headers={"X-Stratum-PDF-Pages":str(pages)})

@app.get("/api/v1/documents/{doc_id}/sections")
def sections(doc_id: UUID,limit: int=50,offset: int=0,user=Depends(principal)):
    if not 1<=limit<=100 or offset<0:
        raise HTTPException(422,"Invalid pagination")
    with Session() as db:
        document=owned(db,doc_id,user)
        if document["status"]!="ready":
            return []
        return [dict(row) for row in db.execute(text("""SELECT position,locator,content FROM document_sections
          WHERE document_id=:id ORDER BY position LIMIT :limit OFFSET :offset"""),{"id":doc_id,"limit":limit,"offset":offset}).mappings()]

@app.post("/api/v1/documents/{doc_id}/retry")
def retry(doc_id: UUID,user=Depends(principal)):
    with Session.begin() as db:
        owned(db,doc_id,user,True,True)
        changed=db.execute(text("""UPDATE documents SET status='queued',error=NULL,updated_at=now()
            WHERE id=:id AND (status='failed' OR (status IN ('queued','processing') AND updated_at<now()-interval '10 minutes'))"""),
            {"id":doc_id}).rowcount
        if not changed:
            raise HTTPException(409,"Document not retryable")
        event(db,user["organization_id"],user["user_id"],"document.retry",doc_id)
    return {"status":"queued" if enqueue(doc_id) else "failed"}

@app.delete("/api/v1/documents/{doc_id}")
def delete(doc_id: UUID,user=Depends(principal)):
    with Session.begin() as db:
        row=owned(db,doc_id,user,True,True)
        if row["status"]=="processing":
            raise HTTPException(409,"Wait for processing to finish")
        # Keep metadata on storage failure so deletion can be retried.
        try:
            remove(row["storage_driver"],user["organization_id"],doc_id)
        except Exception:
            raise HTTPException(503,"Storage unavailable; retry deletion later")
        event(db,user["organization_id"],user["user_id"],"document.delete",doc_id)
        db.execute(text("""INSERT INTO vector_deletions(organization_id,document_id,collection)
           SELECT :org,document_id,collection FROM document_vector_collections WHERE document_id=:id ON CONFLICT DO NOTHING"""),{"org":user["organization_id"],"id":doc_id})
        db.execute(text("DELETE FROM documents WHERE id=:id"),{"id":doc_id})
        db.execute(text("""DELETE FROM embedding_cache e WHERE e.organization_id=:org AND NOT EXISTS(
            SELECT 1 FROM document_chunks c JOIN documents d ON d.id=c.document_id WHERE d.organization_id=e.organization_id AND c.content_hash=e.content_hash)"""),{"org":user["organization_id"]})
    try:cleanup_vectors.delay(str(doc_id))
    except Exception:pass  # Durable deletion remains queued in PostgreSQL.
    return {"status":"deleted"}


class ChunkConfigRequest(BaseModel):
    strategy: str = "structural"
    max_tokens: int = Field(default=256,ge=32,le=1024)
    overlap: int = Field(default=32,ge=0,le=256)
    semantic_threshold: float = Field(default=0.55,ge=0,le=1)

@app.post("/api/v1/documents/{doc_id}/chunks/rebuild",status_code=202)
def rebuild_chunks(doc_id:UUID,body:ChunkConfigRequest,user=Depends(principal)):
    try:
        cfg=Config(body.strategy,body.max_tokens,body.overlap,body.semantic_threshold)
    except ValueError as exc:
        raise HTTPException(422,str(exc))
    with Session.begin() as db:
        row=owned(db,doc_id,user,True,True)
        if row["status"]!="ready":
            raise HTTPException(409,"Document parsing must finish first")
        if row["chunk_status"]=="chunking":
            stale=db.execute(text("SELECT chunk_updated_at<now()-interval '10 minutes' FROM documents WHERE id=:id"),{"id":doc_id}).scalar_one()
            if not stale:
                raise HTTPException(409,"Chunking already in progress")
        generation=db.execute(text("""UPDATE documents SET chunk_status='pending',chunk_generation=chunk_generation+1,
          chunk_count=0,chunk_strategy=:strategy,chunk_max_tokens=:size,chunk_overlap=:overlap,
          chunk_error=NULL,chunk_updated_at=now(),chunk_semantic_threshold=:threshold,
          index_status='pending',index_generation=index_generation+1,index_count=0,index_error=NULL,index_updated_at=now() WHERE id=:id RETURNING chunk_generation"""),
          {"id":doc_id,"strategy":cfg.strategy,"size":cfg.max_tokens,"overlap":cfg.overlap,"threshold":cfg.semantic_threshold}).scalar_one()
        event(db,user["organization_id"],user["user_id"],"document.rechunk",doc_id)
    return {"status":"pending" if enqueue_chunks(doc_id,generation) else "failed","generation":generation}

@app.get("/api/v1/documents/{doc_id}/chunks")
def inspect_chunks(doc_id:UUID,kind:str="child",limit:int=50,offset:int=0,user=Depends(principal)):
    if kind not in {"parent","child"} or not 1<=limit<=100 or offset<0:
        raise HTTPException(422,"Invalid chunk pagination")
    with Session() as db:
        document=owned(db,doc_id,user)
        if document["status"]!="ready" or document["chunk_status"]!="ready":
            return {"status":document["chunk_status"],"count":0,"items":[]}
        scope={"id":doc_id,"kind":kind,"org":user["organization_id"],"uid":user["user_id"]}
        condition="c.document_id=:id AND c.kind=:kind AND d.status='ready' AND d.chunk_status='ready' AND "+owns_or_granted()
        count=db.execute(text("SELECT count(*) FROM document_chunks c JOIN documents d ON c.document_id=d.id WHERE "+condition),scope).scalar_one()
        rows=db.execute(text("""SELECT c.id,c.parent_id,c.kind,c.position,c.strategy,c.content,c.content_hash,c.token_count,c.char_count,
          c.token_count_method,c.provenance,c.embedding_model,c.embedding_revision,c.model_token_count,c.vector_id,c.created_at FROM document_chunks c
          JOIN documents d ON c.document_id=d.id WHERE """+condition+" ORDER BY c.position LIMIT :limit OFFSET :offset"),
          {**scope,"limit":limit,"offset":offset}).mappings()
        items=[{**dict(r),"tenant_id":document["organization_id"],"document_id":doc_id,
                "document_version_id":doc_id,"family_id":document["family_id"],"document_version":document["version"],
                "title":document["filename"],"document_type":document["format"],"department":document["department"],
                "access_classification":document["visibility"]} for r in rows]
        return {"status":"ready","count":count,"items":items}


@app.get("/api/v1/models/embedding")
def embedding_model(user=Depends(principal)):
    try:return EmbeddingProvider().info()
    except Exception:raise HTTPException(503,"Embedding model unavailable")

@app.post("/api/v1/documents/{doc_id}/index/rebuild",status_code=202)
def rebuild_index(doc_id:UUID,user=Depends(principal)):
    with Session.begin() as db:
        row=owned(db,doc_id,user,True,True)
        if row["status"]!="ready" or row["chunk_status"]!="ready":
            raise HTTPException(409,"Chunking must finish first")
        if row["index_status"] in {"embedding","indexing"}:
            stale=db.execute(text("SELECT index_updated_at<now()-interval '10 minutes' FROM documents WHERE id=:id"),{"id":doc_id}).scalar_one()
            if not stale:raise HTTPException(409,"Indexing already active")
        generation=db.execute(text("""UPDATE documents SET index_status='pending',index_generation=index_generation+1,index_count=0,
          index_error=NULL,index_updated_at=now() WHERE id=:id RETURNING index_generation"""),{"id":doc_id}).scalar_one()
        event(db,user["organization_id"],user["user_id"],"document.reindex",doc_id)
    return {"status":"pending" if enqueue_index(doc_id,generation) else "failed","generation":generation}

class DenseQuery(BaseModel):
    query:str=Field(min_length=1,max_length=1000)
    top_k:int=Field(default=10,ge=1,le=30)
    department:str|None=None
    document_type:str|None=None
    document_id:UUID|None=None
    include_history:bool=False
    threshold:float|None=Field(default=None,ge=-1,le=1)

@app.post("/api/v1/search/dense")
def search_dense(body:DenseQuery,user=Depends(principal)):
    if not body.query.strip():raise HTTPException(422,"Empty query")
    try:return dense_search(user,body.query,body.top_k,body.department,body.document_type,body.document_id,body.include_history,body.threshold)
    except ModelInputError:raise HTTPException(422,"Query exceeds model limits")
    except ValueError:raise HTTPException(409,"Retrieval scope or model incompatible")
    except Exception:raise HTTPException(503,"Dense retrieval unavailable")

class RetrievalQuery(DenseQuery):
    mode:Literal["lexical","dense","hybrid","hybrid_rerank"]="hybrid"
    candidate_k:int=Field(default=20,ge=1,le=30)
    k1:float=Field(default=1.5,gt=0,le=5)
    b:float=Field(default=.75,ge=0,le=1)
    rrf_k:int=Field(default=60,ge=1,le=1000)
    lexical_weight:float=Field(default=1,gt=0,le=10)
    dense_weight:float=Field(default=1,gt=0,le=10)
    version:int|None=Field(default=None,ge=1)
    created_after:date|None=None
    created_before:date|None=None
    collection:str|None=Field(default=None,pattern=r"^stratum_[0-9a-f]{32}$")

@app.post("/api/v1/search")
def search(body:RetrievalQuery,user=Depends(principal)):
    if not body.query.strip():raise HTTPException(422,"Empty query")
    if body.candidate_k<body.top_k:raise HTTPException(422,"candidate_k must be at least top_k")
    if body.created_after and body.created_before and body.created_after>body.created_before:
        raise HTTPException(422,"Invalid date range")
    try:return (build_context if body.mode=="hybrid_rerank" else retrieve)(user,**body.model_dump())
    except ModelInputError:raise HTTPException(422,"Query exceeds model limits")
    except ValueError:raise HTTPException(409,"Retrieval scope or model incompatible")
    except Exception:raise HTTPException(503,"Retrieval unavailable")

class ContextQuery(RetrievalQuery):
    mode:Literal["lexical","dense","hybrid","hybrid_rerank"]="hybrid_rerank"
    top_k:int=Field(default=6,ge=1,le=12)
    rerank_k:int=Field(default=16,ge=1,le=30)
    context_budget:int=Field(default=2048,ge=128,le=8192)
    max_per_document:int=Field(default=3,ge=1,le=12)
    expand_parents:bool=True
    allow_fallback:bool=False

@app.post("/api/v1/search/context")
def search_context(body:ContextQuery,user=Depends(principal)):
    if not body.query.strip():raise HTTPException(422,"Empty query")
    if body.candidate_k<body.top_k or (body.mode=="hybrid_rerank" and body.rerank_k<body.top_k):
        raise HTTPException(422,"Candidate limits must cover top_k")
    if body.created_after and body.created_before and body.created_after>body.created_before:
        raise HTTPException(422,"Invalid date range")
    try:return build_context(user,**body.model_dump())
    except ModelInputError:raise HTTPException(422,"Query exceeds model limits")
    except ValueError:raise HTTPException(409,"Retrieval or evidence scope incompatible")
    except Exception:raise HTTPException(503,"Context construction unavailable")

@app.get("/api/v1/models/reranker")
def reranker_model(user=Depends(principal)):
    try:return RerankerProvider().info()
    except Exception:raise HTTPException(503,"Reranker unavailable")

class ConversationTitle(BaseModel):
    title:str=Field(default="New conversation",min_length=1,max_length=120)

@app.get("/api/v1/conversations")
def conversations(user=Depends(principal)):return chat_store.list_conversations(user)

@app.post("/api/v1/conversations",status_code=201)
def create_conversation(body:ConversationTitle,user=Depends(principal)):
    return chat_store.create(user,body.title.strip() or "New conversation")

@app.get("/api/v1/conversations/{cid}")
def conversation_history(cid:UUID,user=Depends(principal)):
    try:return chat_store.history(user,cid)
    except chat_store.NotFound:raise HTTPException(404,"Conversation not found")

@app.patch("/api/v1/conversations/{cid}")
def rename_conversation(cid:UUID,body:ConversationTitle,user=Depends(principal)):
    try:return chat_store.rename(user,cid,body.title.strip() or "New conversation")
    except chat_store.NotFound:raise HTTPException(404,"Conversation not found")

@app.delete("/api/v1/conversations/{cid}")
def delete_conversation(cid:UUID,user=Depends(principal)):
    try:return chat_store.remove(user,cid)
    except chat_store.NotFound:raise HTTPException(404,"Conversation not found")

@app.get("/api/v1/citations/{cid}")
def citation_preview(cid:UUID,user=Depends(principal)):
    try:return chat_store.preview(user,cid)
    except chat_store.NotFound:raise HTTPException(404,"Citation not found")

class ExternalPolicy(BaseModel):
    allowed:bool

@app.get("/api/v1/organizations/generation-policy")
def generation_policy(user=Depends(principal)):
    return {"allowed":chat_store.external_allowed(user)}

@app.put("/api/v1/organizations/generation-policy")
def change_generation_policy(body:ExternalPolicy,user=Depends(principal)):
    if user["role"]!="owner":raise HTTPException(403,"Owner required")
    with Session.begin() as db:
        db.execute(text("UPDATE organizations SET external_generation_allowed=:a WHERE id=:org"),
                   {"a":body.allowed,"org":user["organization_id"]})
        event(db,user["organization_id"],user["user_id"],"generation.external_policy_changed")
    return {"allowed":body.allowed}

@app.get("/api/v1/models")
def list_models(user=Depends(principal)):
    try:return {"embedding":EmbeddingProvider().info(),"reranker":RerankerProvider().info(),"generation":LLMConfig().status()}
    except Exception:raise HTTPException(503,"Model status unavailable")

@app.get("/api/v1/models/status")
def models_status(user=Depends(principal)):
    try:
        cfg=LLMConfig()
        return {**cfg.status(),"external_policy":chat_store.external_allowed(user),
                "daily_requests_used":chat_store.used_requests(cfg)}
    except ProviderError:raise HTTPException(503,"Generation configuration invalid")

@app.post("/api/v1/models/generation/check")
def generation_check(user=Depends(principal)):
    if user["role"]!="owner":raise HTTPException(403,"Owner required")
    try:
        cfg=LLMConfig()
        return Provider(cfg).health(before=lambda:chat_store.reserve(cfg))
    except ProviderError as exc:raise HTTPException(503,str(exc))

class AnalysisQuery(BaseModel):
    query:str=Field(min_length=1,max_length=1000)
    conversation_id:UUID|None=None
    use_history:bool=False
    allow_external:bool=False
    use_model:bool=True

@app.post("/api/v1/intelligence/inspect",response_model=QueryAnalysis)
def inspect_query(body:AnalysisQuery,user=Depends(principal)):
    try:
        plan,_=analyze_query(user,question=body.query,conversation_id=body.conversation_id,
            use_history=body.use_history,allow_external=body.allow_external,use_model=body.use_model)
        return plan
    except chat_store.NotFound:raise HTTPException(404,"Conversation not found")
    except chat_store.ScopeChanged:raise HTTPException(409,"Evidence scope changed; retry")
    except ValueError:raise HTTPException(422,"Invalid query")
    except ProviderError:raise HTTPException(503,"Query analysis unavailable")

class AdvancedRetrievalQuery(ContextQuery):
    workflow:Literal["baseline","adaptive","multi_query","decomposition","multi_hop","corrective","hyde"]="adaptive"
    subquestions:list[Subquestion]=Field(default_factory=list,max_length=4)
    allow_external:bool=False
    model_assessment:bool=False

@app.post("/api/v1/intelligence/retrieve")
def inspect_advanced_retrieval(body:AdvancedRetrievalQuery,user=Depends(principal)):
    validate_chat(body)
    data=body.model_dump()
    if not body.subquestions and body.workflow=="decomposition":
        try:
            plan,_=analyze_query(user,question=body.query,allow_external=body.allow_external)
            if plan.clarification_required or len(plan.subquestions)<2:
                raise HTTPException(422,"Specify at least two bounded subquestions or enable permitted model planning")
            data["subquestions"]=[s.model_dump() for s in plan.subquestions]
        except ProviderError:raise HTTPException(503,"Query planning unavailable")
    try:return advanced_context(user,**data)
    except chat_store.ScopeChanged:raise HTTPException(409,"Evidence scope changed; retry")
    except ProviderError as exc:raise HTTPException(503,str(exc))
    except ModelInputError:raise HTTPException(422,"Query exceeds model limits")
    except ValueError:raise HTTPException(422,"Invalid advanced retrieval plan or scope")
    except Exception:raise HTTPException(503,"Advanced retrieval unavailable")

class ChatQuery(ContextQuery):
    conversation_id:UUID|None=None
    allow_external:bool=False
    use_history:bool=False
    advanced_query:bool=False

def validate_chat(body):
    if not body.query.strip():raise HTTPException(422,"Empty query")
    if body.candidate_k<body.top_k or (body.mode=="hybrid_rerank" and body.rerank_k<body.top_k):
        raise HTTPException(422,"Candidate limits must cover top_k")
    if body.created_after and body.created_before and body.created_after>body.created_before:
        raise HTTPException(422,"Invalid date range")

def chat_args(body):
    args=body.model_dump()
    args["question"]=args.pop("query")
    return args

@app.post("/api/v1/chat")
def chat(body:ChatQuery,user=Depends(principal)):
    validate_chat(body)
    try:return run_chat(user,**chat_args(body))
    except chat_store.NotFound:raise HTTPException(404,"Conversation not found")
    except chat_store.ScopeChanged:raise HTTPException(409,"Evidence scope changed; retry")
    except ModelInputError:raise HTTPException(422,"Query exceeds model limits")
    except ProviderError:raise HTTPException(503,"Generation configuration unavailable")
    except ValueError:raise HTTPException(409,"Retrieval scope incompatible")
    except Exception:raise HTTPException(503,"Chat unavailable")

@app.post("/api/v1/chat/stream")
async def chat_stream(body:ChatQuery,request:Request,user=Depends(principal)):
    validate_chat(body)
    async def events():
        loop=asyncio.get_running_loop();queue=asyncio.Queue();cancel=threading.Event()
        def emit(name,data):
            if cancel.is_set():raise Cancelled()
            loop.call_soon_threadsafe(queue.put_nowait,(name,data))
        def run():
            try:
                result=run_chat(user,**chat_args(body),cancel=cancel,emit=emit)
                # Stream only validated answer text, never raw model JSON/thoughts.
                for i in range(0,len(result["answer"]),120):
                    emit("response_delta",{"text":result["answer"][i:i+120],"validated":True})
                emit("citations",{"citations":result["citations"]})
                emit("response_completed",result)
            except Cancelled:pass
            except chat_store.NotFound:emit("error",{"message":"Conversation not found"})
            except Exception:
                if not cancel.is_set():emit("error",{"message":"Chat failed; retry"})
            finally:
                loop.call_soon_threadsafe(queue.put_nowait,("done",{}))
        def encode(name,data):
            return "event: "+name+"\ndata: "+json.dumps(jsonable_encoder(data),ensure_ascii=False)+"\n\n"
        task=asyncio.create_task(asyncio.to_thread(run))
        try:
            yield encode("request_accepted",{})
            while True:
                if await request.is_disconnected():break
                try:name,data=await asyncio.wait_for(queue.get(),timeout=1)
                except asyncio.TimeoutError:
                    yield ": keepalive\n\n";continue
                if name=="done":break
                yield encode(name,data)
        finally:
            cancel.set()
            # Blocking HTTP/ORT may finish after disconnect; cancellation checks prevent
            # subsequent provider calls and unvalidated persistence.
    return StreamingResponse(events(),media_type="text/event-stream",headers={"X-Accel-Buffering":"no","Cache-Control":"no-store"})

# Opt-in supervisor endpoint; the proven Batch 2/3B chat endpoints are unchanged.
from app.agent_api import router as agent_router
app.include_router(agent_router(principal))

from app.contract_intelligence import AnalysisRequest, analyze as analyze_contracts
from app.agent_api import guarded as guarded_contracts

@app.post("/api/v1/business/clauses")
def business_clauses(body: AnalysisRequest, save_report:bool=False, user=Depends(principal)):
    result=guarded_contracts(analyze_contracts,user,body)
    if save_report:
        from app.business_reports import from_clauses
        from app.tool_registry import ToolError
        try:result["report_id"]=from_clauses(user,body,result)
        except ToolError as exc:result["report_error"]=exc.reason or exc.category
        except Exception:result["report_error"]="report_unavailable"
    return result

from app.report_api import router as report_router
app.include_router(report_router(principal))

from app.classification_api import router as classification_router
app.include_router(classification_router(principal,owned))

from app.entity_api import router as entity_router
app.include_router(entity_router(principal,owned,owns_or_granted))

from app.privacy_api import router as privacy_router
app.include_router(privacy_router(principal,owned))

from app.anomaly_api import router as anomaly_router
app.include_router(anomaly_router(principal,owned))
