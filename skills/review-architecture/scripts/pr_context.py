"""Read GitHub PRs and their discussions as JSON Lines. Never submits a review."""

import argparse
import json
import re
import subprocess
import sys
from datetime import datetime, timedelta, timezone

API_ERRORS = (OSError, RuntimeError, subprocess.TimeoutExpired, KeyError, ValueError)


def github(endpoint, *, paginate=False):
    cmd = ["gh", "api", "--hostname", "github.com", "--method", "GET", endpoint]
    if paginate:
        cmd.extend(["--paginate", "--slurp"])
    result = subprocess.run(
        cmd, capture_output=True, text=True, timeout=120, check=False
    )
    if result.returncode:
        raise RuntimeError(f"{endpoint}: {result.stderr.strip() or 'gh api failed'}")
    data = json.loads(result.stdout)
    if paginate:
        return [record for page in data for record in page]
    return data


def parse_time(value):
    instant = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if instant.tzinfo is None:
        raise ValueError("Include a UTC offset or Z")
    return instant.astimezone(timezone.utc)


def recent_pulls(repo, start):
    cutoff = start - timedelta(days=14)
    endpoint = f"repos/{repo}/pulls?state=open&sort=created&direction=desc&per_page=100"
    page = 1
    pulls = {}
    while True:
        rows = github(f"{endpoint}&page={page}")
        for pr in rows:
            created = parse_time(pr["created_at"])
            if created < cutoff:
                return pulls
            if created <= start and pr["state"] == "open":
                pulls[pr["number"]] = (pr.get("user") or {}).get("login")
        if len(rows) < 100:
            return pulls
        page += 1


def discussion(endpoint, viewer_id):
    rows = github(f"{endpoint}?per_page=100", paginate=True)
    fields = (
        "id",
        "state",
        "body",
        "html_url",
        "path",
        "line",
        "original_line",
        "side",
        "commit_id",
        "pull_request_review_id",
        "in_reply_to_id",
        "submitted_at",
        "created_at",
        "updated_at",
    )
    for item in rows:
        user = item.get("user") or {}
        yield {
            "author": user.get("login"),
            "mine": user["id"] == viewer_id if user.get("id") else None,
            **{key: item[key] for key in fields if key in item},
        }


def context(repo, number, viewer_id):
    pull = f"repos/{repo}/pulls/{number}"
    pr = github(pull)
    return {
        "number": number,
        "title": pr["title"],
        "url": pr.get("html_url"),
        "body": pr.get("body"),
        "author": (pr.get("user") or {}).get("login"),
        "state": pr["state"],
        "target": pr["base"]["ref"],
        "base": pr["base"]["sha"],
        "head": pr["head"]["sha"],
        "reviews": list(discussion(f"{pull}/reviews", viewer_id)),
        "inline": list(discussion(f"{pull}/comments", viewer_id)),
        "conversation": list(
            discussion(f"repos/{repo}/issues/{number}/comments", viewer_id)
        ),
    }


def emit(row):
    print(json.dumps(row, ensure_ascii=False), flush=True)


def scan(repo, numbers, start, excluded_authors=()):
    viewer = github("user")
    if not viewer.get("login") or not viewer.get("id"):
        raise RuntimeError("Cannot identify the authenticated GitHub user")
    # Limit exclusions to this invocation. An explicit PR never inherits a batch filter.
    pulls = dict.fromkeys(numbers) if numbers else recent_pulls(repo, start)
    excluded = {login.lower() for login in excluded_authors}
    skipped = [n for n, login in pulls.items() if login and login.lower() in excluded]
    emit(
        {
            "repo": repo,
            "viewer": viewer["login"],
            "viewer_id": viewer["id"],
            "start": start.isoformat(),
            "total": len(pulls),
            "author_skips": skipped,
        }
    )
    failed = False
    for number, author in pulls.items():
        if number in skipped:
            continue
        try:
            if not numbers and excluded and not author:
                raise RuntimeError("Missing PR author in the batch listing")
            emit(context(repo, number, viewer["id"]))
        except API_ERRORS as exc:
            emit({"number": number, "error": str(exc)})
            failed = True
    return int(failed)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repo", help="OWNER/REPO on github.com")
    parser.add_argument(
        "numbers", type=int, nargs="*", help="Explicit PRs instead of a 14-day scan"
    )
    parser.add_argument(
        "--at", type=parse_time, help="Batch start time, e.g. 2026-12-25T04:00:00Z"
    )
    parser.add_argument(
        "--exclude-author",
        action="append",
        default=[],
        metavar="LOGIN",
        help="Skip a PR author before reading discussions (batch only, repeatable)",
    )
    args = parser.parse_args()
    if not re.fullmatch(r"[a-zA-Z0-9-]+/(?!\.{1,2}$)[a-zA-Z0-9_.-]+", args.repo):
        parser.error("Expected OWNER/REPO")
    if any(n < 1 for n in args.numbers):
        parser.error("PR numbers must be positive")
    if args.numbers and (args.at or args.exclude_author):
        parser.error("--at and --exclude-author only apply to batch scans")
    if any(
        not login or login.startswith("@") or any(c.isspace() for c in login)
        for login in args.exclude_author
    ):
        parser.error("Use one GitHub login per --exclude-author, without @")
    try:
        return scan(
            args.repo,
            args.numbers,
            args.at or datetime.now(timezone.utc),
            args.exclude_author,
        )
    except API_ERRORS as exc:
        sys.exit(f"Cannot collect PR context: {exc}")


if __name__ == "__main__":
    sys.exit(main())
