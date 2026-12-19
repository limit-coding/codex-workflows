import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

SCRIPT = Path(__file__).resolve().parents[1] / "scripts/dispatch.py"


class DispatchTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        self.repo = root / "project"
        self.repo.mkdir()
        self.cmd = [sys.executable, str(SCRIPT), str(root / "run.db")]
        self.call("init", "-C", self.repo)

    def call(self, *args, ok=True):
        result = subprocess.run(self.cmd + list(args), capture_output=True, text=True)
        self.assertEqual(result.returncode == 0, ok, result.stderr)
        if ok:
            return json.loads(result.stdout)

    @staticmethod
    def assignment(key, *extra):
        return ["claim", key, "--goal", "verify", "--check", "unit tests", *extra]

    def test_path_collisions_and_containment(self):
        (self.repo / "alias").symlink_to(self.repo / "src")
        (self.repo / "outside").symlink_to(self.repo.parent)
        self.call(*self.assignment("one", "--write", "src"))
        for p in ["src/x", "SRC", "alias/y", "../foo", "/etc", "outside/x", ".", ".git", ".GIT/config", "*.py"]:
            self.call(*self.assignment("two", "--write", p), ok=False)
        self.call(*self.assignment("two", "--write", "src2"))

    def test_link_and_target_reserved_across_retargeting(self):
        for name in ("bin", "old", "new"):
            (self.repo / name).mkdir()
        link = self.repo / "bin/tool"
        link.symlink_to("../old/tool")
        self.call(*self.assignment("tool", "--write", "bin/tool"))
        link.unlink()
        link.symlink_to("../new/tool")
        for name in ("bin", "old", "new"):
            self.call(*self.assignment("second", "--write", name), ok=False)
        self.call("block", "tool", "1", "stopped after retarget")
        self.call(*self.assignment("second", "--write", "new"))
        self.call("retry", "tool", "check new target", ok=False)
        self.call("accept", "second", "1", "verified")
        link.unlink()
        link.symlink_to("../.GIT/config")
        self.call("retry", "tool", "metadata target", ok=False)

    def test_dependencies_and_recovery(self):
        self.call(*self.assignment("api", "--write", "api.py"))
        review = self.assignment("review", "--after", "api")
        self.call(*review, ok=False)
        self.call("block", "api", "1", "missing fixture")
        self.call(*review, ok=False)
        self.call("retry", "api", "fixture ready")
        self.call("accept", "api", "1", "stale", ok=False)
        self.call("accept", "api", "2", " ", ok=False)
        self.call("accept", "api", "2", "root ran test_api")
        self.call(*review)
        self.call(*review, ok=False)
        self.assertEqual(len(self.call("status")["tasks"]["api"]["history"]), 2)

    def test_retry_rechecks_and_budget(self):
        self.call(*self.assignment("a", "--write", "lib"))
        self.call("block", "a", "1", "timeout, stopped")
        self.call(*self.assignment("b", "--write", "lib/x"))
        self.call("retry", "a", "retry", ok=False)
        self.call("accept", "b", "1", "verified")
        self.call("retry", "a", "partial work inspected")
        self.call("block", "a", "2", "still missing data")
        self.call("retry", "a", "loop", ok=False)

    def test_cli_acceptance_bound_to_attempt(self):
        job = self.call(*self.assignment("check", "--cli"))
        report = Path(job["report"])
        accept = ["accept", "check", "1", "root verification"]
        self.call(*accept, ok=False)
        blocked = dict(status="blocked", summary="missing", evidence=[], gaps=["missing file"])
        report.write_text(json.dumps(blocked))
        self.call(*accept, ok=False)
        self.call("block", "check", "1", "missing file")
        retry = self.call("retry", "check", "fixture added")
        self.assertNotEqual(retry["report"], str(report))
        accept[2] = "2"
        self.call(*accept, ok=False)
        fresh = Path(retry["report"])
        fresh.write_text("plain text")
        self.call(*accept, ok=False)
        fresh.write_text(json.dumps(dict(status="completed", summary="ok", evidence=["test ok"], gaps=[])))
        self.assertEqual(self.call(*accept)["state"], "accepted")

    def test_atomic_claim_and_slots(self):
        processes = [subprocess.Popen(self.cmd + self.assignment(k, "--write", "file"),
                                      stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                     for k in ("a", "b")]
        self.assertEqual(sorted(p.wait() for p in processes), [0, 1])
        self.call(*self.assignment("c"))
        self.call(*self.assignment("d"))
        self.call(*self.assignment("e"), ok=False)
        self.call("init", "-C", self.repo, ok=False)
        self.assertEqual(len(self.call("status")["tasks"]), 3)

    def test_leaf_guard(self):
        result = subprocess.run(self.cmd + self.assignment("leaf"), capture_output=True,
                                env=dict(os.environ, CODEX_ORCHESTRATOR_LEAF="1"))
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse(self.call("status")["tasks"])


if __name__ == "__main__":
    unittest.main()
