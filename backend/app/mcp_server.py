"""Optional stdio MCP adapter; only the authenticated local API can execute tools.

No database credentials, arbitrary endpoint URLs, or model-generated identities.
The launching client supplies its ordinary Stratum session cookie in the environment.
"""
import json
import os
from urllib.request import Request,build_opener,HTTPRedirectHandler,ProxyHandler
from urllib.error import HTTPError
from mcp.server.fastmcp import FastMCP
from app.tool_schemas import SearchResult,DocumentResult,AggregateResult

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):return None

def call(name,args):
    token=os.environ.get("STRATUM_MCP_SESSION","")
    if not token or len(token)>100 or not all(c.isascii() and (c.isalnum() or c in "_-") for c in token):
        raise ValueError("Stratum session required")
    req=Request("http://127.0.0.1:8000/api/v1/agent/execute",
        data=json.dumps({"route":"tool","tool":{"name":name,"arguments":args}}).encode(),
        headers={"Content-Type":"application/json","Cookie":"stratum_session="+token},method="POST")
    try:
        with build_opener(ProxyHandler({}),NoRedirect()).open(req,timeout=40) as resp:
            raw=resp.read(2_000_001)
            if len(raw)>2_000_000:raise ValueError("Stratum response exceeds limit")
            return json.loads(raw)["result"]
    except HTTPError as exc:
        raise ValueError(f"Stratum tool request rejected ({exc.code})") from None
    except OSError:raise ValueError("Stratum API unavailable") from None

mcp=FastMCP("Stratum local read-only tools")

@mcp.tool(structured_output=True)
def document_search(query:str,top_k:int=5,document_id:str|None=None)->SearchResult:
    """Retrieve authorized hybrid search results; optionally constrain to a document."""
    return SearchResult.model_validate(call("document_search",{"query":query,"top_k":top_k,"document_id":document_id}))

@mcp.tool(structured_output=True)
def document_metadata(document_id:str)->DocumentResult:
    """Read metadata of an authorized document version."""
    return DocumentResult.model_validate(call("document_metadata",{"document_id":document_id}))

@mcp.tool(structured_output=True)
def spreadsheet_aggregate(document_id:str,start_row:int,end_row:int,start_column:int,end_column:int,
                          operation:str,sheet:str|None=None)->AggregateResult:
    """Aggregate an exact numeric cell range; formulas and text are rejected."""
    return AggregateResult.model_validate(call("spreadsheet_aggregate",locals()))

@mcp.resource("stratum://tool-policy")
def policy()->str:
    return "Read-only local stdio tools. All document access uses the authenticated Stratum session. No writes or external generation."

@mcp.prompt()
def analyze_spreadsheet()->str:
    return "Ask the user for the document ID and explicit numeric cell range. Call spreadsheet_aggregate with the requested operation. Report the source range, count, and exact result. Do not guess missing cells or evaluate formulas."

if __name__=="__main__":
    # Deliberately no HTTP/SSE transport option.
    mcp.run(transport="stdio")
