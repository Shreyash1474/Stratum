"""ACL-scoped document catalog; one statement keeps counts and pages consistent."""
from sqlalchemy import text

SORTS = {
    "recent": "created_at DESC,id", "oldest": "created_at ASC,id",
    "name": "lower(filename),id", "size": "size_bytes DESC,id",
    "version": "version DESC,created_at DESC,id",
}
CATEGORIES = ("hr_policy","financial_report","invoice","procurement","supplier_agreement",
              "legal_contract","cybersecurity_policy","incident_report","compliance_document",
              "operational_report","meeting_minutes","other_unknown")

def library(db, acl, user, *, q="", format="", department="", stage="all", scope="",
            category="", version=None, uploaded_from=None, sort="recent", limit=10, offset=0):
    params = dict(org=user["organization_id"], uid=user["user_id"], limit=limit, offset=offset)
    filters = []
    if q:
        filters.append("strpos(lower(filename),lower(:q))>0")
        params["q"] = q
    for key,value in (("format",format),("department",department),("visibility",scope),("version",version)):
        if value not in ("",None):
            filters.append(f"{key}=:{key}")
            params[key]=value
    if stage=="in_progress":
        filters.append("stage IN ('ingestion','chunking','indexing')")
    elif stage!="all":
        filters.append("stage=:stage");params["stage"]=stage
    if category=="unclassified":
        filters.append("effective_category IS NULL")
    elif category:
        filters.append("effective_category=:category");params["category"]=category
    if uploaded_from:
        filters.append("created_at>=CAST(:uploaded_from AS date)::timestamp AT TIME ZONE 'UTC'")
        params["uploaded_from"]=uploaded_from
    where=" AND ".join(filters) or "TRUE"
    order=SORTS[sort]
    sql=f"""WITH authorized AS MATERIALIZED (
      SELECT d.id,d.filename,d.department,d.format,d.size_bytes,d.status,d.error,d.created_at,
        d.family_id,d.version,d.visibility,d.chunk_status,d.chunk_count,d.chunk_strategy,d.chunk_error,
        d.index_status,d.index_count,d.index_model,d.index_revision,d.index_error,
        (d.owner_id=:uid) AS can_manage,
        COALESCE(c.manual_category,c.predicted_category) AS effective_category,
        COALESCE(c.status,'not_classified') AS classification_status,
        (c.manual_category IS NOT NULL) AS classification_reviewed,
        CASE WHEN 'failed' IN (d.status,d.chunk_status,d.index_status) THEN 'failed'
          WHEN d.status<>'ready' THEN 'ingestion' WHEN d.chunk_status<>'ready' THEN 'chunking'
          WHEN d.index_status<>'ready' THEN 'indexing' ELSE 'ready' END AS stage
      FROM documents d LEFT JOIN document_classifications c ON c.document_id=d.id
      WHERE {acl}
    ), filtered AS MATERIALIZED (SELECT * FROM authorized WHERE {where}),
    page AS (SELECT * FROM filtered ORDER BY {order} LIMIT :limit OFFSET :offset)
    SELECT (SELECT count(*) FROM filtered) AS total,
      (SELECT COALESCE(json_agg(row_to_json(page) ORDER BY {order}),'[]'::json) FROM page) AS items,
      (SELECT json_build_object('total',count(*),
        'ready',count(*) FILTER (WHERE stage='ready'),
        'failed',count(*) FILTER (WHERE stage='failed'),
        'ingestion',count(*) FILTER (WHERE stage='ingestion'),
        'chunking',count(*) FILTER (WHERE stage='chunking'),
        'indexing',count(*) FILTER (WHERE stage='indexing'),
        'chunk_count',COALESCE(sum(chunk_count),0),'index_count',COALESCE(sum(index_count),0),
        'department',(SELECT COALESCE(json_object_agg(k,n),'{{}}'::json) FROM
          (SELECT department AS k,count(*) AS n FROM authorized GROUP BY department) x),
        'format',(SELECT COALESCE(json_object_agg(k,n),'{{}}'::json) FROM
          (SELECT format AS k,count(*) AS n FROM authorized GROUP BY format) x))
        FROM authorized) AS summary"""
    return dict(db.execute(text(sql),params).mappings().one())
