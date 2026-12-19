import re
from datetime import datetime
from typing import Optional

import httpx
from fastapi import HTTPException

from database import meta_db
from models.jira_release import JiraRelease
from services.jira_sync_service import sync_jira_projects
from utils import get_tenant_db, to_object_id, parse_dt


async def sync_jira_releases(company_name: str):
    tenant_db = get_tenant_db(company_name)

    company_doc = await meta_db.companies.find_one({"companyName": company_name})
    if not company_doc:
        db_name = company_name.lower().replace(" ", "_").strip()
        company_doc = await meta_db.companies.find_one({"databaseName": db_name})
    if not company_doc:
        company_doc = await meta_db.companies.find_one({
            "companyName": {"$regex": f"^{re.escape(company_name)}$", "$options": "i"}
        })
    if not company_doc:
        company_doc = await meta_db.companies.find_one({
            "databaseName": {"$regex": f"^{re.escape(company_name)}$", "$options": "i"}
        })

    company_id = to_object_id(company_doc["_id"]) if company_doc and "_id" in company_doc else None

    if not company_id:
        sample_doc = await tenant_db.projects.find_one({"companyId": {"$ne": None}}) or \
                     await tenant_db.boards.find_one({"companyId": {"$ne": None}}) or \
                     await tenant_db.sprint_issues.find_one({"companyId": {"$ne": None}})
        if sample_doc and "companyId" in sample_doc:
            company_id = to_object_id(sample_doc["companyId"])

    jira_connection = await tenant_db.connections.find_one({"integrationType": "jira"})
    if not jira_connection:
        return {"message": "Jira connection not found", "totalSynced": 0}

    jira_host = jira_connection["jira_host"].replace(".atlassian.net", "").replace("https://", "")
    auth = (jira_connection["jira_email"], jira_connection["jira_token"])
    headers = {"Accept": "application/json"}

    synced_releases_count = 0
    if await tenant_db.projects.count_documents({}) == 0:
        try:
            await sync_jira_projects(company_name)
        except Exception as e:
            print(f"Auto-sync projects inside sync_jira_releases error: {e}")

    async with httpx.AsyncClient() as httpx_client:
        async for proj in tenant_db.projects.find():
            proj_releases_count = 0
            project_key = proj.get("projectKey")
            project_jira_id = proj.get("projectId")
            project_mongo_id = to_object_id(proj.get("_id"))

            if not project_key and not project_jira_id:
                continue

            board_doc = await tenant_db.boards.find_one({
                "$or": [
                    {"projectId": project_mongo_id},
                    {"boardLocation.projectKey": project_key},
                    {"boardLocation.projectId": str(project_jira_id)}
                ]
            })
            if not board_doc:
                board_doc = await tenant_db.boards.find_one()
            board_mongo_id = to_object_id(board_doc["_id"]) if board_doc else None

            p_identifier = project_key or project_jira_id

            versions = []
            urls_to_try = [
                f"https://{jira_host}.atlassian.net/rest/api/3/project/{p_identifier}/version",
                f"https://{jira_host}.atlassian.net/rest/api/3/project/{p_identifier}/versions",
                f"https://{jira_host}.atlassian.net/rest/api/2/project/{p_identifier}/version",
            ]
            if project_jira_id and project_jira_id != p_identifier:
                urls_to_try.append(f"https://{jira_host}.atlassian.net/rest/api/3/project/{project_jira_id}/version")

            for url in urls_to_try:
                try:
                    all_fetched = []
                    start_at = 0
                    while True:
                        sep = "&" if "?" in url else "?"
                        p_url = f"{url}{sep}startAt={start_at}&maxResults=100"
                        res = await httpx_client.get(p_url, auth=auth, headers=headers)
                        if res.status_code == 200:
                            data = res.json()
                            if isinstance(data, dict):
                                vals = data.get("values", [])
                                all_fetched.extend(vals)
                                if data.get("isLast", True) or len(vals) == 0:
                                    break
                                start_at += len(vals)
                            elif isinstance(data, list):
                                all_fetched.extend(data)
                                break
                            else:
                                break
                        else:
                            break
                    if len(all_fetched) > 0:
                        versions = all_fetched
                        break
                except Exception as e:
                    print(f"Error fetching version URL {url}: {e}")

            # Fetch project/board-level issues from Jira Agile API to capture fixVersions for all project issues
            if board_doc and board_doc.get("boardId"):
                try:
                    b_id = board_doc["boardId"]
                    search_url = f"https://{jira_host}.atlassian.net/rest/agile/1.0/board/{b_id}/issue?maxResults=100"
                    s_res = await httpx_client.get(search_url, auth=auth, headers=headers)
                    if s_res.status_code == 200:
                        j_issues = s_res.json().get("issues", [])
                        for issue in j_issues:
                            fields = issue.get("fields", {})
                            issue_id = int(issue.get("id"))
                            key = issue.get("key")
                            summary = fields.get("summary", "")
                            fix_v_list = [v.get("name") for v in fields.get("fixVersions", []) if v.get("name")]
                            first_fix_v = fix_v_list[0] if fix_v_list else None

                            story_points = 0.0
                            for cf_key in ["customfield_10016", "customfield_10026", "customfield_10002", "customfield_10004", "storyPoints"]:
                                if fields.get(cf_key) is not None:
                                    try:
                                        story_points = float(fields.get(cf_key))
                                        break
                                    except (ValueError, TypeError):
                                        pass

                            assignee_data = fields.get("assignee")
                            assignee_name = assignee_data.get("displayName") if assignee_data else None
                            status_data = fields.get("status", {})

                            issue_doc = {
                                "issueId": issue_id,
                                "key": key,
                                "summary": summary,
                                "projectId": project_mongo_id,
                                "projectKey": project_key or p_identifier,
                                "companyId": company_id,
                                "companyName": company_name,
                                "storyPoints": story_points,
                                "assignee": assignee_name,
                                "developer": [assignee_name] if assignee_name else [],
                                "type": {
                                    "id": fields.get("issuetype", {}).get("id"),
                                    "name": fields.get("issuetype", {}).get("name")
                                },
                                "status": {
                                    "id": status_data.get("id"),
                                    "name": status_data.get("name")
                                },
                                "fixVersion": first_fix_v,
                                "fixVersionNames": fix_v_list,
                                "updatedAt": datetime.utcnow()
                            }
                            await tenant_db.sprint_issues.update_one(
                                {"issueId": issue_id},
                                {"$set": issue_doc, "$setOnInsert": {"createdAt": datetime.utcnow()}},
                                upsert=True
                            )
                except Exception as e:
                    print(f"Error fetching board issues for {p_identifier}: {e}")

            official_release_names = set()

            for v in versions:
                r_name = v.get("name")
                if not r_name:
                    continue

                r_name_str = str(r_name).strip()
                official_release_names.add(r_name_str)

                start_dt = parse_dt(v.get("startDate"))
                release_dt = parse_dt(v.get("releaseDate"))
                is_released = bool(v.get("released", False))
                is_archived = bool(v.get("archived", False))
                status_str = "released" if is_released else ("archived" if is_archived else "unreleased")

                assignees_list = await tenant_db.sprint_issues.distinct(
                    "assignee",
                    {
                        "$or": [
                            {"fixVersionNames": r_name_str},
                            {"fixVersion": r_name_str}
                        ],
                        "assignee": {"$ne": None}
                    }
                )

                release_doc = {
                    "companyId": company_id,
                    "projectId": project_mongo_id,
                    "projectKey": project_key,
                    "boardId": board_mongo_id,
                    "releaseName": r_name_str,
                    "name": r_name_str,
                    "archived": is_archived,
                    "released": is_released,
                    "assignees": [str(a) for a in assignees_list if a],
                    "releaseDate": release_dt,
                    "startDate": start_dt,
                    "status": status_str,
                    "updatedAt": datetime.utcnow()
                }

                r_upsert_filter = {"releaseName": r_name_str}
                if project_key or project_mongo_id:
                    p_or_conds = []
                    if project_key:
                        p_or_conds.append({"projectKey": project_key})
                    if project_mongo_id:
                        p_or_conds.append({"projectId": project_mongo_id})
                    r_upsert_filter = {"releaseName": r_name_str, "$or": p_or_conds}

                await tenant_db.jira_releases.update_one(
                    r_upsert_filter,
                    {"$set": release_doc, "$setOnInsert": {"createdAt": datetime.utcnow()}},
                    upsert=True
                )
                proj_releases_count += 1
                synced_releases_count += 1

            # Delete any stale or duplicate release documents not returned by Jira API for THIS project
            if official_release_names:
                stale_filter = {"releaseName": {"$nin": list(official_release_names)}}
                if project_key or project_mongo_id:
                    p_or_stale = []
                    if project_key:
                        p_or_stale.append({"projectKey": project_key})
                    if project_mongo_id:
                        p_or_stale.append({"projectId": project_mongo_id})
                    stale_filter["$or"] = p_or_stale
                await tenant_db.jira_releases.delete_many(stale_filter)

        # Update releaseBurndownData field in MongoDB for all synced releases
        async for r_doc in tenant_db.jira_releases.find({}):
            try:
                await calculate_and_save_release_burndown_data(tenant_db, r_doc)
            except Exception as ex:
                print(f"Error calculating burndown for release {r_doc.get('releaseName')}: {ex}")

    return {"message": "Releases synced successfully", "totalSynced": synced_releases_count}


async def calculate_and_save_release_burndown_data(tenant_db, release_doc):
    if not release_doc:
        return None

    rel_id = release_doc.get("_id")
    release_name = release_doc.get("releaseName") or release_doc.get("name")
    if not release_name:
        return None

    p_key = release_doc.get("projectKey")
    p_mongo_id = release_doc.get("projectId")

    # Match issues belonging strictly to this release AND project
    version_or = [
        {"fixVersion": str(release_name)},
        {"fixVersionNames": str(release_name)}
    ]
    project_or = []
    if p_key:
        project_or.append({"projectKey": p_key})
    if p_mongo_id:
        project_or.append({"projectId": to_object_id(p_mongo_id)})

    and_conds = [{"$or": version_or}]
    if project_or:
        and_conds.append({"$or": project_or})

    issue_query = {"$and": and_conds} if len(and_conds) > 1 else and_conds[0]

    issues = await tenant_db.sprint_issues.find(issue_query).to_list(None)

    total_points = 0.0
    completed_points = 0.0

    for issue in issues:
        sp = float(issue.get("storyPoints") or 0.0)
        total_points += sp

        status_name = str(issue.get("status", {}).get("name") or "").lower()
        if status_name in ["done", "closed", "resolved", "completed"]:
            completed_points += sp

    # Query sprints for this project/board
    sprint_query = {}
    if p_key or p_mongo_id:
        s_or = []
        if p_key:
            s_or.append({"projectKey": p_key})
        if p_mongo_id:
            s_or.append({"projectId": to_object_id(p_mongo_id)})
        sprint_query["$or"] = s_or

    sprints_db = await tenant_db.sprints.find(sprint_query).to_list(None)

    def get_sprint_sort_key(s):
        dt = s.get("startDate")
        if isinstance(dt, datetime):
            return dt.timestamp()
        name = str(s.get("name") or "")
        matches = re.findall(r'\d+', name)
        return int(matches[-1]) if matches else 9999

    sprints_db = sorted(sprints_db, key=get_sprint_sort_key)

    sprint_breakdown = []
    accumulated_completed = 0.0
    running_scope = total_points
    sprint_durations = []

    for idx, sp_item in enumerate(sprints_db):
        sid = sp_item.get("sprintId") or sp_item.get("id") or (idx + 1)
        sname = sp_item.get("name") or f"Sprint {idx + 1}"
        s_state = sp_item.get("state") or "closed"

        start_dt = sp_item.get("startDate")
        end_dt = sp_item.get("endDate")
        if start_dt and end_dt and isinstance(start_dt, datetime) and isinstance(end_dt, datetime):
            dur = (end_dt - start_dt).total_seconds() / 86400.0
            if dur > 0:
                sprint_durations.append(dur)

        s_issues = [i for i in issues if (i.get("sprintId") and sid in (i.get("sprintId") if isinstance(i.get("sprintId"), list) else [i.get("sprintId")]))]
        if not s_issues and idx == 0:
            s_issues = issues

        sp_completed = 0.0
        sp_added = float(sp_item.get("addedStoryPoints") or 0.0)
        sp_removed = float(sp_item.get("removedStoryPoints") or 0.0)

        for iss in s_issues:
            sp_val = float(iss.get("storyPoints") or 0.0)
            st_name = str(iss.get("status", {}).get("name") or "").lower()
            if st_name in ["done", "closed", "resolved", "completed"]:
                sp_completed += sp_val

        at_start = running_scope
        accumulated_completed += sp_completed
        remaining_sp = max(0.0, round(running_scope + sp_added - sp_removed - accumulated_completed, 1))
        running_scope = max(0.0, running_scope + sp_added - sp_removed)

        sprint_breakdown.append({
            "sprintId": str(sp_item.get("_id") or sid),
            "sprintName": sname,
            "sprintStartDate": start_dt,
            "sprintEndDate": end_dt,
            "state": s_state,
            "atStartOfSprint": round(at_start, 1),
            "addedToVersion": round(sp_added, 1),
            "removedFromVersion": round(sp_removed, 1),
            "completed": round(sp_completed, 1),
            "remaining": remaining_sp,
            "_id": False
        })

    actual_sprint_length = round(sum(sprint_durations) / len(sprint_durations), 1) if sprint_durations else None

    burndown_data = {
        "originalEstimateAtStart": round(total_points, 1),
        "completed": round(completed_points, 1),
        "sprintBreakdown": sprint_breakdown,
        "actualSprintLength": actual_sprint_length
    }

    if rel_id:
        await tenant_db.jira_releases.update_one(
            {"_id": rel_id},
            {
                "$set": {
                    "releaseBurndownData": burndown_data,
                    "updatedAt": datetime.utcnow()
                },
                "$unset": {
                    "releaseBurndown": "",
                    "releaseburndown": ""
                }
            }
        )

    return burndown_data
