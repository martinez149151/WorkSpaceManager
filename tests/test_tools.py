import io
import json
import sys
import tempfile
import unittest

from pathlib import Path
from datetime import datetime, timezone
from unittest.mock import patch
from contextlib import redirect_stdout, redirect_stderr

from tools import churn, dora, sbom_diff, safe_paths


class ChurnTests(unittest.TestCase):

    def test_component(self):
        self.assertEqual(churn.component("src/Services/BookingService/a.cs"), "BookingService")
        self.assertEqual(churn.component("src/Shared/a.cs"), "Shared")
        self.assertEqual(churn.component("src\\WebApp\\a.js"), "WebApp")
        self.assertEqual(churn.component("README.md"), "otros")

    def test_parse_numstat(self):
        text = "10\t2\ta.cs\n3\t1\ta.cs\n-\t-\tb.png\ninvalid"
        self.assertEqual(dict(churn.parse_numstat(text)), {"a.cs": [13, 3]})

    def test_aggregate(self):
        files = {
            "src/Services/BookingService/a.cs": [10, 2],
            "src/Services/BookingService/b.cs": [3, 1],
            "tools/dora.py": [5, 0],
        }
        result = churn.aggregate(files)
        self.assertEqual(result["BookingService"], [13, 3])
        self.assertEqual(result["tools"], [5, 0])

    def test_render(self):
        files = {"tools/a.py": [10, 5]}
        md, warnings = churn.render(
            files, churn.aggregate(files), 10, 12, "Churn"
        )
        self.assertIn("| tools | 10 | 5 | 15 |", md)
        self.assertEqual(warnings, [("tools/a.py", 15)])

    def test_main_pr(self):
        with tempfile.TemporaryDirectory(dir=Path.cwd()) as tmp:
            csv = Path(tmp) / "churn.csv"
            md = Path(tmp) / "summary.md"

            args = [
                "churn.py", "--mode", "pr",
                "--csv", str(csv),
                "--summary", str(md),
                "--warn-lines", "5",
            ]

            with patch.object(sys, "argv", args):
                with patch.object(churn, "git_diff", return_value="10\t2\ttools/a.py"):
                    with redirect_stdout(io.StringIO()):
                        self.assertEqual(churn.main(), 0)

            self.assertIn("tools/a.py,tools,10,2,12", csv.read_text())
            self.assertIn("Code churn del Pull Request", md.read_text())

    def test_main_history(self):
        with patch.object(sys, "argv", ["churn.py", "--mode", "history"]):
            with patch.object(churn, "git_history", return_value="") as run:
                with redirect_stdout(io.StringIO()):
                    self.assertEqual(churn.main(), 0)
                run.assert_called_once_with(30)

    def test_run(self):
        with patch.object(churn.subprocess, "run") as run:
            run.return_value.stdout = "resultado"
            self.assertEqual(churn.git_diff("main", "HEAD"), "resultado")


    def test_git_history(self):
        with patch.object(churn.subprocess, "run") as run:
            run.return_value.stdout = "historial"
            self.assertEqual(churn.git_history(30), "historial")


class DoraTests(unittest.TestCase):

    def test_timestamp(self):
        self.assertEqual(
            dora.ts("2026-12-20T10:00:00Z"),
            datetime(2026, 12, 20, 10, tzinfo=timezone.utc)
        )

    def test_decode_many(self):
        self.assertEqual(
            dora.decode_many('[{"id":1}]\n[{"id":2}]'),
            [{"id": 1}, {"id": 2}]
        )
        self.assertEqual(dora.decode_many('{"id":1}'), [{"id": 1}])
        self.assertEqual(dora.decode_many(""), [])

    def test_github_helpers(self):
        with patch.object(dora.subprocess, "run") as run:
            run.return_value.stdout = '[{"id":1}]'
            self.assertEqual(dora.gh_list("repos/owner/repo/deployments"), [{"id": 1}])
            run.return_value.stdout = ""
            self.assertEqual(dora.gh_list("repos/owner/repo/deployments"), [])
            run.return_value.stdout = '{"id":1}'
            self.assertEqual(dora.gh_obj("repos/owner/repo/commits/abc1234"), {"id": 1})

    def test_affected_version(self):
        self.assertEqual(dora.affected_version("Versión afectada: SHA-ABC1234"), "sha-abc1234")
        self.assertIsNone(dora.affected_version("Sin version"))

    def test_matches(self):
        deployment = {"ref": "v1.0.0", "sha": "abc123456789"}
        self.assertTrue(dora.matches(deployment, "v1.0.0"))
        self.assertTrue(dora.matches(deployment, "sha-abc1234"))
        self.assertFalse(dora.matches(deployment, "other"))

    def test_compute(self):
        now = dora.ts("2026-12-21T12:00:00Z")

        deployments = [
            {
                "ref": "v1.0.0",
                "sha": "abc123456789",
                "created_at": "2026-12-20T09:00:00Z",
                "success_at": "2026-12-20T10:00:00Z",
                "succeeded": True,
                "failed": False,
            },
            {
                "ref": "v1.1.0",
                "sha": "def123456789",
                "created_at": "2026-12-20T11:00:00Z",
                "success_at": None,
                "succeeded": False,
                "failed": True,
            },
        ]

        lead_times = [{
            "start": "2026-12-20T08:00:00Z",
            "end": "2026-12-20T10:00:00Z",
        }]

        issues = [{
            "label": "incident",
            "body": "Versión afectada: v1.0.0",
            "created_at": "2026-12-20T10:00:00Z",
            "closed_at": "2026-12-20T11:00:00Z",
        }]

        result = dora.compute(deployments, lead_times, issues, now, 7)

        self.assertEqual(result["deployment_frequency"]["total"], 1)
        self.assertEqual(result["deployment_frequency"]["per_week_avg"], 1)
        self.assertEqual(result["lead_time_for_changes"]["median_hours"], 2)
        self.assertEqual(result["change_failure_rate"]["percent"], 100)
        self.assertEqual(result["mttr"]["mean_hours"], 1)
        self.assertIn("100.0 %", dora.to_markdown(result, "production"))

    def test_empty_metrics(self):
        now = dora.ts("2026-12-21T12:00:00Z")
        result = dora.compute([], [], [], now, 30)
        self.assertEqual(result["deployment_frequency"]["total"], 0)
        self.assertIsNone(result["change_failure_rate"]["percent"])
        self.assertIn("sin datos", dora.to_markdown(result, "production"))

    def test_fetch_deployments(self):
        deployment = {
            "id": 1,
            "sha": "abc1234",
            "ref": "main",
            "created_at": "2026-12-20T09:00:00Z",
        }
        statuses = [{
            "state": "success",
            "created_at": "2026-12-20T10:00:00Z",
        }]

        with patch.object(dora, "gh_list", side_effect=[[deployment], statuses]):
            result = dora.fetch_deployments("owner/repo", "production")

        self.assertTrue(result[0]["succeeded"])
        self.assertFalse(result[0]["failed"])

    def test_fetch_lead_times(self):
        deployments = [{
            "succeeded": True,
            "sha": "abc1234",
            "success_at": "2026-12-20T10:00:00Z",
        }]
        pr = {"number": 1, "merged_at": "2026-12-20T09:00:00Z"}
        commit = {"commit": {"author": {"date": "2026-12-20T08:00:00Z"}}}

        with patch.object(dora, "gh_list", side_effect=[[pr], [commit]]):
            result = dora.fetch_lead_times("owner/repo", deployments)

        self.assertEqual(result[0]["pr"], 1)
        self.assertEqual(result[0]["start"], "2026-12-20T08:00:00Z")

    def test_fetch_issues(self):
        issue = {
            "number": 1,
            "body": "Incidente",
            "created_at": "2026-12-20T10:00:00Z",
            "closed_at": None,
        }

        with patch.object(
            dora, "gh_list",
            side_effect=[[issue, {"pull_request": {}}], [], []]
        ):
            result = dora.fetch_issues("owner/repo")

        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]["label"], "incident")

    def test_main(self):
        with tempfile.TemporaryDirectory(dir=Path.cwd()) as tmp:
            out = Path(tmp) / "dora.json"
            md = Path(tmp) / "dora.md"

            args = [
                "dora.py", "--repo", "owner/repo",
                "--out", str(out), "--summary", str(md)
            ]

            with patch.object(sys, "argv", args):
                with patch.object(dora, "fetch_deployments", return_value=[]):
                    with patch.object(dora, "fetch_lead_times", return_value=[]):
                        with patch.object(dora, "fetch_issues", return_value=[]):
                            with redirect_stdout(io.StringIO()):
                                self.assertEqual(dora.main(), 0)

            self.assertEqual(json.loads(out.read_text())["deployment_frequency"]["total"], 0)
            self.assertIn("DORA", md.read_text())


class SbomTests(unittest.TestCase):

    def component(self, name, version):
        return {
            "type": "library",
            "name": name,
            "version": version,
            "purl": f"pkg:nuget/{name}@{version}",
        }

    def test_load(self):
        with tempfile.TemporaryDirectory(dir=Path.cwd()) as tmp:
            path = Path(tmp) / "sbom.json"

            components = [
                self.component("Polly", "8.4.1"),
                self.component("Polly", "8.4.1"),
                self.component("WorkSpaceManager.Booking", "1.0"),
                {"type": "application"},
                {"type": "library", "purl": "pkg:npm/test"},
            ]

            path.write_text(json.dumps({"components": components}))
            self.assertEqual(dict(sbom_diff.load(path)), {"Polly": {"8.4.1"}})

    def test_diff(self):
        with tempfile.TemporaryDirectory(dir=Path.cwd()) as tmp:
            base = Path(tmp) / "base.json"
            head = Path(tmp) / "head.json"
            output = Path(tmp) / "output.txt"

            base.write_text(json.dumps({"components": [
                self.component("Old", "1.0"),
                self.component("Newtonsoft.Json", "12.0"),
            ]}))

            head.write_text(json.dumps({"components": [
                self.component("Polly", "8.4.1"),
                self.component("Newtonsoft.Json", "13.0"),
            ]}))

            stdout = io.StringIO()

            with patch.object(sys, "argv", ["sbom_diff.py", str(base), str(head)]):
                with patch.dict(sbom_diff.os.environ, {"GITHUB_OUTPUT": str(output)}):
                    with redirect_stdout(stdout):
                        self.assertEqual(sbom_diff.main(), 0)

            self.assertIn("| Polly | 8.4.1 |", stdout.getvalue())
            self.assertIn("| Old | 1.0 |", stdout.getvalue())
            self.assertIn("| Newtonsoft.Json | 12.0 | 13.0 |", stdout.getvalue())
            self.assertEqual(output.read_text(), "changed=true\n")

    def test_no_changes(self):
        with patch.object(sys, "argv", ["sbom_diff.py", "base", "head"]):
            with patch.object(sbom_diff, "load", return_value={}):
                with patch.dict(sbom_diff.os.environ, {}, clear=True):
                    with redirect_stdout(io.StringIO()) as stdout:
                        self.assertEqual(sbom_diff.main(), 0)
                        self.assertIn("No hay cambios", stdout.getvalue())

    def test_invalid_arguments(self):
        with patch.object(sys, "argv", ["sbom_diff.py"]):
            with redirect_stderr(io.StringIO()):
                self.assertEqual(sbom_diff.main(), 2)



class SecurityTests(unittest.TestCase):

    def test_invalid_git_ref(self):
        for value in ("--help", "../main", "main;echo", "a..b"):
            with self.assertRaises(ValueError):
                churn.git_ref(value)

    def test_valid_git_ref(self):
        self.assertEqual(churn.git_ref("origin/main"), "origin/main")

    def test_invalid_history_days(self):
        with self.assertRaises(ValueError):
            churn.git_history(-1)

    def test_invalid_github_endpoint(self):
        for value in ("--help", "../test", "https://example.com"):
            with self.assertRaises(ValueError):
                dora.validate_endpoint(value)

    def test_github_path_traversal(self):
        with self.assertRaises(ValueError):
            dora.validate_endpoint("repos/owner/repo/../test")

    def test_path_traversal(self):
        with self.assertRaises(ValueError):
            safe_paths.safe_path("../outside.json")

    def test_valid_path(self):
        self.assertEqual(
            safe_paths.safe_path("report.json"),
            Path.cwd() / "report.json"
        )

    def test_github_summary(self):
        with tempfile.TemporaryDirectory() as tmp:
            summary = Path(tmp) / "summary.md"
            with patch.dict(
                safe_paths.os.environ,
                {"GITHUB_STEP_SUMMARY": str(summary)}
            ):
                self.assertEqual(
                    safe_paths.safe_path(summary, summary=True),
                    summary.resolve()
                )


if __name__ == "__main__":
    unittest.main()
