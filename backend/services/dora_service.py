from datetime import datetime, timedelta, timezone
from statistics import median
from utils import get_tenant_db, parse_dt

def _dt(v):
    d=parse_dt(v) if v else None
    return d.replace(tzinfo=timezone.utc) if d and not d.tzinfo else d
def compute_dora(prs,releases,issues,now=None):
    now=now or datetime.now(timezone.utc)
    merged=[]
    for p in prs:
        c,m=_dt(p.get("prCreatedAt") or p.get("created_at")),_dt(p.get("prMergedAt") or p.get("merged_at"))
        if c and m and m>=c: merged.append((c,m))
    leads=[(m-c).total_seconds()/3600 for c,m in merged]
    weeks=[]
    for i in range(11,-1,-1):
        s=(now-timedelta(weeks=i)).replace(hour=0,minute=0,second=0,microsecond=0)-timedelta(days=now.weekday())
        e=s+timedelta(weeks=1); sel=[(c,m) for c,m in merged if s<=m<e]
        weeks.append({"weekStart":s.date().isoformat(),"mergedPrs":len(sel),"leadTimeHours":round(median([(m-c).total_seconds()/3600 for c,m in sel]),2) if sel else None})
    rel=[]
    for r in releases:
        d=_dt(r.get("releaseDate") or r.get("releasedAt") or r.get("createdAt"))
        if d: rel.append(d)
    months=[]
    for i in range(5,-1,-1):
        y=now.year+(now.month-1-i)//12; mo=(now.month-1-i)%12+1
        months.append({"month":f"{y}-{mo:02d}","releases":sum(1 for d in rel if d.year==y and d.month==mo)})
    bugs=[]; resolved=[]
    for x in issues:
        t=str(x.get("issueType") or x.get("type") or "").lower()
        if "bug" in t or "incident" in t:
            bugs.append(x); c=_dt(x.get("createdAt") or x.get("created")); d=_dt(x.get("resolvedAt") or x.get("resolutionDate") or x.get("updatedAt"))
            if c and d and d>=c: resolved.append((d-c).total_seconds()/3600)
    enough=bool(bugs and merged and resolved)
    return {"leadTimeHours":round(median(leads),2) if leads else None,"mergedPrs":len(merged),"mergedPerWeek":weeks,"releasesPerMonth":months,"changeFailureRate":round(len(bugs)/(len(merged)+len(bugs))*100,2) if enough else None,"mttrHours":round(median(resolved),2) if enough else None,"incidentCount":len(bugs),"failureDataAvailable":enough,"proxyNote":"PR lead time and merged-PR/release frequency are proxies until deployment data is linked.","failureNote":None if enough else "Needs synced Bug/Incident issues with created and resolved dates plus merged PRs to compute change failure rate and MTTR."}
async def get_dora(company):
    db=get_tenant_db(company)
    prs=await db.github_prs.find({}).to_list(None)
    rel=await db.jira_releases.find({}).to_list(None)
    iss=await db.jira_issues.find({}).to_list(None) if "jira_issues" in await db.list_collection_names() else []
    return compute_dora(prs,rel,iss)
