"""Local reservation and reconciliation record for authorized research runs.

Does not submit, kill or sandbox jobs. Time, storage and spend limits also belong
on the execution backend. Keep all coordinators on the same trusted CODEX_HOME.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import sqlite3
import sys
import uuid

ACTIVE = ("reserved", "queued", "running", "unknown")
FINAL = ("succeeded", "failed", "cancelled")


def require(ok, message):
    if not ok:
        raise ValueError(message)


def unique(pairs):
    obj = dict(pairs)
    require(len(obj) == len(pairs), "duplicate fields")
    return obj


def identifier(value):
    require(isinstance(value, str) and re.fullmatch(r"[A-Za-z0-9_.-]{1,100}", value),
            "invalid name, tag or backend ID")
    return value


def amounts(data, keys=None):
    require(isinstance(data, dict) and data, "expected nonempty budget object")
    if keys is not None:
        require(data.keys() == keys, "account for every configured budget dimension")
    for key, n in data.items():
        identifier(key)
        require(type(n) is int and n >= 0, "use nonnegative integer units")
    return data


def charge(limit, jobs):
    used = dict.fromkeys(limit, 0)
    for job in jobs:
        for key, n in job.get("actual", job["reserve"]).items():
            used[key] += n
    return {key: limit[key] - used[key] for key in limit}


def reserve(data, jobs, active, remaining):
    require(isinstance(data, dict) and set(data) in (
        {"protocol_sha256", "variant_sha256", "seed", "replicate", "host", "backend", "gpus", "reserve"},
        {"protocol_sha256", "variant_sha256", "seed", "replicate", "host", "backend", "gpus", "reserve", "retry_of"}
    ), "expected protocol_sha256, variant_sha256, seed, replicate, host, backend, gpus, reserve and optional retry_of")
    for key in ("protocol_sha256", "variant_sha256"):
        require(isinstance(data[key], str) and re.fullmatch("[0-9a-f]{64}", data[key]), "invalid SHA-256")
    require(type(data["seed"]) is int and type(data["replicate"]) is int and data["replicate"] >= 0,
            "integer seed and nonnegative replicate required")
    host = identifier(data["host"])
    require(data["backend"] in ("slurm", "gpufleet", "bare"), "invalid backend")
    gpus = data["gpus"]
    require(isinstance(gpus, list) and all(isinstance(g, str) and
            re.fullmatch(r"GPU-[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}", g, re.I)
            for g in gpus), "use full physical GPU UUIDs")
    data["gpus"] = gpus = sorted("GPU-" + g[4:].lower() for g in gpus)
    require(len(set(gpus)) == len(gpus), "duplicate GPU")
    require((not gpus) == (data["backend"] == "slurm"), "Slurm assigns its own GPUs, bare hosts require UUIDs")
    require(host.lower() != "example-cluster" or data["backend"] == "slurm", "example-cluster requires Slurm")
    cost = amounts(data["reserve"], remaining.keys())
    require(any(cost.values()) and all(cost[k] <= remaining[k] for k in cost), "empty or over budget")
    identity = [data[k] for k in ("protocol_sha256", "variant_sha256", "seed", "replicate")]
    trial = hashlib.sha256(json.dumps(identity).encode()).hexdigest()
    prior = [j for j in jobs if j["trial"] == trial]
    if prior:
        last = prior[-1]
        require(last["state"] in ("failed", "cancelled") and last["tag"] == data.get("retry_of"),
                "duplicate trial or stale retry, reconcile first")
    else:
        require("retry_of" not in data, "unknown retry")
    for other in active:
        require(trial != other["trial"], "equivalent trial already active")
        require(not set(gpus).intersection(other["gpus"]), "GPU reserved by another attempt")
    return dict(data, trial=trial, tag="sci-" + uuid.uuid4().hex[:16],
                attempt=len(prior) + 1, state="reserved")


def observe(job, data):
    require(job["state"] in ACTIVE, "terminal attempt is immutable")
    require(isinstance(data, dict) and {"state", "evidence"} <= data.keys()
            <= {"state", "evidence", "backend_id", "actual"}, "expected state, evidence, optional backend_id and actual")
    state = data["state"]
    require(state in (*ACTIVE[1:], *FINAL), "invalid state")
    require(isinstance(data["evidence"], str) and data["evidence"].strip(), "record live evidence")
    backend_id = data.get("backend_id", job.get("backend_id"))
    if backend_id is not None:
        identifier(backend_id)
        require(job.get("backend_id", backend_id) == backend_id, "changed backend ID")
    else:
        require("backend_id" not in data and state in ("unknown", "cancelled", "failed"),
                "live or completed work requires backend_id")
    require(not (job["state"] == "running" and state == "queued"), "stale observation")
    if state in FINAL:
        # Record overruns faithfully. Negative headroom stops new reservations.
        actual = amounts(data.get("actual"), job["reserve"].keys())
        require(backend_id is not None or not any(actual.values()),
                "nonzero usage requires a verified backend ID")
    else:
        require("actual" not in data, "reserve remains held until terminal reconciliation")
    return dict(job, **data)


def fleet(job, rows):
    require(job["backend"] == "gpufleet" and isinstance(rows, list), "expected gpufleet exp list --json")
    matches = [j for j in rows if isinstance(j, dict) and j.get("host") == job["host"]
               and j.get("name") == job["tag"]]
    if len(matches) != 1:
        return dict(state="unknown", evidence="Missing or ambiguous GPU Fleet match, reconcile on host")
    row = matches[0]
    require(sorted(g["uuid"].lower() for g in row["gpus"]) == [u.lower() for u in job["gpus"]], "GPU mismatch")
    state = row["state"]
    require(state in ("starting", "running", "unknown", "succeeded", "failed"), "unsupported GPU Fleet state")
    # A supervisor reporting an exit cannot settle spend or verify remote artifacts.
    return dict(state="running" if state == "running" else "unknown", backend_id=identifier(row["id"]),
                evidence=f"GPU Fleet reported {state}. Verify remote state, costs and artifacts before closing.")


def run(db, project, args, data):
    db.execute("BEGIN IMMEDIATE")
    db.execute("CREATE TABLE IF NOT EXISTS budgets (project TEXT, campaign TEXT, caps TEXT, PRIMARY KEY(project,campaign))")
    db.execute("CREATE TABLE IF NOT EXISTS attempts (tag TEXT PRIMARY KEY, project TEXT, campaign TEXT, state TEXT, body TEXT)")
    db.execute("CREATE TABLE IF NOT EXISTS history (tag TEXT, at TEXT, event TEXT)")
    db.execute("CREATE TABLE IF NOT EXISTS receipts (host TEXT, backend TEXT, remote TEXT, tag TEXT UNIQUE, "
               "PRIMARY KEY(host,backend,remote))")
    scope = project, identifier(args.campaign)
    action = args.action
    if action == "init":
        caps = amounts(data)
        require(all(caps.values()), "caps must be positive")
        db.execute("INSERT INTO budgets VALUES(?,?,?)", (*scope, json.dumps(caps)))
    row = db.execute("SELECT caps FROM budgets WHERE project=? AND campaign=?", scope).fetchone()
    require(row, "unknown campaign, check project and campaign name")
    limit = json.loads(row[0])
    jobs = [json.loads(j[0]) for j in db.execute(
        "SELECT body FROM attempts WHERE project=? AND campaign=? ORDER BY rowid", scope)]
    remaining = charge(limit, jobs)
    if action in ("status", "init"):
        return dict(limit=limit, remaining=remaining, attempts=jobs)
    if action == "history":
        require(any(j["tag"] == args.tag for j in jobs), "unknown attempt")
        return [json.loads(r[0]) for r in db.execute("SELECT event FROM history WHERE tag=? ORDER BY rowid", (args.tag,))]
    if action == "reserve":
        active = [json.loads(r[0]) for r in db.execute("SELECT body FROM attempts WHERE state IN (?,?,?,?)", ACTIVE)]
        job = reserve(data, jobs, active, remaining)
    else:
        job = next((j for j in jobs if j["tag"] == args.tag), None)
        require(job, "unknown attempt")
        previous = job.get("backend_id")
        job = observe(job, fleet(job, data) if action == "fleet" else data)
        if previous is None and "backend_id" in job:
            # A terminal receipt cannot certify another trial. Include scheduler
            # submit time in recyclable IDs. This insert shares the state transaction.
            try:
                db.execute("INSERT INTO receipts VALUES(?,?,?,?)",
                           (job["host"].lower(), job["backend"], job["backend_id"], job["tag"]))
            except sqlite3.IntegrityError:
                raise ValueError("backend receipt already assigned to another attempt") from None
    job["updated"] = datetime.now(timezone.utc).isoformat()
    body = json.dumps(job, ensure_ascii=False)
    if action == "reserve":
        db.execute("INSERT INTO attempts VALUES(?,?,?,?,?)", (job["tag"], *scope, job["state"], body))
    else:
        db.execute("UPDATE attempts SET state=?, body=? WHERE tag=?", (job["state"], body, job["tag"]))
    db.execute("INSERT INTO history VALUES(?,?,?)", (job["tag"], job["updated"], body))
    return job


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("-C", type=Path, default=Path.cwd())
    parser.add_argument("action", choices=("init", "status", "reserve", "observe", "history", "fleet"))
    parser.add_argument("campaign")
    parser.add_argument("tag", nargs="?")
    args = parser.parse_args()
    require((args.action in ("observe", "history", "fleet")) == bool(args.tag), "unexpected or missing tag")
    project = args.C.resolve(strict=True)
    require(project.is_dir(), "project must be a directory")
    data = None
    if args.action not in ("status", "history"):
        require(os.getenv("CODEX_ORCHESTRATOR_LEAF") != "1", "root writes only")
        data = json.load(sys.stdin, object_pairs_hook=unique)
    path = Path(os.getenv("CODEX_HOME") or Path.home() / ".codex") / "research" / "experiments.sqlite3"
    path.parent.mkdir(mode=0o700, exist_ok=True, parents=True)
    if not path.exists():
        path.touch(mode=0o600, exist_ok=True)
    with sqlite3.connect(path, timeout=10) as db:
        result = run(db, str(project), args, data)
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    try:
        main()
    except (OSError, sqlite3.Error, KeyError, TypeError, ValueError, AttributeError, RuntimeError) as exc:
        sys.exit(f"experiments: {exc}")
