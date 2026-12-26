"""Offline GitHub fixtures. No account, network or token needed."""

import io
import json
import sys
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from subprocess import CompletedProcess
from unittest.mock import patch

sys.path.insert(
    0, str(Path(__file__).resolve().parents[1] / "skills/review-architecture/scripts")
)
import pr_context as pr

REPO = "example/cache"
START = pr.parse_time("2026-12-25T12:00:00+08:00")
VIEWER = {"login": "reviewer", "id": 11}


def listed(n, author, created="2026-12-25T04:00:00Z"):
    return {
        "number": n,
        "state": "open",
        "created_at": created,
        "user": {"login": author},
    }


def detail(n, author="dev"):
    return {
        **listed(n, author),
        "title": "缓存写入",
        "base": {"ref": "develop", "sha": "base"},
        "head": {"sha": "current"},
    }


class ReviewContextTest(unittest.TestCase):
    def collect(self, repo, numbers, excluded_authors=()):
        output = io.StringIO()
        with redirect_stdout(output):
            code = pr.scan(repo, numbers, START, excluded_authors)
        return code, [json.loads(line) for line in output.getvalue().splitlines()]

    def test_two_pages_inclusive_window_and_author_filter_before_history(self):
        first = [listed(105, "dev", "2026-12-25T04:00:01Z"), listed(104, "BuILd-Bot")]
        first.extend(listed(n, "dev") for n in range(103, 5, -1))
        second = [
            listed(6, "dev"),  # repeated while paging
            listed(5, "TEST-BOT"),
            listed(4, "dev"),
            listed(3, "dev"),
            listed(2, "dev", "2026-12-11T04:00:00Z"),
            listed(1, "dev", "2026-12-11T03:59:59Z"),
        ]
        with (
            patch.object(pr, "github", side_effect=[VIEWER, first, second]),
            patch.object(pr, "context", side_effect=lambda repo, n, uid: {"number": n}),
        ):
            code, rows = self.collect(REPO, [], ["build-bot", "test-bot"])
        self.assertEqual(code, 0)
        self.assertEqual(rows[0]["total"], 103)
        self.assertEqual(rows[0]["author_skips"], [104, 5])
        self.assertEqual(
            [row["number"] for row in rows[1:]], [*range(103, 5, -1), 4, 3, 2]
        )

    def test_no_author_is_excluded_by_default(self):
        with patch.object(
            pr, "github", side_effect=[VIEWER, detail(9, "test-bot"), [], [], []]
        ):
            code, rows = self.collect(REPO, [9, 9])
        self.assertEqual((code, len(rows), rows[1]["author"]), (0, 2, "test-bot"))
        with patch.object(
            pr,
            "github",
            side_effect=[
                VIEWER,
                [listed(9, "test-bot")],
                detail(9, "test-bot"),
                [],
                [],
                [],
            ],
        ):
            code, rows = self.collect(REPO, [])
        self.assertEqual((code, rows[0]["author_skips"], rows[1]["number"]), (0, [], 9))

    def test_cli_exclusions_are_repeatable_and_batch_only(self):
        args = [
            "pr_context.py",
            REPO,
            "--exclude-author",
            "test-bot",
            "--exclude-author",
            "build-bot",
        ]
        with (
            patch.object(sys, "argv", args),
            patch.object(pr, "scan", return_value=0) as scan,
        ):
            self.assertEqual(pr.main(), 0)
            self.assertEqual(scan.call_args.args[-1], ["test-bot", "build-bot"])
        with (
            patch.object(sys, "argv", [*args, "4"]),
            patch.object(sys, "stderr", io.StringIO()),
            patch.object(pr, "github") as api,
        ):
            with self.assertRaises(SystemExit) as exc:
                pr.main()
            self.assertEqual(exc.exception.code, 2)
            api.assert_not_called()

    def test_unknown_batch_author_does_not_bypass_requested_filter(self):
        replies = [VIEWER, [listed(2, None), listed(1, "Dev")]]
        with patch.object(pr, "github", side_effect=replies):
            code, (header, failed) = self.collect(REPO, [], ["dev"])
        self.assertEqual(header["author_skips"], [1])
        self.assertEqual(failed["number"], 2)
        self.assertIn("error", failed)
        self.assertNotEqual(code, 0)

    def test_read_only_and_preserves_review_links_across_pages(self):
        old = {"id": 12, "user": {"id": 11, "login": "oldname"}, "commit_id": "old"}
        peer = {"id": 18, "user": {"id": 20, "login": "peer"}}
        responses = iter(
            [
                VIEWER,
                detail(4),
                [[peer], [{**old, "state": "COMMENTED", "body": ""}]],
                [
                    [peer],
                    [
                        {
                            **old,
                            "id": 13,
                            "pull_request_review_id": 12,
                            "line": None,
                            "original_line": 7,
                            "body": "旧版触发条件",
                        }
                    ],
                ],
                [[peer], [{**old, "id": 14, "body": "稍后看"}]],
            ]
        )

        def fake_run(cmd, **kwargs):
            self.assertEqual(cmd[cmd.index("--method") + 1], "GET")
            if any("per_page" in arg for arg in cmd):
                self.assertIn("--paginate", cmd)
                self.assertIn("--slurp", cmd)
            return CompletedProcess(cmd, 0, stdout=json.dumps(next(responses)))

        with patch.object(pr.subprocess, "run", side_effect=fake_run):
            code, (_, row) = self.collect(REPO, [4])
        self.assertEqual(code, 0)
        for kind in ("reviews", "inline", "conversation"):
            self.assertEqual([c["mine"] for c in row[kind]], [False, True])
        comment = row["inline"][1]
        self.assertEqual(comment["pull_request_review_id"], row["reviews"][1]["id"])
        self.assertEqual((comment["commit_id"], comment["original_line"]), ("old", 7))

    def test_missing_history_is_not_an_empty_discussion(self):
        replies = [
            VIEWER,
            detail(5),
            [],
            [],
            RuntimeError("HTTP 502"),
            detail(4),
            [],
            [],
            [],
        ]
        with patch.object(pr, "github", side_effect=replies):
            code, (_, failed, complete) = self.collect(REPO, [5, 4])
        self.assertNotEqual(code, 0)
        self.assertEqual(failed, {"number": 5, "error": "HTTP 502"})
        self.assertEqual(complete["conversation"], [])

    def test_missing_account_stops_before_discussion(self):
        with patch.object(pr, "github", return_value={}) as api:
            with self.assertRaises(RuntimeError):
                self.collect(REPO, [4])
            api.assert_called_once_with("user")


if __name__ == "__main__":
    unittest.main()
