"""Read GitHub PRs and discussions as JSON Lines. Never posts a review."""

import argparse
import json
import re
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from itertools import count

API_ERRORS = (OSError, RuntimeError, subprocess.TimeoutExpired, KeyError, ValueError)
COMMENT_FIELDS = (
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


def github(endpoint, *, paginate=False):
    cmd = ["gh", "api", "--hostname", "github.com", "--method", "GET", endpoint]
    if paginate:
        cmd.extend(["--paginate", "--slurp"])
    result = subprocess.run(cmd, capture_output=True, text=True, timeout=120, check=False)
    if result.returncode:
        raise RuntimeError(f"{endpoint}: {result.stderr.strip() or 'gh api failed'}")
    data = json.loads(result.stdout)
    return [row for page in data for row in page] if paginate else data


def parse_time(value):
    instant = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if instant.tzinfo is None:
        raise ValueError("Include a UTC offset or Z")
    return instant.astimezone(timezone.utc)


def recent_pulls(repo, start):
    """Stop paging at the cutoff. Key by PR number in case a page shifts."""
    cutoff = start - timedelta(days=14)
    endpoint = f"repos/{repo}/pulls?state=open&sort=created&direction=desc&per_page=100"
    pulls = {}
    for page in count(1):
        rows = github(f"{endpoint}&page={page}")
        for pr in rows:
            created = parse_time(pr["created_at"])
            if created < cutoff:
                return pulls
            if created <= start and pr["state"] == "open":
                pulls[pr["number"]] = pr
        if len(rows) < 100:
            return pulls


def discussion(endpoint, viewer_id):
    comments = []
    for item in github(f"{endpoint}?per_page=100", paginate=True):
        user = item.get("user") or {}
        comment = {key: item[key] for key in COMMENT_FIELDS if key in item}
        comment["author"] = user.get("login")
        comment["mine"] = user["id"] == viewer_id if user.get("id") else None
        comments.append(comment)
    return comments


def author(pr):
    return (pr.get("user") or {}).get("login") or ""


def context(repo, pr, viewer_id):
    number = pr["number"]
    pull = f"repos/{repo}/pulls/{number}"
    return {
        "number": number,
        "title": pr["title"],
        "url": pr.get("html_url"),
        "body": pr.get("body"),
        "author": author(pr) or None,
        "state": pr["state"],
        "target": pr["base"]["ref"],
        "base": pr["base"]["sha"],
        "head": pr["head"]["sha"],
        "reviews": discussion(f"{pull}/reviews", viewer_id),
        "inline": discussion(f"{pull}/comments", viewer_id),
        "conversation": discussion(f"repos/{repo}/issues/{number}/comments", viewer_id),
    }


def emit(row):
    print(json.dumps(row, ensure_ascii=False), flush=True)


def scan(repo, numbers, start, excluded_authors=()):
    viewer = github("user")
    if not viewer.get("login") or not viewer.get("id"):
        raise RuntimeError("Cannot identify the authenticated GitHub user")

    pulls = dict.fromkeys(numbers) if numbers else recent_pulls(repo, start)
    excluded = {login.lower() for login in excluded_authors}
    skipped = [n for n, pr in pulls.items() if pr and author(pr).lower() in excluded]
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

    for number in skipped:
        del pulls[number]

    failed = False
    for number, pr in pulls.items():
        try:
            if pr is None:  # Explicit PR or a fresh check before publication.
                pr = github(f"repos/{repo}/pulls/{number}")
            elif excluded and not author(pr):
                raise RuntimeError("Missing PR author in the batch listing")
            emit(context(repo, pr, viewer["id"]))
        except API_ERRORS as exc:
            emit({"number": number, "error": str(exc)})
            failed = True
    return int(failed)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repo", metavar="OWNER/REPO")
    parser.add_argument(
        "numbers", type=int, nargs="*", help="PRs to read instead of scanning 14 days"
    )
    parser.add_argument("--at", type=parse_time, help="Batch start, e.g. 2026-12-25T04:00:00Z")
    parser.add_argument(
        "--exclude-author",
        action="append",
        default=[],
        metavar="LOGIN",
        help="Skip this author in batch scans (repeatable)",
    )
    args = parser.parse_args(argv)
    if not re.fullmatch(r"[a-zA-Z0-9-]+/(?!\.{1,2}$)[a-zA-Z0-9_.-]+", args.repo):
        parser.error("Expected OWNER/REPO")
    if any(n < 1 for n in args.numbers):
        parser.error("PR numbers must be positive")
    if args.numbers and (args.at or args.exclude_author):
        parser.error("--at and --exclude-author only apply to batch scans")
    if any(not re.fullmatch(r"[^@\s]+", name) for name in args.exclude_author):
        parser.error("Use one login per --exclude-author, without @")
    start = args.at or datetime.now(timezone.utc)
    try:
        return scan(args.repo, args.numbers, start, args.exclude_author)
    except API_ERRORS as exc:
        sys.exit(f"Cannot collect PR context: {exc}")


if __name__ == "__main__":
    sys.exit(main())
