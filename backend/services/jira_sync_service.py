import re
from datetime import datetime
from typing import Optional
import httpx
from fastapi import HTTPException
from database import meta_db
from utils import get_tenant_db, to_object_id, parse_dt
from services.jira_client import get_jira_connection_credentials


async def sync_jira_projects(company_name: str):
    """
    Synchronizes Jira projects for the given company workspace.
    """
    tenant_db = get_tenant_db(company_name)
    company_doc = await meta_db.companies.find_one({"companyName": company_name})
    if not company_doc:
        db_name = company_name.lower().replace(" ", "_").strip()
        company_doc = await meta_db.companies.find_one({"databaseName": db_name})
    if not company_doc:
        company_doc = await meta_db.companies.find_one({
            "companyName": {"$regex": f"^{re.escape(company_name)}$", "$options": "i"}
        })

    company_id = str(company_doc["_id"]) if company_doc and "_id" in company_doc else None
    creds = await get_jira_connection_credentials(tenant_db)

    jira_host = creds["jira_host"]
    auth = creds["auth"]
    headers = creds["headers"]

    jira_projects = []
    seen_ids = set()

    async with httpx.AsyncClient() as httpx_client:
        res1 = await httpx_client.get(f"https://{jira_host}.atlassian.net/rest/api/3/project", auth=auth, headers=headers)
        if res1.status_code == 200 and isinstance(res1.json(), list):
            for p in res1.json():
                pid = str(p.get("id"))
                if pid not in seen_ids:
                    seen_ids.add(pid)
                    jira_projects.append(p)

        start_at = 0
        max_results = 50
        while True:
            search_url = f"https://{jira_host}.atlassian.net/rest/api/3/project/search?startAt={start_at}&maxResults={max_results}&expand=description,lead,issueTypes,url,projectKeys,permissions"
            res2 = await httpx_client.get(search_url, auth=auth, headers=headers)
            if res2.status_code != 200:
                break
            p_data = res2.json()
            values = p_data.get("values", [])
            for p in values:
                pid = str(p.get("id"))
                if pid not in seen_ids:
                    seen_ids.add(pid)
                    jira_projects.append(p)
            if p_data.get("isLast", True) or len(values) < max_results:
                break
            start_at += len(values)

    if not jira_projects:
        raise HTTPException(status_code=400, detail="Failed to fetch Jira projects")

    for project in jira_projects:
        project_id = str(project.get("id"))
        set_fields = {
            "projectName": project.get("name"),
            "projectKey": project.get("key"),
            "projectType": project.get("projectTypeKey"),
            "projectStyle": project.get("style") or project.get("projectTypeKey"),
            "isSelected": True,
            "updatedAt": datetime.utcnow()
        }
        set_on_insert_fields = {
            "projectId": project_id,
            "hideStatus": False,
            "createdAt": datetime.utcnow()
        }
        if company_id:
            set_fields["companyId"] = to_object_id(company_id) or company_id

        await tenant_db.projects.update_one(
            {"projectId": project_id},
            {"$set": set_fields, "$setOnInsert": set_on_insert_fields},
            upsert=True
        )

    return {"message": "Projects synced successfully", "totalProjects": len(jira_projects)}


async def sync_jira_boards(company_name: str):
    """
    Synchronizes Jira boards for the given company workspace.
    """
    tenant_db = get_tenant_db(company_name)
    company_doc = await meta_db.companies.find_one({"companyName": company_name})
    if not company_doc:
        db_name = company_name.lower().replace(" ", "_").strip()
        company_doc = await meta_db.companies.find_one({"databaseName": db_name})
    if not company_doc:
        company_doc = await meta_db.companies.find_one({
            "companyName": {"$regex": f"^{re.escape(company_name)}$", "$options": "i"}
        })
    company_id = to_object_id(company_doc["_id"]) if company_doc and "_id" in company_doc else None

    creds = await get_jira_connection_credentials(tenant_db)
    jira_host = creds["jira_host"]
    auth = creds["auth"]
    headers = creds["headers"]

    boards = []
    seen_board_ids = set()

    async with httpx.AsyncClient() as httpx_client:
        start_at = 0
        max_results = 50
        while True:
            url = f"https://{jira_host}.atlassian.net/rest/agile/1.0/board?startAt={start_at}&maxResults={max_results}"
            response = await httpx_client.get(url, auth=auth, headers=headers)
            if response.status_code != 200:
                break
            res_data = response.json()
            values = res_data.get("values", [])
            for b in values:
                bid = b.get("id")
                if bid and bid not in seen_board_ids:
                    seen_board_ids.add(bid)
                    boards.append(b)
            if res_data.get("isLast", True) or len(values) < max_results:
                break
            start_at += len(values)

        projects = await tenant_db.projects.find().to_list(None)
        for proj in projects:
            pkey = proj.get("projectKey")
            pid = proj.get("projectId")
            for p_identifier in [pkey, pid]:
                if not p_identifier:
                    continue
                pb_url = f"https://{jira_host}.atlassian.net/rest/agile/1.0/board?projectKeyOrId={p_identifier}"
                pb_res = await httpx_client.get(pb_url, auth=auth, headers=headers)
                if pb_res.status_code == 200:
                    for b in pb_res.json().get("values", []):
                        bid = b.get("id")
                        if bid and bid not in seen_board_ids:
                            seen_board_ids.add(bid)
                            boards.append(b)

    for board in boards:
        location = board.get("location", {})
        project_key = location.get("projectKey")
        project_id_str = str(location.get("projectId")) if location.get("projectId") else None

        proj_doc = None
        if project_key or project_id_str:
            proj_doc = await tenant_db.projects.find_one({"$or": [{"projectKey": project_key}, {"projectId": project_id_str}]})

        proj_mongo_id = to_object_id(proj_doc["_id"]) if proj_doc else None

        board_data = {
            "boardId": board["id"],
            "boardName": board["name"],
            "boardType": board["type"],
            "boardSelf": board.get("self"),
            "isPrivate": board.get("isPrivate", False),
            "companyId": company_id,
            "projectId": proj_mongo_id,
            "boardLocation": {
                "projectId": project_id_str,
                "projectName": location.get("projectName"),
                "projectKey": project_key,
                "projectTypeKey": location.get("projectTypeKey"),
                "avatarURI": location.get("avatarURI"),
                "displayName": location.get("displayName"),
                "name": location.get("name"),
                "githubProjectV2NodeId": None,
                "githubResourceKind": None
            }
        }

        await tenant_db.boards.update_one(
            {"boardId": board["id"]},
            {"$set": board_data},
            upsert=True
        )

    return {"message": "Boards synced successfully", "totalBoards": len(boards)}


async def sync_jira_sprints(company_name: str, board_id: Optional[int] = None):
    tenant_db = get_tenant_db(company_name)
    company_doc = await meta_db.companies.find_one({"companyName": company_name})
    if not company_doc:
        db_name = company_name.lower().replace(" ", "_").strip()
        company_doc = await meta_db.companies.find_one({"databaseName": db_name})
    if not company_doc:
        company_doc = await meta_db.companies.find_one({
            "companyName": {"$regex": f"^{re.escape(company_name)}$", "$options": "i"}
        })
    company_id = to_object_id(company_doc["_id"]) if company_doc and "_id" in company_doc else None

    jira_connection = await tenant_db.connections.find_one({"integrationType": "jira"})
    if not jira_connection:
        raise HTTPException(status_code=404, detail="Jira connection not found")

    jira_host = jira_connection["jira_host"].replace(".atlassian.net", "").replace("https://", "")
    auth = (jira_connection["jira_email"], jira_connection["jira_token"])
    headers = {"Accept": "application/json"}

    boards_to_sync = []
    if board_id:
        boards_to_sync.append(board_id)
    else:
        async for b in tenant_db.boards.find():
            if b.get("boardId"):
                boards_to_sync.append(b["boardId"])

    if not boards_to_sync:
        async with httpx.AsyncClient() as httpx_client:
            b_res = await httpx_client.get(f"https://{jira_host}.atlassian.net/rest/agile/1.0/board", auth=auth, headers=headers)
            if b_res.status_code == 200:
                for b in b_res.json().get("values", []):
                    boards_to_sync.append(b["id"])

    synced_sprints_count = 0
    async with httpx.AsyncClient() as httpx_client:
        for b_id in boards_to_sync:
            board_doc = await tenant_db.boards.find_one({"boardId": b_id})
            board_mongo_id = to_object_id(board_doc["_id"]) if board_doc else None
            project_key = board_doc.get("boardLocation", {}).get("projectKey") if board_doc else None

            proj_doc = None
            if project_key:
                proj_doc = await tenant_db.projects.find_one({"projectKey": project_key})
            project_mongo_id = to_object_id(proj_doc["_id"]) if proj_doc else None

            start_at = 0
            max_results = 50
            while True:
                url = f"https://{jira_host}.atlassian.net/rest/agile/1.0/board/{b_id}/sprint?startAt={start_at}&maxResults={max_results}"
                response = await httpx_client.get(url, auth=auth, headers=headers)
                if response.status_code != 200:
                    break

                res_json = response.json()
                sprint_values = res_json.get("values", [])
                for s in sprint_values:
                    sprint_id = s.get("id")
                    start_dt = datetime.fromisoformat(s["startDate"].replace("Z", "+00:00")) if s.get("startDate") else None
                    end_dt = datetime.fromisoformat(s["endDate"].replace("Z", "+00:00")) if s.get("endDate") else None
                    complete_dt = datetime.fromisoformat(s["completeDate"].replace("Z", "+00:00")) if s.get("completeDate") else None

                    total_days = (end_dt - start_dt).total_seconds() / 86400.0 if start_dt and end_dt else None

                    sprint_doc = {
                        "sprintId": sprint_id,
                        "name": s.get("name"),
                        "state": s.get("state"),
                        "boardId": board_mongo_id,
                        "boardObjectId": str(board_mongo_id) if board_mongo_id else None,
                        "originBoardId": s.get("originBoardId"),
                        "projectId": project_mongo_id,
                        "projectKey": project_key,
                        "companyId": company_id,
                        "companyName": company_name,
                        "startDate": start_dt,
                        "endDate": end_dt,
                        "completeDate": complete_dt,
                        "totalDays": total_days,
                        "updatedAt": datetime.utcnow()
                    }

                    await tenant_db.sprints.update_one(
                        {"sprintId": sprint_id},
                        {"$set": sprint_doc, "$setOnInsert": {"createdAt": datetime.utcnow()}},
                        upsert=True
                    )
                    synced_sprints_count += 1

                if res_json.get("isLast", True) or len(sprint_values) < max_results:
                    break
                start_at += len(sprint_values)

    return {"message": "Sprints synced successfully", "totalSynced": synced_sprints_count}


async def sync_jira_sprint_issues(company_name: str, sprint_id: str):
    tenant_db = get_tenant_db(company_name)
    company_doc = await meta_db.companies.find_one({"companyName": company_name})
    if not company_doc:
        db_name = company_name.lower().replace(" ", "_").strip()
        company_doc = await meta_db.companies.find_one({"databaseName": db_name})
    if not company_doc:
        company_doc = await meta_db.companies.find_one({
            "companyName": {"$regex": f"^{re.escape(company_name)}$", "$options": "i"}
        })
    company_id = to_object_id(company_doc["_id"]) if company_doc and "_id" in company_doc else None

    possible_s_ids = [sprint_id]
    if str(sprint_id).isdigit():
        possible_s_ids.append(int(sprint_id))

    sprint_doc = await tenant_db.sprints.find_one({"$or": [{"sprintId": {"$in": possible_s_ids}}, {"name": sprint_id}]})
    sprint_mongo_id = to_object_id(sprint_doc["_id"]) if sprint_doc else None
    board_mongo_id = to_object_id(sprint_doc.get("boardId")) if sprint_doc else None
    project_mongo_id = to_object_id(sprint_doc.get("projectId")) if sprint_doc else None
    project_key = sprint_doc.get("projectKey") if sprint_doc else None

    jira_connection = await tenant_db.connections.find_one({"integrationType": "jira"})
    if not jira_connection:
        raise HTTPException(status_code=404, detail="Jira connection not found")

    jira_host = jira_connection["jira_host"].replace(".atlassian.net", "").replace("https://", "")
    auth = (jira_connection["jira_email"], jira_connection["jira_token"])
    headers = {"Accept": "application/json"}

    issues_data = []
    start_at = 0
    max_results = 100
    while True:
        url = f"https://{jira_host}.atlassian.net/rest/agile/1.0/sprint/{sprint_id}/issue?startAt={start_at}&maxResults={max_results}"
        async with httpx.AsyncClient() as httpx_client:
            response = await httpx_client.get(url, auth=auth, headers=headers)

        if response.status_code != 200:
            if start_at == 0 and not str(sprint_id).isdigit() and sprint_doc and sprint_doc.get("sprintId"):
                alt_sid = sprint_doc.get("sprintId")
                url = f"https://{jira_host}.atlassian.net/rest/agile/1.0/sprint/{alt_sid}/issue?startAt={start_at}&maxResults={max_results}"
                async with httpx.AsyncClient() as httpx_client:
                    response = await httpx_client.get(url, auth=auth, headers=headers)

        if response.status_code != 200:
            if start_at == 0:
                return {"message": f"Could not fetch issues for sprint {sprint_id}", "totalSynced": 0}
            break

        res_json = response.json()
        batch = res_json.get("issues", [])
        issues_data.extend(batch)
        total = res_json.get("total", len(issues_data))
        start_at += len(batch)
        if start_at >= total or not batch:
            break

    synced_issues_count = 0
    synced_issue_ids = []

    for issue in issues_data:
        fields = issue.get("fields", {})
        issue_id = int(issue.get("id"))
        key = issue.get("key")
        summary = fields.get("summary", "")

        issue_project = fields.get("project", {})
        issue_project_key = issue_project.get("key") or project_key

        story_points = 0.0
        for cf_key in ["customfield_10016", "customfield_10026", "customfield_10002", "customfield_10004", "customfield_10024", "customfield_10028", "customfield_10030", "storyPoints"]:
            if fields.get(cf_key) is not None:
                try:
                    story_points = float(fields.get(cf_key))
                    break
                except (ValueError, TypeError):
                    pass

        timetracking = fields.get("timetracking", {})
        orig_sec = (
            fields.get("timeoriginalestimate") or
            fields.get("aggregatetimeoriginalestimate") or
            timetracking.get("originalEstimateSeconds") or
            0
        )
        spent_sec = (
            fields.get("timespent") or
            fields.get("aggregatetimespent") or
            timetracking.get("timeSpentSeconds") or
            0
        )

        original_estimate_hrs = float(orig_sec) / (60 * 60) if orig_sec else 0.0
        time_spent_hrs = float(spent_sec) / (60 * 60) if spent_sec else 0.0

        if original_estimate_hrs == 0.0 and story_points > 0:
            original_estimate_hrs = story_points * 8.0

        assignee_data = fields.get("assignee")
        assignee_name = assignee_data.get("displayName") if assignee_data else None

        issue_type_data = fields.get("issuetype", {})
        status_data = fields.get("status", {})
        priority_data = fields.get("priority", {})

        created_dt = parse_dt(fields.get("created"))
        updated_dt = parse_dt(fields.get("updated"))
        resolution_dt = parse_dt(fields.get("resolutiondate") or fields.get("statuscategorychangedate"))
        duedate_dt = parse_dt(fields.get("duedate"))

        labels = fields.get("labels", [])
        fix_versions = [v.get("name") for v in fields.get("fixVersions", []) if v.get("name")]
        issue_fix_version = fix_versions[0] if fix_versions else None

        sprint_id_list = []
        if sprint_mongo_id:
            sprint_id_list.append(sprint_mongo_id)
        if sprint_id is not None:
            sprint_id_list.append(sprint_id)
            sprint_id_list.append(str(sprint_id))
            if str(sprint_id).isdigit():
                sprint_id_list.append(int(sprint_id))

        issue_doc = {
            "issueId": issue_id,
            "key": key,
            "summary": summary,
            "sprintId": sprint_id_list,
            "boardId": board_mongo_id,
            "projectId": project_mongo_id,
            "projectKey": issue_project_key,
            "companyId": company_id,
            "companyName": company_name,
            "storyPoints": float(story_points) if story_points else 0.0,
            "originalEstimateHrs": original_estimate_hrs,
            "timeSpentHrs": time_spent_hrs,
            "assignee": assignee_name,
            "developer": [assignee_name] if assignee_name else [],
            "type": {
                "id": issue_type_data.get("id"),
                "name": issue_type_data.get("name"),
                "description": issue_type_data.get("description"),
                "subtask": bool(issue_type_data.get("subtask", False))
            },
            "status": {
                "id": status_data.get("id"),
                "name": status_data.get("name")
            },
            "priority": priority_data.get("name") if priority_data else None,
            "issueCreatedAt": created_dt,
            "issueUpdatedAt": updated_dt,
            "workCompletedAt": resolution_dt,
            "duedate": duedate_dt,
            "label": labels,
            "fixVersion": issue_fix_version,
            "fixVersionNames": fix_versions,
            "updatedAt": datetime.utcnow()
        }

        await tenant_db.sprint_issues.update_one(
            {"issueId": issue_id},
            {"$set": issue_doc, "$setOnInsert": {"createdAt": datetime.utcnow()}},
            upsert=True
        )
        synced_issue_ids.append(issue_id)
        synced_issues_count += 1

        sprint_id_list = []
        if sprint_mongo_id:
            sprint_id_list.extend([sprint_mongo_id, str(sprint_mongo_id)])
        if sprint_id is not None:
            sprint_id_list.extend([sprint_id, str(sprint_id)])
            if str(sprint_id).isdigit():
                sprint_id_list.append(int(sprint_id))

        await tenant_db.sprint_issues.update_many(
            {"sprintId": {"$in": sprint_id_list}, "issueId": {"$nin": synced_issue_ids}},
            {"$pullAll": {"sprintId": sprint_id_list}}
        )

    return {
        "message": f"Sprint issues synced successfully for sprint {sprint_id}",
        "totalSynced": synced_issues_count
    }


async def sync_jira_capacity(company_name: str):
    tenant_db = get_tenant_db(company_name)
    jira_connection = await tenant_db.connections.find_one({"integrationType": "jira"})
    if not jira_connection:
        return {"message": "Jira connection not found", "syncedMembers": 0}

    jira_host = jira_connection["jira_host"].replace(".atlassian.net", "").replace("https://", "")
    auth = (jira_connection["jira_email"], jira_connection["jira_token"])
    headers = {"Accept": "application/json"}

    synced_members = 0

    async with httpx.AsyncClient() as httpx_client:
        projects = await tenant_db.projects.find().to_list(None)
        for proj in projects:
            pkey = proj.get("projectKey")
            if not pkey:
                continue
            try:
                user_url = f"https://{jira_host}.atlassian.net/rest/api/3/user/assignable/search?project={pkey}"
                u_res = await httpx_client.get(user_url, auth=auth, headers=headers, timeout=10.0)
                if u_res.status_code == 200 and isinstance(u_res.json(), list):
                    for u in u_res.json():
                        disp_name = u.get("displayName")
                        if disp_name and u.get("accountType") != "app":
                            member_doc = {
                                "id": u.get("accountId"),
                                "name": disp_name,
                                "email": u.get("emailAddress") or "",
                                "projectKey": pkey,
                                "updatedAt": datetime.utcnow()
                            }
                            await tenant_db.capacity_members.update_one(
                                {"name": disp_name, "projectKey": pkey},
                                {"$set": member_doc, "$setOnInsert": {"createdAt": datetime.utcnow()}},
                                upsert=True
                            )
                            synced_members += 1
            except Exception as e:
                print(f"Error syncing capacity users for project {pkey}: {e}")

    return {"message": "Capacity members synced successfully", "syncedMembers": synced_members}
