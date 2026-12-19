"""Exercise the public CLI in a fresh process for each notebook operation."""
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

SCRIPT = Path(__file__).resolve().parents[1] / "scripts/research.py"


def claim(key, **changes):
    row = dict(id=key, claim="误差降低", source="paper-v2", locator="Table 1", by="Scout")
    return {**row, **changes}


def round_data(*rows, question="误差是否降低？", follow=None):
    return dict(question=question, finding="核对表中结果", next=follow, claims=list(rows))


def audit(key, verdict="supported", reviewer="Checker"):
    return dict(id=key, reviewer=reviewer, verdict=verdict, basis="Checked Table 1, row 2")


class ResearchTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name).resolve()
        self.home = root / "codex"
        self.project = root / "project"
        self.project.mkdir()

    def call(self, *args, data=None, project=None, leaf=False, code=0, raw=None):
        cwd = project or self.project
        env = dict(os.environ, CODEX_HOME=str(self.home), CODEX_ORCHESTRATOR_LEAF=str(int(leaf)))
        result = subprocess.run(
            [sys.executable, "-B", str(SCRIPT), "-C", str(cwd), *args],
            cwd=cwd, env=env, input=raw if raw is not None else json.dumps(data, ensure_ascii=False),
            text=True, capture_output=True, timeout=10,
        )
        self.assertEqual(result.returncode, code, (args, result.stdout, result.stderr))
        if code == 1:
            self.assertIn("research:", result.stderr)
            self.assertNotIn("Traceback", result.stderr)
            return
        return json.loads(result.stdout)

    def test_resume_rounds_in_fresh_processes(self):
        first = round_data(claim("a"), follow="是否控制了预算？")
        self.call("round", "loss", data=first)
        self.assertEqual(self.call("list"), ["loss"])
        saved = self.call("show", "loss")
        self.assertTrue(Path(saved["path"]).is_relative_to(self.home))
        self.assertEqual(saved["project"], str(self.project))
        self.assertEqual(saved["events"][0]["data"], first)
        review = [audit("a")]
        self.call("audit", "loss", data=review)
        second = round_data(claim("b"), question=saved["events"][0]["data"]["next"])
        self.call("round", "loss", data=second)
        resumed = self.call("show", "loss")
        self.assertEqual([e["data"] for e in resumed["events"]], [first, review, second])
        self.assertEqual(resumed["states"], {"a": "supported", "b": "pending"})

    def test_project_isolation_with_identical_topic_and_claim(self):
        other = self.project.parent / "other" / "project"
        other.mkdir(parents=True)
        self.call("round", "loss", data=round_data(claim("a")))
        self.call("audit", "loss", data=[audit("a")])
        self.assertEqual(self.call("list", project=other), [])
        self.call("show", "loss", project=other, code=1)
        self.call("round", "loss", project=other, data=round_data(claim("a")))
        self.assertEqual(self.call("check", "loss", "a", project=other, code=3), {"a": "pending"})
        self.assertEqual(self.call("check", "loss", "a"), {"a": "supported"})

    def test_concurrent_rounds_preserve_both_events(self):
        with ThreadPoolExecutor(max_workers=2) as pool:
            jobs = [pool.submit(self.call, "round", "loss", data=round_data(claim(key)))
                    for key in ("a", "b")]
            for job in jobs:
                job.result()
        saved = self.call("show", "loss")
        self.assertEqual(len(saved["events"]), 2)
        self.assertEqual(saved["states"], {"a": "pending", "b": "pending"})

    def test_only_independent_support_passes_check(self):
        self.call("round", "loss", data=round_data(*(claim(k) for k in "abcd")))
        self.call("audit", "loss", data=[audit("a", reviewer="  sCoUt ")], code=1)
        self.assertEqual(self.call("check", "loss", "a", code=3), {"a": "pending"})
        states = dict(a="supported", b="contradicted", c="partial", d="unavailable")
        self.call("audit", "loss", data=[audit(k, v) for k, v in states.items()])
        self.assertEqual(self.call("check", "loss", "a"), {"a": "supported"})
        for key, verdict in {**states, "absent": "unknown"}.items():
            if key != "a":
                with self.subTest(key=key):
                    self.assertEqual(self.call("check", "loss", "a", key, code=3),
                                     {"a": "supported", key: verdict})

    def test_revision_invalidates_prior_support(self):
        self.call("round", "loss", data=round_data(claim("old")))
        self.call("audit", "loss", data=[audit("old")])
        self.call("check", "loss", "old")
        revised = claim("new", claim="仅在相同预算下误差降低", replaces="old")
        self.call("round", "loss", data=round_data(revised))
        self.assertEqual(self.call("check", "loss", "old", "new", code=3),
                         {"old": "superseded", "new": "pending"})
        self.call("audit", "loss", data=[audit("old")], code=1)
        self.call("audit", "loss", data=[audit("new")])
        self.call("check", "loss", "new")
        self.assertEqual(self.call("check", "loss", "old", code=3), {"old": "superseded"})

    def test_bad_input_and_failed_batches_leave_book_unchanged(self):
        self.call("round", "../escape", data=round_data(claim("a")), code=1)
        self.assertEqual(self.call("list"), [])
        saved = self.call("round", "loss", data=round_data(claim("a"), claim("b")))
        path = Path(saved["path"])
        before = path.read_bytes()
        for action, bad in [
            ("round", round_data(claim("c", replaces="a"), claim("b"))),
            ("round", round_data(claim("c"), claim("c"))),
            ("round", round_data(claim("c", locator=" "))),
            ("round", round_data(claim("c", replaces="missing"))),
            ("round", round_data(claim("c"), follow=[])),
            ("audit", []),
            ("audit", [audit("a"), audit("b", "invalid")]),
            ("audit", [audit("a"), audit("a", "contradicted")]),
            ("audit", [audit("a"), audit("missing")]),
            ("audit", [audit("a"), audit("b", reviewer="Scout")]),
        ]:
            with self.subTest(action=action, data=bad):
                self.call(action, "loss", data=bad, code=1)
                self.assertEqual(path.read_bytes(), before)
        self.call("audit", "loss", raw='[{"id":"a"', code=1)
        self.assertEqual(path.read_bytes(), before)
        self.call("check", "loss", code=1)

    def test_leaf_cannot_create_append_or_audit(self):
        data = round_data(claim("a"))
        self.call("round", "loss", data=data, leaf=True, code=1)
        self.assertEqual(self.call("list"), [])
        self.call("round", "loss", data=data)
        before = self.call("show", "loss")
        self.call("round", "loss", data=round_data(claim("b")), leaf=True, code=1)
        self.call("audit", "loss", data=[audit("a")], leaf=True, code=1)
        self.assertEqual(self.call("show", "loss"), before)

    def test_duplicate_verdict_cannot_turn_contradiction_into_support(self):
        self.call("round", "loss", data=round_data(claim("a")))
        before = self.call("show", "loss")
        raw = ('[{"id":"a","reviewer":"Checker","basis":"Table 1",'
               '"verdict":"contradicted","verdict":"supported"}]')
        self.call("audit", "loss", raw=raw, code=1)
        self.assertEqual(self.call("show", "loss"), before)
        self.assertEqual(self.call("check", "loss", "a", code=3), {"a": "pending"})


if __name__ == "__main__":
    unittest.main()
