from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from services import slack_service
from utils import get_tenant_db

router = APIRouter(tags=["Slack Alerts"])


class SlackWebhookRequest(BaseModel):
    webhook_url: str

@router.get("/slack/webhook/{company_name}")
async def get_slack_webhook_status(company_name: str):
    tenant_db = get_tenant_db(company_name)
    connection = await tenant_db.connections.find_one({"integrationType": "slack"})
    return slack_service.get_webhook_status(connection)


@router.post("/slack/webhook/{company_name}")
async def save_slack_webhook(company_name: str, data: SlackWebhookRequest):
    try:
        return await slack_service.save_webhook(company_name, data.webhook_url)
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error


@router.delete("/slack/webhook/{company_name}")
async def delete_slack_webhook(company_name: str):
    return await slack_service.disconnect_webhook(company_name)


@router.post("/slack/test/{company_name}")
async def test_slack_webhook(company_name: str):
    result = await slack_service.send_test_alert(company_name)
    if result["status"] == "not_connected":
        raise HTTPException(status_code=409, detail="Slack is not connected.")
    if result["status"] == "error":
        raise HTTPException(status_code=502, detail="Slack delivery failed.")
    return result


@router.post("/slack/check-now/{company_name}")
async def check_slack_alerts_now(company_name: str):
    result = await slack_service.check_alerts(company_name)
    if result["status"] == "error":
        raise HTTPException(
            status_code=502,
            detail={
                "status": "error",
                "message": "Slack delivery failed.",
                "skippedConditions": result.get("skippedConditions", []),
            },
        )
    return result
