"""Exercise worker.py end to end with a temporary stand-in for the Codex CLI."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


WORKER = Path(__file__).resolve().parents[1] / "scripts" / "worker.py"
SCHEMA = WORKER.with_name("report.schema.json")
DONE = {"status": "completed", "summary": "Checked", "evidence": ["2 tests passed"], "gaps": []}
FAKE_CLI = """
import json, os, sys
from pathlib import Path

args = sys.argv[1:]
Path("invocation").write_text(json.dumps([args, sys.stdin.read(), os.environ["CODEX_ORCHESTRATOR_LEAF"]]))
if os.environ.get("CREATE_RIVAL"):
    Path("result").write_text("rival")
Path(args[args.index("-o") + 1]).write_text(os.environ["REPORT"])
sys.exit(int(os.environ["CLI_EXIT"]))
"""


class WorkerTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.output = self.root / "result"
        self.invocation = self.root / "invocation"
        cli = self.root / "codex"
        cli.write_text(f"#!{sys.executable}\n" + FAKE_CLI)
        cli.chmod(0o700)

    def launch(self, report, *flags, cli_exit=0, **env):
        # Restrict PATH to the fake CLI, even if the real Codex is installed.
        return subprocess.run(
            [sys.executable, str(WORKER), "review", "-C", ".", "-o", "result", *flags],
            cwd=self.root, input="Inspect this change.", text=True, capture_output=True,
            env=dict(os.environ, PATH=str(self.root), CODEX_ORCHESTRATOR_LEAF="0",
                     CLI_EXIT=str(cli_exit), REPORT=report) | env,
        )

    def test_completed(self):
        result = self.launch(json.dumps(DONE), "--structured")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(self.output.read_text()), DONE)
        args, prompt, leaf = json.loads(self.invocation.read_text())
        self.assertEqual(args[args.index("--output-schema") + 1], str(SCHEMA))
        schema = json.loads(SCHEMA.read_text())
        self.assertEqual(set(schema["required"]), set(DONE))
        self.assertFalse(schema["additionalProperties"])
        self.assertIn("--no-subagents", args)
        self.assertIn("read-only", args)
        self.assertIn("Inspect this change.", prompt)
        self.assertEqual(leaf, "1")

    def test_incomplete_reports_are_published(self):
        for status in ("blocked", "partial"):
            with self.subTest(status=status):
                report = dict(DONE, status=status, evidence=[], gaps=["Missing fixture"])
                result = self.launch(json.dumps(report), "--structured")
                self.assertEqual(result.returncode, 3, result.stderr)
                self.assertEqual(json.loads(self.output.read_text()), report)
                self.output.unlink()

    def test_invalid_reports_are_not_published(self):
        invalid = [
            "", "not JSON", "[]", "{}", '{"status":"blocked",' + json.dumps(DONE)[1:],
            *[json.dumps(dict(DONE, **change)) for change in (
                {"extra": True}, {"status": "ok"}, {"summary": " "}, {"summary": 1},
                {"evidence": []}, {"evidence": "ok"}, {"evidence": [" "]}, {"evidence": [1]},
                {"gaps": ["unverified"]}, {"status": "blocked"}, {"status": "partial"},
                {"status": "partial", "gaps": [" "]}, {"status": "blocked", "gaps": [None]},
            )],
        ]
        for report in invalid:
            with self.subTest(report=report):
                result = self.launch(report, "--structured")
                self.assertEqual(result.returncode, 2, result.stderr)
                self.assertFalse(self.output.exists())
                self.assertFalse((self.root / ".result.lock").exists())

    def test_plain_text_compatibility(self):
        result = self.launch("Plain findings.\n")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.output.read_text(), "Plain findings.\n")
        self.assertNotIn("--output-schema", json.loads(self.invocation.read_text())[0])

    def test_cli_failure_discards_report(self):
        result = self.launch(json.dumps(DONE), "--structured", cli_exit=7)
        self.assertEqual(result.returncode, 7, result.stderr)
        self.assertFalse(self.output.exists())

    def test_no_overwrite(self):
        self.output.write_text("original")
        result = self.launch(json.dumps(DONE), "--structured")
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse(self.invocation.exists())
        self.assertEqual(self.output.read_text(), "original")

    def test_racing_writer_wins_without_overwrite(self):
        result = self.launch(json.dumps(DONE), "--structured", CREATE_RIVAL="1")
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(self.output.read_text(), "rival")

    def test_leaf_cannot_launch(self):
        result = self.launch(json.dumps(DONE), "--structured", CODEX_ORCHESTRATOR_LEAF="1")
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse(self.invocation.exists())

    def test_dry_run_includes_schema_without_launch(self):
        result = self.launch("", "--structured", "--dry-run")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn(str(SCHEMA), json.loads(result.stdout)["argv"])
        self.assertFalse(self.invocation.exists())
        self.assertFalse(self.output.exists())


if __name__ == "__main__":
    unittest.main()
