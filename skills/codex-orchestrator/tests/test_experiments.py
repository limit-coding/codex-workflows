"""Exercise reservation behavior across fresh roots. All backend inputs are synthetic."""
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

SCRIPT = Path(__file__).resolve().parents[1] / "scripts/experiments.py"
DEVICE = "GPU-abcdef01-0000-0000-0000-000000000012"


def request(**kwargs):
    return {**dict(protocol_sha256="1"*64, variant_sha256="2"*64, seed=1, replicate=0,
                   gpus=[DEVICE], backend="gpufleet", host="example-node", reserve={"seconds": 6}), **kwargs}


class Reservations(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.other = self.root / "other"
        self.other.mkdir()
        self.call("init", {"seconds": 10})

    def invoke(self, action, data=None, tag=None, project=None, leaf=False):
        return subprocess.run(
            [sys.executable, "-B", str(SCRIPT), "-C", str(project or self.root), action, "study",
             *([tag] if tag else [])], input=json.dumps(data), text=True, capture_output=True, timeout=15,
            env=dict(os.environ, CODEX_HOME=str(self.root / "codex"), CODEX_ORCHESTRATOR_LEAF=str(int(leaf))))

    def call(self, *args, code=0, **kwargs):
        result = self.invoke(*args, **kwargs)
        self.assertEqual(result.returncode, code, result.stderr)
        self.assertNotIn("Traceback", result.stderr)
        if code == 0:
            return json.loads(result.stdout)

    def test_atomic_reserve_and_reopen(self):
        with ThreadPoolExecutor(2) as pool:
            results = list(pool.map(lambda _: self.invoke("reserve", request()), range(2)))
        self.assertEqual(sorted(r.returncode for r in results), [0, 1])
        saved = self.call("status")
        self.assertEqual(saved["remaining"], {"seconds": 4})
        self.assertEqual(len(saved["attempts"]), 1)
        self.call("init", {"seconds": 100}, code=1)
        self.call("reserve", request(seed=2, gpus=[], backend="slurm"), code=1)

    def test_unknown_and_fleet_reconciliation(self):
        tag = self.call("reserve", request())["tag"]
        self.assertEqual(self.call("fleet", [], tag)["state"], "unknown")
        row = dict(id="123456789abc", name=tag, state="running", host="example-node", gpus=[dict(uuid=DEVICE)])
        self.assertEqual(self.call("fleet", [row], tag)["state"], "running")
        self.call("fleet", [dict(row, id="different")], tag, code=1)
        self.call("fleet", [dict(row, gpus=[])], tag, code=1)
        self.assertEqual(self.call("fleet", [dict(row, state="succeeded")], tag)["state"], "unknown")
        self.call("reserve", request(reserve={"seconds": 1}, retry_of=tag), code=1)
        self.call("observe", dict(state="succeeded", evidence="ok"), tag, code=1)
        done = dict(state="succeeded", evidence="exit file", actual={"seconds": 4})
        self.call("observe", done, tag)
        self.call("observe", done, tag, code=1)
        self.call("reserve", request(), code=1)
        self.assertEqual(self.call("status")["remaining"]["seconds"], 6)
        self.assertEqual([e["state"] for e in self.call("history", tag=tag)],
                         ["reserved", "unknown", "running", "unknown", "succeeded"])

    def test_shared_gpu_and_logical_dedup(self):
        self.call("init", {"seconds": 50}, project=self.other)
        self.call("reserve", request())
        self.call("reserve", request(seed=2, gpus=[DEVICE.upper()]), project=self.other, code=1)
        self.call("reserve", request(backend="slurm", gpus=[]), project=self.other, code=1)
        self.call("reserve", request(seed=2, backend="slurm", gpus=[]), project=self.other)

    def test_retry_is_separate_and_overruns_visible(self):
        first = self.call("reserve", request())["tag"]
        self.call("observe", dict(state="failed", actual={"seconds": 4}, evidence="verified", backend_id="job1"), first)
        self.call("reserve", request(retry_of="wrong"), code=1)
        again = self.call("reserve", request(retry_of=first))
        self.assertEqual(again["attempt"], 2)
        self.assertNotEqual(first, again["tag"])
        self.call("observe", dict(state="unknown", evidence="old"), first, code=1)
        self.call("observe", dict(state="failed", actual={"seconds": 7}, evidence="timeout", backend_id="job2"), again["tag"])
        self.assertEqual(self.call("status")["remaining"]["seconds"], -1)
        self.call("reserve", request(seed=2), code=1)

    def test_closed_receipt_cannot_be_counted_again(self):
        req = request(gpus=[], backend="slurm", host="example-cluster")
        first = self.call("reserve", req)["tag"]
        receipt = dict(state="succeeded", backend_id="gpu.12345.20261219T033000",
                       actual={"seconds": 2}, evidence="scheduler record")
        self.call("observe", receipt, first)
        self.call("init", {"seconds": 50}, project=self.other)
        other = self.call("reserve", dict(req, seed=2), project=self.other)["tag"]
        self.call("observe", receipt, other, code=1, project=self.other)
        self.assertEqual(self.call("status", project=self.other)["attempts"][0]["state"], "reserved")
        self.call("observe", dict(receipt, backend_id="gpu.12345.20271219T034000"), other, project=self.other)

    def test_lost_id_does_not_settle_spend_and_gpu_roundtrips(self):
        tag = self.call("reserve", request(gpus=[DEVICE.lower()]))["tag"]
        self.call("observe", dict(state="unknown", evidence="lost receipt"), tag)
        close = dict(state="failed", actual={"seconds": 3}, evidence="uncertain")
        self.call("observe", close, tag, code=1)
        saved = self.call("status")
        self.assertEqual(saved["remaining"]["seconds"], 4)
        gpus = saved["attempts"][0]["gpus"]
        self.assertEqual(gpus, [DEVICE])
        self.call("observe", dict(close, actual={"seconds": 0}, evidence="confirmed no launch"), tag)
        self.call("reserve", request(gpus=gpus, retry_of=tag))

    def test_invalid_input_and_permissions(self):
        self.call("reserve", request(), code=1, leaf=True)
        for fields in [dict(host="example-cluster"), dict(seed=True), dict(backend="slurm"), dict(gpus=[]),
                       dict(reserve={"hours": 1}), dict(reserve={"seconds": -1}), dict(reserve={"seconds": 0}),
                       dict(protocol_sha256="bad"), dict(gpus=[DEVICE, DEVICE])]:
            self.call("reserve", request(**fields), code=1)
        self.assertEqual(self.call("status")["attempts"], [])


if __name__ == "__main__":
    unittest.main()
