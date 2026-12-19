"""Root-only task reservations for one Codex run. Never launches tools or agents."""
import argparse
import json
import os
from pathlib import Path
import re
import sqlite3
import sys
import unicodedata


def scope(root, raw):
    path = Path(raw)
    if not raw.strip() or path.is_absolute() or ".." in path.parts or any(c in raw for c in "*?[]"):
        raise ValueError(f"expected a literal project-relative file or directory: {raw!r}")
    # A writer may replace the symlink itself or modify its target.
    target = (root / path).resolve().relative_to(root)
    for item in (path, target):
        if not item.parts or any(part.casefold() == ".git" for part in item.parts):
            raise ValueError("specify a bounded source path outside .git")
    return {path.as_posix(), target.as_posix()}


def reservations(root, task):
    return sorted({name for raw in task["write"] for name in scope(root, raw)})


def overlaps(a, b):
    # Treat case and canonical Unicode variants conservatively on macOS.
    left, right = (Path(unicodedata.normalize("NFC", s.casefold())).parts for s in (a, b))
    size = min(len(left), len(right))
    return left[:size] == right[:size]


def reserve(tasks, task, root):
    for dep in task["after"]:
        if tasks.get(dep, {}).get("state") != "accepted":
            raise ValueError(f"dependency {dep} has not been accepted")
    running = [t for t in tasks.values() if t["state"] == "running"]
    if len(running) >= 3:
        raise ValueError("three tasks already reserved in this run")
    task["reserved"] = reservations(root, task)
    for other in running:
        occupied = set(other.get("reserved", [])) | set(reservations(root, other))
        for a in task["reserved"]:
            for b in occupied:
                if overlaps(a, b):
                    raise ValueError(f"{a} overlaps {other['id']}'s reservation for {b}")
    task["attempt"] += 1
    task["state"] = "running"


def update(args, tasks, root, db):
    key = args.id
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", key):
        raise ValueError("use a short alphanumeric task ID, hyphens or underscores")
    if args.action == "claim":
        if key in tasks:
            raise ValueError("existing ID: check status before considering a retry")
        if not args.goal.strip() or not args.check.strip():
            raise ValueError("specify a goal and an acceptance check")
        task = dict(id=key, goal=args.goal, check=args.check, after=args.after,
                    write=args.write, cli=args.cli, attempt=0, history=[])
        reserve(tasks, task, root)
        tasks[key] = task
    else:
        if key not in tasks:
            raise ValueError(f"unknown task {key}")
        task = tasks[key]
        if args.action == "retry":
            if task["state"] != "blocked" or task["attempt"] >= 2 or not args.reason.strip():
                raise ValueError("only one explicit retry of a blocked task is allowed, with a reason")
            reserve(tasks, task, root)
            task["retry_reason"] = args.reason
        else:
            if task["state"] != "running" or task["attempt"] != args.attempt:
                raise ValueError("stale attempt or task no longer running")
            if not args.evidence.strip():
                raise ValueError("record the root's verification or blocking evidence")
            if args.action == "accept" and task.get("cli"):
                from worker import report_status
                report = Path(task["report"])
                if report.is_symlink() or not report.is_file() or report_status(report.read_bytes()) != "completed":
                    raise ValueError("a valid completed report for this attempt is required")
            task["state"] = "accepted" if args.action == "accept" else "blocked"
            task["history"].append(dict(attempt=args.attempt, state=task["state"],
                                        evidence=args.evidence))
    if args.action in ("claim", "retry") and task.get("cli"):
        report = db.with_name(f"{db.name}.{key}.{task['attempt']}.json")
        if os.path.lexists(report):
            raise ValueError(f"report path already occupied: {report}")
        task["report"] = str(report)
    return task


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("db", type=Path, help="one private SQLite file per run, outside the project")
    commands = parser.add_subparsers(dest="action", required=True)
    init = commands.add_parser("init")
    init.add_argument("-C", "--root", required=True, type=Path)
    commands.add_parser("status")
    claim = commands.add_parser("claim")
    claim.add_argument("id")
    claim.add_argument("--cli", action="store_true", help="require a completed structured report for acceptance")
    claim.add_argument("--goal", required=True)
    claim.add_argument("--check", required=True)
    claim.add_argument("--write", action="append", default=[], help="repeat for each owned path, omit for read-only")
    claim.add_argument("--after", action="append", default=[], help="required accepted task ID, repeatable")
    for name in ("accept", "block"):
        action = commands.add_parser(name)
        action.add_argument("id")
        action.add_argument("attempt", type=int)
        action.add_argument("evidence")
    retry = commands.add_parser("retry")
    retry.add_argument("id")
    retry.add_argument("reason")
    args = parser.parse_args()
    if os.getenv("CODEX_ORCHESTRATOR_LEAF") == "1":
        parser.error("only the coordinator manages reservations")
    db = args.db.expanduser().resolve()
    if args.action == "init":
        root = args.root.expanduser().resolve(strict=True)
        if not root.is_dir() or db.is_relative_to(root):
            parser.error("use a project directory and a separate private scratch directory")
        db.touch(mode=0o600, exist_ok=False)
    elif not db.is_file():
        parser.error("initialize a run first")
    # Serialize checks and mutations. A crash before commit leaves the prior state intact.
    with sqlite3.connect(db) as conn:
        conn.execute("BEGIN IMMEDIATE")
        if args.action == "init":
            conn.execute("CREATE TABLE run (root TEXT, tasks TEXT)")
            conn.execute("INSERT INTO run VALUES (?, '{}')", (str(root),))
        project, data = conn.execute("SELECT root, tasks FROM run").fetchone()
        tasks = json.loads(data)
        if args.action in ("init", "status"):
            output = dict(root=project, tasks=tasks)
        else:
            output = update(args, tasks, Path(project), db)
            conn.execute("UPDATE run SET tasks=?", (json.dumps(tasks, ensure_ascii=False),))
    print(json.dumps(output, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, RuntimeError, sqlite3.Error) as exc:
        sys.exit(f"dispatch: {exc}")
