"""Real SDK client, intended for local smoke only. Session arrives on stdin."""
import asyncio
import json
import sys
from datetime import timedelta
from mcp import ClientSession,StdioServerParameters
from mcp.client.stdio import stdio_client

async def main():
    args=json.load(sys.stdin)
    server=StdioServerParameters(command=sys.executable,args=["-m","app.mcp_server"],
        env={"STRATUM_MCP_SESSION":args["session"]})
    async with stdio_client(server) as (read,write):
        async with ClientSession(read,write,read_timeout_seconds=timedelta(seconds=45)) as session:
            await session.initialize()
            discovered=await session.list_tools()
            assert {"document_metadata","document_search","spreadsheet_aggregate"}<={t.name for t in discovered.tools}
            assert (await session.list_resources()).resources
            assert (await session.list_prompts()).prompts
            result=await session.call_tool("spreadsheet_aggregate",args["range"])
            assert not result.isError,result.content
            # FastMCP dict is returned as structuredContent on SDK 1.x.
            data=result.structuredContent
            assert data and data["value"]=="60" and data["numeric_count"]==3,data
            denied=await session.call_tool("document_metadata",{"document_id":args["foreign_id"]})
            assert denied.isError
            print("PASS: actual MCP stdio discovery, authorized numeric aggregation and tenant rejection")

if __name__=="__main__":asyncio.run(main())
