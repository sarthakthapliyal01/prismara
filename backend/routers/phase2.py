from fastapi import APIRouter, BackgroundTasks, HTTPException, Request
from services.dora_service import get_dora
from services.phase2_service import get_checks, regenerate_secret, run_sync, verify_github, verify_token, webhook_status, _conn
from utils import get_tenant_db
router=APIRouter(tags=["phase2"])
@router.get("/dora/{company}")
async def dora(company:str): return await get_dora(company)
@router.get("/github/checks/{company}")
async def checks(company:str): return await get_checks(company)
@router.get("/webhooks/settings/{company}")
async def settings(company:str): return [await webhook_status(company,p) for p in ("github","jira")]
@router.post("/webhooks/settings/{company}/{provider}/regenerate")
async def regen(company:str,provider:str):
 if provider not in ("github","jira"): raise HTTPException(404,"unknown provider")
 return await regenerate_secret(company,provider)
@router.post("/webhooks/github/{company}")
async def github_hook(company:str,request:Request,bg:BackgroundTasks):
 body=await request.body(); c=await _conn(get_tenant_db(company),"webhook_github") or {}
 if not verify_github(c.get("secret"),body,request.headers.get("x-hub-signature-256")): raise HTTPException(401,"invalid signature")
 if request.headers.get("x-github-event") in ("pull_request","push"): bg.add_task(run_sync,company,"github")
 return {"ok":True}
@router.post("/webhooks/jira/{company}")
async def jira_hook(company:str,request:Request,bg:BackgroundTasks):
 c=await _conn(get_tenant_db(company),"webhook_jira") or {}
 token=request.query_params.get("token") or request.headers.get("x-webhook-token")
 if not verify_token(c.get("secret"),token): raise HTTPException(401,"invalid token")
 bg.add_task(run_sync,company,"jira"); return {"ok":True}
