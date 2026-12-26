"""Offline tests for the read-only PR collector."""

import io
import json
import sys
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from subprocess import CompletedProcess
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skills/review-architecture/scripts"))
import pr_context as pr

REPO = "example/cache"
START = pr.parse_time("2026-12-25T12:00:00+08:00")
VIEWER = {"login": "reviewer", "id": 11}


def pull(number, author="dev", created="2026-12-25T04:00:00Z"):
    return {
        "number": number,
        "state": "open",
        "created_at": created,
        "user": {"login": author},
        "title": "缓存写入",
        "base": {"ref": "develop", "sha": "base"},
        "head": {"sha": "current"},
    }


def collect(replies, numbers=(), excluded=()):
    output = io.StringIO()
    with patch.object(pr, "github", side_effect=[VIEWER, *replies]), redirect_stdout(output):
        status = pr.scan(REPO, numbers, START, excluded)
    return status, [json.loads(line) for line in output.getvalue().splitlines()]


class ReviewContextTest(unittest.TestCase):
    def test_paging_and_inclusive_window(self):
        page = [pull(102, created="2026-12-25T04:00:01Z")]
        page.extend(pull(n) for n in range(101, 2, -1))
        end = [
            pull(3),
            pull(2, created="2026-12-11T04:00:00Z"),
            pull(1, created="2026-12-11T03:59:59Z"),
        ]
        with patch.object(pr, "github", side_effect=[page, end]):
            self.assertEqual(list(pr.recent_pulls(REPO, START)), list(range(101, 1, -1)))

    def test_filtered_and_unknown_authors_do_not_fetch_discussion(self):
        rows = [pull(3, "Bot"), pull(2, None), pull(1, "DEV")]
        code, (header, failed) = collect([rows], excluded=["bot", "dev"])
        self.assertEqual(header["author_skips"], [3, 1])
        self.assertEqual(failed["number"], 2)
        self.assertIn("error", failed)
        self.assertNotEqual(code, 0)

    def test_batch_and_explicit_pr_without_exclusions(self):
        item = pull(9, "bot")
        for numbers, response in [([], [item]), ([9, 9], item)]:
            code, (header, row) = collect([response, [], [], []], numbers)
            self.assertEqual((code, header["total"], row["author"]), (0, 1, "bot"))

    def test_cli_rejects_batch_options_for_explicit_prs(self):
        with patch.object(sys, "stderr", io.StringIO()), self.assertRaises(SystemExit) as exc:
            pr.main([REPO, "4", "--exclude-author", "bot"])
        self.assertEqual(exc.exception.code, 2)

    def test_paginated_discussions_retain_old_review_links(self):
        old = {"user": {"id": 11, "login": "oldname"}, "commit_id": "old"}
        peer = {"user": {"id": 20}}
        review = {**old, "id": 12, "state": "COMMENTED", "body": ""}
        comment = {**old, "pull_request_review_id": 12, "original_line": 7}
        responses = iter([review, comment, {**old, "body": "稍后看"}])

        def fake_run(cmd, **kwargs):
            self.assertEqual(cmd[cmd.index("--method") + 1], "GET")
            self.assertIn("--paginate", cmd)
            self.assertIn("--slurp", cmd)
            return CompletedProcess(cmd, 0, stdout=json.dumps([[peer], [next(responses)]]))

        with patch.object(pr.subprocess, "run", side_effect=fake_run):
            row = pr.context(REPO, pull(4), 11)
        for kind in ("reviews", "inline", "conversation"):
            self.assertEqual([c["mine"] for c in row[kind]], [False, True])
        inline = row["inline"][1]
        self.assertEqual(inline["pull_request_review_id"], row["reviews"][1]["id"])
        self.assertEqual((inline["commit_id"], inline["original_line"]), ("old", 7))

    def test_missing_history_is_not_an_empty_discussion(self):
        replies = [pull(5), [], [], RuntimeError("HTTP 502"), pull(4), [], [], []]
        code, (_, failed, complete) = collect(replies, [5, 4])
        self.assertNotEqual(code, 0)
        self.assertEqual(failed, {"number": 5, "error": "HTTP 502"})
        self.assertEqual(complete["conversation"], [])

    def test_missing_account_stops_before_discussion(self):
        with patch.object(pr, "github", return_value={}) as api:
            with self.assertRaises(RuntimeError):
                pr.scan(REPO, [4], START)
            api.assert_called_once_with("user")
