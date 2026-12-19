import hashlib
import json
import logging
import re
import uuid
from datetime import datetime, timedelta
from urllib.parse import urlsplit

import httpx

from utils import get_tenant_db, parse_dt

logger = logging.getLogger(__name__)

SLACK_WEBHOOK_PREFIX = "https://hooks.slack.com/"
ALERT_COOLDOWN = timedelta(hours=6)
STALE_PR_AFTER = timedelta(days=3)
MAX_STALE_PRS_IN_MESSAGE = 5


def validate_webhook_url(webhook_url: str) -> str:
    value = webhook_url.strip()
    parsed = urlsplit(value)
    if (
        not value.startswith(SLACK_WEBHOOK_PREFIX)
        or parsed.scheme != "https"
        or parsed.hostname != "hooks.slack.com"
        or parsed.username
        or parsed.password
        or not parsed.path.strip("/")
    ):
        raise ValueError("Webhook URL must use the https://hooks.slack.com/ endpoint.")
    return value


def get_webhook_status(connection: dict | None) -> dict:
    webhook_url = connection.get("webhookUrl") if connection else None
    return {
        "connected": bool(webhook_url),
        "last4": webhook_url.rstrip("/")[-4:] if webhook_url else None,
    }


def _status_name(issue: dict) -> str:
    status = issue.get("status") or issue.get("state") or ""
    if isinstance(status, dict):
        status = status.get("name") or ""
    return str(status).strip().lower()


def _is_blocked(issue: dict) -> bool:
    if issue.get("isBlocked") is True or "block" in _status_name(issue):
        return True

    labels = issue.get("labels") or issue.get("label") or []
    if not isinstance(labels, list):
        labels = [labels]
    return any(
        "blocked" in str(label.get("name", "") if isinstance(label, dict) else label).lower()
        for label in labels
    )


def _safe_github_url(pr: dict, github_owner: str | None = None) -> str | None:
    value = pr.get("htmlUrl")
    if value:
        parsed = urlsplit(str(value))
        if parsed.scheme == "https" and parsed.hostname == "github.com" and not parsed.username:
            return str(value)
        return None

    repo = str(pr.get("repo") or "")
    repo_parts = repo.split("/")
    if len(repo_parts) == 2:
        github_owner, repo = repo_parts
    pr_number = pr.get("prNumber")
    if (
        github_owner
        and re.fullmatch(r"[A-Za-z0-9_.-]+", github_owner)
        and re.fullmatch(r"[A-Za-z0-9_.-]+", repo)
        and str(pr_number).isdigit()
    ):
        return f"https://github.com/{github_owner}/{repo}/pull/{pr_number}"
    return None


def _escape_slack_text(value: str) -> str:
    return value.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def _condition_hash(blocked_issues: list[dict], stale_prs: list[dict]) -> str:
    condition = {
        "blockedIssues": sorted(
            str(
                issue.get("key")
                or issue.get("issueId")
                or issue.get("_id")
                or f"{issue.get('projectKey', '')}:{issue.get('summary', '')}"
            )
            for issue in blocked_issues
        ),
        "stalePullRequests": sorted(
            str(pr.get("prId") or pr.get("prNumber") or pr.get("_id") or pr.get("title", ""))
            for pr in stale_prs
        ),
    }
    return hashlib.sha256(
        json.dumps(condition, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()


async def _load_alerts(tenant_db, now: datetime) -> tuple[list[dict], list[dict]]:
    issues = await tenant_db.sprint_issues.find({}).to_list(None)
    issues.extend(await tenant_db.jira_issues.find({}).to_list(None))
    blocked_by_id = {}
    for issue in issues:
        if _is_blocked(issue):
            issue_id = str(
                issue.get("key")
                or issue.get("issueId")
                or issue.get("_id")
                or f"{issue.get('projectKey', '')}:{issue.get('summary', '')}"
            )
            blocked_by_id[issue_id] = issue

    pull_requests = await tenant_db.github_prs.find({}).to_list(None)
    github_connection = await tenant_db.connections.find_one({"integrationType": "github"})
    github_owner = github_connection.get("github_owner") if github_connection else None
    stale_prs = []
    for pr in pull_requests:
        if str(pr.get("status", "")).lower() != "open":
            continue
        created_at = parse_dt(pr.get("prCreatedAt"))
        if created_at and now - created_at > STALE_PR_AFTER:
            stale_prs.append(
                {
                    **pr,
                    "daysOpen": (now - created_at).days,
                    "htmlUrl": _safe_github_url(pr, github_owner),
                }
            )

    stale_prs.sort(key=lambda pr: (-pr["daysOpen"], str(pr.get("title", "")).lower()))
    return list(blocked_by_id.values()), stale_prs


def _build_slack_payload(
    company_name: str, blocked_issues: list[dict], stale_prs: list[dict]
) -> dict:
    company = _escape_slack_text(" ".join(company_name.split()))[:120]
    sections = []
    if blocked_issues:
        sections.append(f"*Blocked issues:* {len(blocked_issues)}")
    if stale_prs:
        stale_lines = []
        for pr in stale_prs[:MAX_STALE_PRS_IN_MESSAGE]:
            title = _escape_slack_text(str(pr.get("title") or "Untitled pull request"))[:200]
            url = _safe_github_url(pr)
            label = f"<{url}|{title}>" if url else title
            stale_lines.append(f"• {label} — {pr['daysOpen']} days open")
        remaining = len(stale_prs) - len(stale_lines)
        if remaining:
            stale_lines.append(f"• and {remaining} more")
        sections.append(f"*Open pull requests stale for more than 3 days:* {len(stale_prs)}\n" + "\n".join(stale_lines))

    summary = f"{company}: {len(blocked_issues)} blocked issues, {len(stale_prs)} stale open pull requests."
    return {
        "text": summary,
        "blocks": [
            {
                "type": "header",
                "text": {"type": "plain_text", "text": f"{company} delivery alerts"},
            },
            *[
                {
                    "type": "section",
                    "text": {"type": "mrkdwn", "text": section},
                }
                for section in sections
            ],
        ],
    }


async def _post_to_webhook(webhook_url: str, payload: dict) -> bool:
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            response = await client.post(webhook_url, json=payload)
            response.raise_for_status()
        return True
    except Exception as error:
        logger.error("Slack webhook POST failed (%s)", type(error).__name__)
        return False


async def save_webhook(company_name: str, webhook_url: str) -> dict:
    webhook_url = validate_webhook_url(webhook_url)
    tenant_db = get_tenant_db(company_name)
    await tenant_db.connections.update_one(
        {"integrationType": "slack"},
        {
            "$set": {
                "integrationType": "slack",
                "webhookUrl": webhook_url,
                "status": "connected",
                "updatedAt": datetime.utcnow(),
            },
            "$unset": {
                "lastAlertAt": "",
                "lastAlertHash": "",
                "alertLockUntil": "",
                "alertLockToken": "",
            },
        },
        upsert=True,
    )
    return {"message": "Slack webhook saved."}


async def disconnect_webhook(company_name: str) -> dict:
    tenant_db = get_tenant_db(company_name)
    await tenant_db.connections.delete_one({"integrationType": "slack"})
    return {"message": "Slack webhook disconnected."}


async def send_test_alert(company_name: str) -> dict:
    tenant_db = get_tenant_db(company_name)
    connection = await tenant_db.connections.find_one({"integrationType": "slack"})
    webhook_url = connection.get("webhookUrl") if connection else None
    if not webhook_url:
        return {"status": "not_connected", "sent": False}

    payload = {
        "text": f"Test alert from {_escape_slack_text(company_name)}. Your Slack webhook is connected.",
    }
    if await _post_to_webhook(webhook_url, payload):
        return {"status": "sent", "sent": True}
    return {"status": "error", "sent": False, "error": "Slack delivery failed."}


async def check_alerts(company_name: str, now: datetime | None = None) -> dict:
    now = now or datetime.utcnow()
    tenant_db = get_tenant_db(company_name)
    connection = await tenant_db.connections.find_one({"integrationType": "slack"})
    webhook_url = connection.get("webhookUrl") if connection else None
    if not webhook_url:
        return {
            "status": "not_connected",
            "sent": False,
            "skippedConditions": [
                "Churn spike alert skipped: no stored churn threshold is configured."
            ],
        }

    lock_token = uuid.uuid4().hex
    lock_result = await tenant_db.connections.update_one(
        {
            "integrationType": "slack",
            "webhookUrl": webhook_url,
            "$or": [
                {"alertLockUntil": {"$exists": False}},
                {"alertLockUntil": {"$lte": now}},
            ],
        },
        {
            "$set": {
                "alertLockToken": lock_token,
                "alertLockUntil": now + timedelta(minutes=2),
            }
        },
    )
    if lock_result.matched_count == 0:
        return {
            "status": "skipped",
            "sent": False,
            "reason": "another_alert_check_is_in_progress",
            "skippedConditions": [
                "Churn spike alert skipped: no stored churn threshold is configured."
            ],
        }

    try:
        blocked_issues, stale_prs = await _load_alerts(tenant_db, now)
        condition_hash = _condition_hash(blocked_issues, stale_prs)
        if not blocked_issues and not stale_prs:
            await tenant_db.connections.update_one(
                {"integrationType": "slack", "alertLockToken": lock_token},
                {
                    "$set": {"lastAlertHash": condition_hash},
                    "$unset": {"alertLockToken": "", "alertLockUntil": ""},
                },
            )
            return {
                "status": "skipped",
                "sent": False,
                "reason": "no_active_conditions",
                "blockedIssues": 0,
                "stalePullRequests": 0,
                "skippedConditions": [
                    "Churn spike alert skipped: no stored churn threshold is configured."
                ],
            }

        previous_hash = connection.get("lastAlertHash")
        last_alert_at = parse_dt(connection.get("lastAlertAt"))
        conditions_changed = condition_hash != previous_hash
        cooldown_elapsed = not last_alert_at or now - last_alert_at >= ALERT_COOLDOWN
        if not conditions_changed and not cooldown_elapsed:
            await tenant_db.connections.update_one(
                {"integrationType": "slack", "alertLockToken": lock_token},
                {"$unset": {"alertLockToken": "", "alertLockUntil": ""}},
            )
            return {
                "status": "skipped",
                "sent": False,
                "reason": "conditions_unchanged_within_cooldown",
                "blockedIssues": len(blocked_issues),
                "stalePullRequests": len(stale_prs),
                "skippedConditions": [
                    "Churn spike alert skipped: no stored churn threshold is configured."
                ],
            }

        payload = _build_slack_payload(company_name, blocked_issues, stale_prs)
        if not await _post_to_webhook(webhook_url, payload):
            await tenant_db.connections.update_one(
                {"integrationType": "slack", "alertLockToken": lock_token},
                {"$unset": {"alertLockToken": "", "alertLockUntil": ""}},
            )
            return {
                "status": "error",
                "sent": False,
                "error": "Slack delivery failed.",
                "blockedIssues": len(blocked_issues),
                "stalePullRequests": len(stale_prs),
                "skippedConditions": [
                    "Churn spike alert skipped: no stored churn threshold is configured."
                ],
            }

        await tenant_db.connections.update_one(
            {"integrationType": "slack", "alertLockToken": lock_token},
            {
                "$set": {"lastAlertAt": now, "lastAlertHash": condition_hash},
                "$unset": {"alertLockToken": "", "alertLockUntil": ""},
            },
        )
        return {
            "status": "sent",
            "sent": True,
            "blockedIssues": len(blocked_issues),
            "stalePullRequests": len(stale_prs),
            "skippedConditions": [
                "Churn spike alert skipped: no stored churn threshold is configured."
            ],
        }
    finally:
        await tenant_db.connections.update_one(
            {"integrationType": "slack", "alertLockToken": lock_token},
            {"$unset": {"alertLockToken": "", "alertLockUntil": ""}},
        )


async def check_alerts_after_sync(company_name: str) -> dict:
    try:
        result = await check_alerts(company_name)
        if result.get("status") == "error":
            logger.warning("Slack alert delivery failed after sync for company %s", company_name)
        return result
    except Exception as error:
        logger.error(
            "Slack alert check failed after sync for company %s (%s)",
            company_name,
            type(error).__name__,
        )
        return {"status": "error", "sent": False, "error": "Alert check failed."}
