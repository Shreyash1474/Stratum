from typing import Literal
from uuid import UUID
from fastapi import APIRouter,Depends,Response
from app.tool_schemas import Strict
from app.agent_api import guarded
from app import business_reports as reports

class TurnReport(Strict):
    conversation_id:UUID
    turn_id:UUID
    report_type:Literal["document_intelligence","cross_document_research"]

def router(principal):
    api=APIRouter(prefix="/api/v1/reports",tags=["reports"])
    @api.get("")
    def list_reports(user=Depends(principal)):
        return guarded(reports.listing,user)
    @api.post("/from-turn",status_code=201)
    def create(body:TurnReport,user=Depends(principal)):
        return {"report_id":guarded(reports.from_turn,user,body.conversation_id,body.turn_id,body.report_type)}
    @api.get("/{rid}")
    def view(rid:UUID,user=Depends(principal)):
        return guarded(reports.read,user,rid)
    @api.get("/{rid}/export/{fmt}")
    def export(rid:UUID,fmt:Literal["json","md","csv"],user=Depends(principal)):
        body,media=guarded(reports.export,user,rid,fmt)
        return Response(body,media_type=media,headers={"Content-Disposition":f'attachment; filename="stratum-report-{rid}.{fmt}"',
            "Cache-Control":"no-store","X-Content-Type-Options":"nosniff"})
    @api.delete("/{rid}")
    def remove(rid:UUID,user=Depends(principal)):
        return guarded(reports.remove,user,rid)
    return api
