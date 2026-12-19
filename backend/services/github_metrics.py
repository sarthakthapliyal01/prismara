from datetime import datetime, timedelta, timezone
from statistics import median


def _as_utc(value):
    if isinstance(value, str):
        try:
            value = datetime.fromisoformat(value.replace("Z", "+00:00"))
        except ValueError:
            return None
    if not isinstance(value, datetime):
        return None
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def _median_hours(values):
    return round(median(values), 2) if values else None


def calculate_github_eng_metrics(pull_requests, now=None):
    now = _as_utc(now) if now else datetime.now(timezone.utc)
    if now is None:
        now = datetime.now(timezone.utc)
    week_start = (now - timedelta(days=now.weekday())).replace(hour=0, minute=0, second=0, microsecond=0)
    weeks = [week_start - timedelta(weeks=offset) for offset in range(7, -1, -1)]
    merged_per_week = {week: 0 for week in weeks}
    merge_durations = []
    review_durations = []
    stale_open_prs = 0
    merged_count = 0
    reviewed_count = 0
    code_pull_requests = 0
    missing_tests_count = 0
    sensitive_changes_count = 0
    files_changed_total = 0
    total = len(pull_requests)

    for pull_request in pull_requests:
        created_at = _as_utc(pull_request.get("prCreatedAt") or pull_request.get("createdAt"))
        merged_at = _as_utc(pull_request.get("prMergedAt"))
        is_merged = str(pull_request.get("merged", "")).lower() in {"yes", "true", "merged"}
        is_open = str(pull_request.get("status", "")).lower() == "open" and not is_merged

        if created_at and is_open and created_at < now - timedelta(days=3):
            stale_open_prs += 1

        if is_merged:
            merged_count += 1
            if merged_at and created_at and merged_at >= created_at:
                merge_durations.append((merged_at - created_at).total_seconds() / (60 * 60))
                bucket = merged_at.replace(hour=0, minute=0, second=0, microsecond=0)
                bucket -= timedelta(days=bucket.weekday())
                if bucket in merged_per_week:
                    merged_per_week[bucket] += 1

        reviews = pull_request.get("reviews")
        review_times = [
            submitted_at
            for review in reviews if isinstance(review, dict)
            if (submitted_at := _as_utc(review.get("submittedAt")))
        ] if isinstance(reviews, list) else []
        if review_times:
            reviewed_count += 1
            if created_at:
                first_review_at = min(review_times)
                if first_review_at >= created_at:
                    review_durations.append((first_review_at - created_at).total_seconds() / (60 * 60))

        missing_tests = pull_request.get("missingTests") or {}
        code_files = int(missing_tests.get("codeFilesChanged") or 0) if isinstance(missing_tests, dict) else 0
        if code_files > 0:
            code_pull_requests += 1
            if missing_tests.get("hasMissingTests"):
                missing_tests_count += 1
        if pull_request.get("hasSensitiveChanges"):
            sensitive_changes_count += 1
        files_changed_total += max(0, int(pull_request.get("filesChanged") or 0))

    return {
        "totalPullRequests": total,
        "mergedPullRequests": merged_count,
        "medianTimeToMergeHours": _median_hours(merge_durations),
        "medianTimeToFirstReviewHours": _median_hours(review_durations),
        "mergedPerWeek8": [
            {"weekStart": week.date().isoformat(), "count": merged_per_week[week]}
            for week in weeks
        ],
        "staleOpenPrs": stale_open_prs,
        "missingTestsPct": round(missing_tests_count / code_pull_requests * 100, 1) if code_pull_requests else 0,
        "sensitiveChangesPct": round(sensitive_changes_count / total * 100, 1) if total else 0,
        "reviewedPct": round(reviewed_count / total * 100, 1) if total else 0,
        "averageFilesChanged": round(files_changed_total / total, 1) if total else 0,
    }
