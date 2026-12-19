"""Qdrant REST client: only opaque IDs and generation metadata are stored in payloads."""
import os
from urllib.error import HTTPError
from app.embedding import json_request,collection_name

class VectorDB:
    def __init__(self):self.base=os.getenv("QDRANT_URL","http://qdrant:6333")
    def call(self,path,method="GET",body=None):
        response=json_request(self.base,path,method,body,timeout=30)
        if response.get("status")!="ok":raise RuntimeError("Qdrant operation unsuccessful")
        return response["result"]
    def ensure(self,meta):
        name=collection_name(meta)
        path="/collections/"+name
        try:info=self.call(path)
        except HTTPError as exc:
            if exc.code!=404:raise
            self.call(path,"PUT",{"vectors":{"size":meta["dimension"],"distance":"Cosine"},
                                 "hnsw_config":{"m":16,"ef_construct":64},"on_disk_payload":True})
            info=self.call(path)
        config=info["config"]["params"]["vectors"]
        if config["size"]!=meta["dimension"] or config["distance"].lower()!="cosine":raise ValueError("Incompatible collection")
        for field,kind in (("tenant_id","keyword"),("document_id","keyword"),("generation","integer")):
            if field not in info.get("payload_schema",{}):
                self.call(path+"/index?wait=true","PUT",{"field_name":field,"field_schema":kind})
        return name
    def upsert(self,collection,points):
        return self.call(f"/collections/{collection}/points?wait=true","PUT",{"points":points})
    @staticmethod
    def doc_filter(org,doc,generation=None):
        must=[{"key":"tenant_id","match":{"value":str(org)}},{"key":"document_id","match":{"value":str(doc)}}]
        if generation is not None:must.append({"key":"generation","match":{"value":generation}})
        return {"must":must}
    def count(self,collection,filter=None):
        return self.call(f"/collections/{collection}/points/count","POST",{"filter":filter,"exact":True})["count"]
    def delete(self,collection,filter):
        try:return self.call(f"/collections/{collection}/points/delete?wait=true","POST",{"filter":filter})
        except HTTPError as exc:
            if exc.code!=404:raise
    def search(self,collection,vector,org,allowed_ids,k,threshold=None):
        if not allowed_ids:return []
        filter={"must":[{"key":"tenant_id","match":{"value":str(org)}},{"has_id":[str(i) for i in allowed_ids]}]}
        request={"query":vector,"filter":filter,"limit":k,"with_payload":False,"with_vector":False}
        if threshold is not None:request["score_threshold"]=threshold
        return self.call(f"/collections/{collection}/points/query","POST",request)["points"]
