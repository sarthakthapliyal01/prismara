import asyncio, hashlib, hmac, logging, os, secrets
from datetime import datetime, timezone
import httpx
from utils import get_tenant_db
log=logging.getLogger(__name__)
async def _conn(db,typ): return await db.connections.find_one({"integrationType":typ})
async def webhook_status(company,provider):
 c=await _conn(get_tenant_db(company),f"webhook_{provider}")
 return {"provider":provider,"configured":bool(c and c.get("secret")),"payloadPath":f"/webhooks/{provider}/{company}","events":["pull_request","push"] if provider=="github" else ["jira:issue_updated","sprint_updated"]}
async def regenerate_secret(company,provider):
 s=secrets.token_urlsafe(32); db=get_tenant_db(company)
 await db.connections.update_one({"integrationType":f"webhook_{provider}"},{"$set":{"integrationType":f"webhook_{provider}","secret":s,"updatedAt":datetime.now(timezone.utc)}},upsert=True)
 return {**(await webhook_status(company,provider)),"secret":s,"note":"Shown once. Store it in the provider webhook settings now."}
def verify_github(secret,body,sig): return bool(secret and sig and hmac.compare_digest("sha256="+hmac.new(secret.encode(),body,hashlib.sha256).hexdigest(),sig))
def verify_token(secret,token): return bool(secret and token and hmac.compare_digest(secret,token))
async def run_sync(company,provider):
 try:
  if provider=="github":
   from routers.github import sync_all_github_data; await sync_all_github_data(company); await sync_github_checks(company)
  else:
   from services.jira_sync_service import sync_jira_projects, sync_jira_boards; await sync_jira_projects(company); await sync_jira_boards(company)
  from services.slack_service import check_alerts_after_sync; await check_alerts_after_sync(company)
  return {"ok":True}
 except Exception as e:
  log.exception("sync failed %s %s",company,provider); return {"ok":False,"error":str(e)}
async def sync_github_checks(company):
 db=get_tenant_db(company); c=await _conn(db,"github") or {}
 snap={"available":False,"reason":"not available with current token","actions":None,"dependabot":None,"syncedAt":datetime.now(timezone.utc).isoformat()}
 try:
  token=c.get("token") or c.get("accessToken"); owner=c.get("owner"); repos=c.get("selectedRepos") or []; repo=repos[0] if repos else c.get("repo")
  if token and owner and repo:
   h={"Authorization":f"Bearer {token}","Accept":"application/vnd.github+json"}
   async with httpx.AsyncClient(timeout=20) as cl:
    a=await cl.get(f"https://api.github.com/repos/{owner}/{repo}/actions/runs?per_page=20",headers=h)
    d=await cl.get(f"https://api.github.com/repos/{owner}/{repo}/dependabot/alerts?state=open&per_page=100",headers=h)
   if a.status_code==200:
    runs=a.json().get("workflow_runs",[]); snap["actions"]={"total":len(runs),"success":sum(r.get("conclusion")=="success" for r in runs),"failure":sum(r.get("conclusion")=="failure" for r in runs)}
   if d.status_code==200: snap["dependabot"]={"open":len(d.json())}
   snap["available"]=snap["actions"] is not None or snap["dependabot"] is not None
   if snap["available"]: snap["reason"]=None
 except Exception as e: log.warning("github checks unavailable: %s",e)
 await db.github_checks.update_one({"_id":"latest"},{"$set":snap},upsert=True); return snap
async def get_checks(company):
 db=get_tenant_db(company); return await db.github_checks.find_one({"_id":"latest"},{"_id":0}) or {"available":False,"reason":"not available with current token","actions":None,"dependabot":None}
def scheduler_interval():
 try: return max(0.25,float(os.getenv("AUTO_SYNC_INTERVAL_HOURS","6")))
 except ValueError: return 6.0
async def scheduler_loop():
 if os.getenv("AUTO_SYNC_ENABLED","true").lower() in ("0","false","no"): return
 delay=60
 while True:
  await asyncio.sleep(delay); delay=scheduler_interval()*3600
  try:
   from database import meta_db
   companies=await meta_db.companies.find({}).to_list(None)
   for co in companies:
    name=co.get("companyName") or co.get("name")
    if not name: continue
    db=get_tenant_db(name)
    for p in ("github","jira"):
     if await _conn(db,p): await run_sync(name,p)
  except asyncio.CancelledError: raise
  except Exception:
   log.exception("scheduler cycle failed"); delay=min(delay,900)
 try: return max(0.25,float(os.getenv("AUTO_SYNC_INTERVAL_HOURS","6")))
 except ValueError: return 6.0
async def scheduler_loop():
 if os.getenv("AUTO_SYNC_ENABLED","true").lower() in ("0","false","no"): return
 delay=60
 while True:
  await asyncio.sleep(delay); delay=scheduler_interval()*3600
  try:
   from database import meta_db
   companies=await meta_db.companies.find({}).to_list(None)
   for co in companies:
    name=co.get("companyName") or co.get("name")
    if not name: continue
    db=get_tenant_db(name)
    for p in ("github","jira"):
     if await _conn(db,p): await run_sync(name,p)
  except asyncio.CancelledError: raise
  except Exception:
   log.exception("scheduler cycle failed"); delay=min(delay,900)
