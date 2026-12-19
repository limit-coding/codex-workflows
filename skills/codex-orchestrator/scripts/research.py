"""Project-scoped research notes. Only the root records source checks and conclusions."""
import argparse
from datetime import datetime, timezone
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import sys
import tempfile

VERDICTS = ("supported", "partial", "contradicted", "unavailable")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def unique_fields(pairs):
    obj = dict(pairs)
    require(len(obj) == len(pairs), "duplicate JSON key")
    return obj


def fields(row, names, optional=()):
    require(isinstance(row, dict) and set(names) <= row.keys() <= set(names) | set(optional),
            f"expected {names}, optional {optional}")
    for name in row:
        if name not in ("claims", "next", "artifacts"):
            require(isinstance(row[name], str) and row[name].strip(), f"missing {name}")


def valid_id(key):
    require(re.fullmatch(r"[a-zA-Z0-9_-]{1,80}", key), "use an alphanumeric ID, dash or underscore")


def artifact_digest(root, name):
    require(isinstance(name, str) and name.strip(), "expected an artifact path")
    parts = name.split("/")
    require(not any(part in ("", ".", "..") for part in parts), "use a project-relative artifact path")
    # Open each component relative to the previous directory, without following links.
    flags = os.O_RDONLY | os.O_NOFOLLOW
    fd = os.open(root, flags | os.O_DIRECTORY)
    try:
        for part in parts[:-1]:
            child = os.open(part, flags | os.O_DIRECTORY, dir_fd=fd)
            os.close(fd)
            fd = child
        file_fd = os.open(parts[-1], flags | os.O_NONBLOCK | os.O_NOCTTY, dir_fd=fd)
    finally:
        os.close(fd)
    with os.fdopen(file_fd, "rb", buffering=0) as stream:
        require(stat.S_ISREG(os.fstat(file_fd).st_mode), f"not a regular file: {name}")
        digest = hashlib.sha256()
        while chunk := stream.read(1024 * 1024):
            digest.update(chunk)
        return digest.hexdigest()


def evidence_state(root, item, strict=False):
    state = item["state"]
    if state == "superseded":
        return state
    if "artifacts" not in item:
        return "unbound" if strict and state == "supported" else state
    pins = item["artifacts"]
    if not isinstance(pins, list) or not pins:
        return "stale"
    try:
        for pin in pins:
            if artifact_digest(root, pin["path"]) != pin["sha256"]:
                return "stale"
    except (OSError, ValueError, TypeError, KeyError):
        return "stale"
    return state


def current(book):
    entries = {}
    for event in book["events"]:
        if event["kind"] == "round":
            for item in event["data"]["claims"]:
                if "replaces" in item:
                    entries[item["replaces"]]["state"] = "superseded"
                entries[item["id"]] = {**item, "state": "pending"}
        else:
            for review in event["data"]:
                entries[review["id"]].update(state=review["verdict"], audit=review)
    return entries


def append(book, kind, data):
    entries = current(book)
    if kind == "round":
        fields(data, ("question", "finding", "next", "claims"))
        follow = data["next"]
        require(follow is None or isinstance(follow, str) and follow.strip(), "next must be a question or null")
        require(isinstance(data["claims"], list), "claims must be a list")
        for row in data["claims"]:
            fields(row, ("id", "claim", "source", "locator", "by"), ("replaces", "artifacts"))
            key = row["id"]
            valid_id(key)
            require(key not in entries, f"claim {key} already exists")
            if "artifacts" in row:
                names = row["artifacts"]
                require(isinstance(names, list) and names, "expected a nonempty artifact list")
                require(all(isinstance(name, str) for name in names) and len(set(names)) == len(names),
                        "expected unique artifact paths")
                row["artifacts"] = [dict(path=name, sha256=artifact_digest(book["project"], name))
                                    for name in names]
            if "replaces" in row:
                old = entries.get(row["replaces"])
                require(old and old["state"] != "superseded", "replacement requires an active claim")
                old["state"] = "superseded"
            entries[key] = {**row, "state": "pending"}
    else:
        require(isinstance(data, list) and data, "expected a nonempty audit array")
        seen = set()
        for row in data:
            fields(row, ("id", "reviewer", "verdict", "basis"))
            key = row["id"]
            item = entries.get(key)
            require(item and item["state"] != "superseded" and key not in seen,
                    f"unknown, duplicate or superseded claim {key}")
            seen.add(key)
            require(row["reviewer"].strip().casefold() != item["by"].strip().casefold(),
                    "a scout cannot independently verify its own claim")
            require(row["verdict"] in VERDICTS, f"allowed verdicts: {VERDICTS}")
            if row["verdict"] == "supported":
                require(evidence_state(book["project"], item) != "stale", f"stale evidence for {key}")
    book["events"].append(dict(kind=kind, at=datetime.now(timezone.utc).isoformat(), data=data))


def save(path, book):
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False) as f:
        tmp = Path(f.name)
        try:
            json.dump(book, f, ensure_ascii=False, indent=2)
            f.write("\n")
            f.flush()
            os.fsync(f.fileno())
        except BaseException:
            tmp.unlink(missing_ok=True)
            raise
    try:
        os.replace(tmp, path)
    finally:
        tmp.unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("-C", type=Path, default=Path.cwd(), help="stable project directory")
    parser.add_argument("action", choices=("list", "show", "round", "audit", "check"))
    parser.add_argument("topic", nargs="?")
    parser.add_argument("ids", nargs="*")
    parser.add_argument("--strict", action="store_true", help="require artifact bindings for checked claims")
    args = parser.parse_intermixed_args()
    require(not args.strict or args.action == "check", "--strict is only for check")
    root = args.C.expanduser().resolve(strict=True)
    require(root.is_dir(), "choose a project directory")
    digest = hashlib.sha256(os.fsencode(root)).hexdigest()[:24]
    directory = Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex") / "research" / digest
    if args.action == "list":
        require(not args.topic, "list takes no topic")
        print(json.dumps(sorted(p.stem for p in directory.glob("*.json"))))
        return 0
    require(args.topic, "provide a topic slug")
    valid_id(args.topic)
    require(bool(args.ids) == (args.action == "check"), "provide one or more claim IDs only for check")
    path = directory / (args.topic + ".json")
    change = args.action in ("round", "audit")
    if change:
        require(os.environ.get("CODEX_ORCHESTRATOR_LEAF") != "1", "root writes only")
        data = json.load(sys.stdin, object_pairs_hook=unique_fields)
        directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    require(path.exists() or args.action == "round", "no such notebook")
    with path.with_suffix(".lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX if change else fcntl.LOCK_SH)
        book = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique_fields) if path.exists() else dict(
            project=str(root), topic=args.topic, events=[])
        require(book["project"] == str(root) and book["topic"] == args.topic, "notebook mismatch")
        if change:
            append(book, args.action, data)
            save(path, book)
        entries = current(book)
        if args.action == "check":
            result = {key: evidence_state(root, entries[key], args.strict) if key in entries else "unknown"
                      for key in args.ids}
            print(json.dumps(result))
            return 0 if all(v == "supported" for v in result.values()) else 3
        states = {key: evidence_state(root, item) for key, item in entries.items()}
        result = dict(path=str(path), states=states)
        if args.action == "show":
            result.update(book)
        print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, KeyError, ValueError, TypeError) as exc:
        sys.exit(f"research: {exc}")
