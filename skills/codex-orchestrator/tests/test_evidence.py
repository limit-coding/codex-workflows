"""Evidence binding through the notebook CLI, using isolated project fixtures."""
import hashlib
import os
from pathlib import Path
import unittest

if __package__:
    from . import test_research as notebook
else:
    import test_research as notebook


audit, claim, round_data = notebook.audit, notebook.claim, notebook.round_data


class EvidenceTest(unittest.TestCase):
    setUp = notebook.ResearchTest.setUp
    call = notebook.ResearchTest.call

    def test_bind_and_recheck_files_without_rewriting_history(self):
        run = self.project / "run"
        run.mkdir()
        files = {"run/数据": b"\x00" * (2**20 + 1), "config": b"v1"}
        for name, data in files.items():
            (self.project / name).write_bytes(data)
        self.call("round", "loss", data=round_data(claim("a", artifacts=list(files)), claim("paper")))
        self.call("audit", "loss", data=[audit("a"), audit("paper")])
        saved = self.call("show", "loss")
        self.assertEqual(saved["events"][0]["data"]["claims"][0]["artifacts"],
                         [dict(path=k, sha256=hashlib.sha256(v).hexdigest()) for k, v in files.items()])
        self.assertEqual(self.call("check", "--strict", "loss", "a"), {"a": "supported"})
        self.call("check", "loss", "a", "paper")
        self.assertEqual(self.call("check", "loss", "a", "paper", "--strict", code=3),
                         {"a": "supported", "paper": "unbound"})
        path = Path(saved["path"])
        before = path.read_bytes()
        config = self.project / "config"
        config.write_bytes(b"v2")
        self.assertEqual(self.call("show", "loss")["states"], {"a": "stale", "paper": "supported"})
        self.assertEqual(self.call("check", "loss", "a", code=3), {"a": "stale"})
        self.call("audit", "loss", data=[audit("paper", "partial"), audit("a")], code=1)
        self.assertEqual(path.read_bytes(), before)
        config.write_bytes(files["config"])
        self.call("check", "loss", "a")
        (run / "数据").unlink()
        self.assertEqual(self.call("check", "loss", "a", "--strict", code=3), {"a": "stale"})

    def test_link_swap_rejects_support_and_allows_replacement(self):
        run = self.project / "run"
        run.mkdir()
        (run / "data").write_bytes(b"abc")
        self.call("round", "loss", data=round_data(claim("a", artifacts=["run/data"])))
        run.rename(self.project / "actual")
        run.symlink_to("actual")
        self.call("audit", "loss", data=[audit("a")], code=1)
        self.call("audit", "loss", data=[audit("a", "unavailable")])
        self.assertEqual(self.call("check", "loss", "a", code=3), {"a": "stale"})
        self.call("round", "loss", data=round_data(claim("b", replaces="a", artifacts=["actual/data"])))
        self.assertEqual(self.call("show", "loss")["states"], {"a": "superseded", "b": "pending"})
        self.call("audit", "loss", data=[audit("b")])
        self.call("check", "--strict", "loss", "b")
        self.assertEqual(self.call("check", "loss", "a", code=3), {"a": "superseded"})

    def test_invalid_bindings_reject_whole_round(self):
        regular = self.project / "data"
        regular.write_bytes(b"x")
        (self.project / "link").symlink_to(regular)
        (self.project.parent / "outside").write_bytes(b"x")
        (self.project / "alias").symlink_to(self.project.parent)
        (self.project / "folder").mkdir()
        os.mkfifo(self.project / "pipe")
        for names in [[], None, "data", [""], [None], ["data", "data"], ["missing"],
                      [str(regular)], ["../outside"], ["link"], ["alias/outside"], ["pipe"], ["folder"],
                      [{"path": "data", "sha256": "fake"}]]:
            with self.subTest(names=names):
                self.call("round", "loss", data=round_data(claim("ok"), claim("bad", artifacts=names)), code=1)
        self.assertEqual(self.call("list"), [])


if __name__ == "__main__":
    unittest.main()
