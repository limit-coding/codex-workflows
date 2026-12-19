"""Run one role with explicit Codex settings and publish only a fresh final report."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

REPORT_SCHEMA = Path(__file__).resolve().with_name("report.schema.json")
# Role-specific sandbox. Model and effort default to the local configuration.
ROLES = {
    "core": ("workspace-write"),
    "review": ("read-only"),
    "paper": ("read-only"),
    "standard": ("workspace-write"),
    "visual": ("workspace-write"),
    "mechanical": ("workspace-write"),
}


def unique_fields(pairs):
    fields = dict(pairs)
    if len(fields) != len(pairs):
        raise ValueError("duplicate report field")
    return fields


def report_status(data):
    """Validate the JSON shape and the completion rules before publication."""
    report = json.loads(data.decode("utf-8"), object_pairs_hook=unique_fields)
    if not isinstance(report, dict) or set(report) != {"status", "summary", "evidence", "gaps"}:
        raise ValueError("expected exactly status, summary, evidence and gaps")
    status = report["status"]
    if status not in ("completed", "blocked", "partial"):
        raise ValueError("invalid status")
    if not isinstance(report["summary"], str) or not report["summary"].strip():
        raise ValueError("summary must be a nonblank string")
    for key in ("evidence", "gaps"):
        items = report[key]
        if not isinstance(items, list) or not all(isinstance(s, str) and s.strip() for s in items):
            raise ValueError(f"{key} must be an array of nonblank strings")
    if status == "completed":
        if not report["evidence"] or report["gaps"]:
            raise ValueError("completed requires evidence and no gaps")
    elif not report["gaps"]:
        raise ValueError("blocked or partial requires at least one gap")
    return status


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("role", choices=ROLES)
    parser.add_argument("-C", "--cwd", required=True, type=Path)
    parser.add_argument("-o", "--output", required=True, type=Path)
    parser.add_argument("--effort", choices=("medium", "high", "xhigh"))
    parser.add_argument("--read-only", action="store_true", help="Restrict a writing role")
    parser.add_argument("--structured", action="store_true",
                        help="Validate and publish JSON. Blocked or partial reports exit 3")
    parser.add_argument("--dry-run", action="store_true", help="Print routing without invoking Codex")
    args = parser.parse_args()
    root = args.cwd.expanduser().resolve()
    out = args.output.expanduser().absolute()
    if not root.is_dir() or not out.parent.is_dir():
        parser.error("working directory and report directory must exist")
    if os.path.lexists(out):
        parser.error("report path already in use, choose a fresh path")
    sandbox = ROLES[args.role]
    if args.read_only:
        sandbox = "read-only"
    cmd = ["codex", "exec", "-C", str(root), "-s", sandbox,
           "--no-subagents", "--ephemeral"]
    if args.effort:
        cmd.extend(["-c", f'model_reasoning_effort="{args.effort}"'])
    if args.role == "paper":
        cmd.append("--skip-git-repo-check")
    if args.structured:
        cmd.extend(["--output-schema", str(REPORT_SCHEMA)])
    if args.dry_run:
        print(json.dumps({"argv": cmd + ["-o", "<temporary-report>", "-"],
                          "publish": str(out)}, ensure_ascii=False))
        return 0
    if os.environ.get("CODEX_ORCHESTRATOR_LEAF") == "1":
        parser.error("a leaf worker cannot launch another worker")
    prompt = sys.stdin.buffer.read()
    if not prompt.strip():
        parser.error("a worker prompt is required on stdin")

    instructions = (b"You are a leaf Codex worker. Complete only the assignment below. "
                    b"Do not delegate or launch more agents. Report evidence and gaps.")
    if args.structured:
        instructions += (b" Return only JSON matching the schema. Use a nonblank summary and "
                         b"nonblank array entries. Use completed only with concrete evidence "
                         b"and no gaps. For partial or blocked, list remaining gaps.")
    prompt = instructions + b"\n\n" + prompt

    # Reserve the destination before any edits, including during concurrent launches.
    lock = out.with_name("." + out.name + ".lock")
    with lock.open("x"):
        try:
            if os.path.lexists(out):
                parser.error("report path already in use")
            with tempfile.TemporaryDirectory(dir=out.parent) as tmp:
                report = Path(tmp) / ("report.json" if args.structured else "report.md")
                result = subprocess.run(
                    cmd + ["-o", str(report), "-"], input=prompt,
                    env=dict(os.environ, CODEX_ORCHESTRATOR_LEAF="1"),
                )
                if result.returncode:
                    return result.returncode if result.returncode > 0 else 128 - result.returncode
                data = report.read_bytes() if report.is_file() else b""
                if not data.strip():
                    parser.error("Codex returned no final report, inspect the worker's changes")
                if args.structured:
                    try:
                        status = report_status(data)
                    except ValueError as error:
                        parser.error(f"invalid structured report: {error}")
                os.link(report, out)  # Atomic publication without replacing an existing file.
                if args.structured and status != "completed":
                    print(f"worker: {status} report published to {out}", file=sys.stderr)
                    return 3
        finally:
            lock.unlink()
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except OSError as error:
        sys.exit(f"worker: {error}")
