"""Check paired evaluation records from stdin. Deltas are candidate minus baseline."""
import argparse
import json
import math
import re
import statistics
import sys

ARMS = ("baseline", "candidate")
HEADER = ("version", "metric", "direction", "expected_seeds", "protocol_sha256", "rows")
ROW = ("arm", "seed", "run_id", "protocol_sha256", "intended_checkpoint_sha256",
       "evaluated_checkpoint_sha256", "valid", "value")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def unique_fields(pairs):
    obj = dict(pairs)
    require(len(obj) == len(pairs), "duplicate JSON key")
    return obj


def fields(obj, names, where, optional=()):
    require(isinstance(obj, dict) and set(names) <= obj.keys() <= set(names) | set(optional),
            f"{where}: expected {names}, optional {optional}")


def label(value):
    return isinstance(value, str) and value.strip() and value == value.strip()


def digest(value):
    return isinstance(value, str) and re.fullmatch("[0-9a-f]{64}", value)


def finite(value):
    return type(value) in (int, float) and math.isfinite(value)


def compare(data):
    fields(data, HEADER, "comparison", ("ablation",))
    require(type(data["version"]) is int and data["version"] == 1, "expected version 1")
    require(label(data["metric"]), "expected metric name")
    require(data["direction"] in ("maximize", "minimize"), "expected maximize or minimize")
    seeds = data["expected_seeds"]
    require(isinstance(seeds, list) and seeds and all(type(s) is int for s in seeds)
            and len(set(seeds)) == len(seeds), "expected nonempty distinct integer seeds")
    expected = set(seeds)
    require(digest(data["protocol_sha256"]), "invalid protocol SHA-256")
    result = {key: data[key] for key in ("version", "metric", "direction", "protocol_sha256")}
    if "ablation" in data:
        ablation = data["ablation"]
        fields(ablation, ("factor", *ARMS), "ablation")
        require(all(map(label, ablation.values())) and ablation["baseline"] != ablation["candidate"],
                "expected one named factor with distinct condition labels")
        result["ablation"] = ablation

    require(isinstance(data["rows"], list), "expected rows array")
    records, runs = {}, set()
    for i, row in enumerate(data["rows"]):
        where = f"rows[{i}]"
        fields(row, ROW, where)
        arm, seed, run = row["arm"], row["seed"], row["run_id"]
        require(arm in ARMS and type(seed) is int and seed in expected, f"{where}: unexpected arm or seed")
        require((arm, seed) not in records, f"{where}: duplicate arm and seed")
        require(label(run) and run not in runs, f"{where}: invalid or repeated run_id")
        require(row["protocol_sha256"] == data["protocol_sha256"], f"{where}: protocol mismatch")
        valid, value = row["valid"], row["value"]
        require(type(valid) is bool, f"{where}: expected boolean valid")
        intended, actual = row["intended_checkpoint_sha256"], row["evaluated_checkpoint_sha256"]
        require(digest(intended), f"{where}: invalid intended checkpoint SHA-256")
        require(actual == intended or (not valid and actual is None), f"{where}: checkpoint mismatch")
        require(finite(value) or (not valid and value is None), f"{where}: expected finite metric")
        records[arm, seed] = row
        runs.add(run)

    missing, failed, pairs = [], [], []
    for seed in seeds:
        for arm in ARMS:
            row = records.get((arm, seed))
            if row is None:
                missing.append(dict(arm=arm, seed=seed))
            elif not row["valid"]:
                failed.append(dict(arm=arm, seed=seed, run_id=row["run_id"]))
        if all(records.get((arm, seed), {}).get("valid") for arm in ARMS):
            base, candidate = (records[arm, seed] for arm in ARMS)
            delta = candidate["value"] - base["value"]
            require(finite(delta), f"seed {seed}: nonfinite delta")
            pairs.append(dict(seed=seed, baseline=base["value"], candidate=candidate["value"],
                              baseline_run_id=base["run_id"], candidate_run_id=candidate["run_id"],
                              delta=delta))
    result["coverage"] = dict(expected_pairs=len(seeds), valid_pairs=len(pairs),
                              missing=missing, failed=failed)
    if missing or failed:
        return dict(result, status="incomplete")
    return dict(result, status="comparable", pairs=pairs,
                mean_delta=statistics.mean(pair["delta"] for pair in pairs))


def example():
    rows = []
    for i, value in enumerate((0.5, 0.75, 0.5, 0.375)):
        seed, arm = i // 2, ARMS[i % 2]
        checkpoint = str(i + 1) * 64
        rows.append(dict(arm=arm, seed=seed, run_id=f"{arm}-{seed}", protocol_sha256="a" * 64,
                         intended_checkpoint_sha256=checkpoint, evaluated_checkpoint_sha256=checkpoint,
                         valid=True, value=value))
    return dict(version=1, metric="success_rate", direction="maximize", expected_seeds=[0, 1],
                protocol_sha256="a" * 64, rows=rows,
                ablation=dict(factor="augmentation", baseline="off", candidate="on"))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--example", action="store_true", help="print a synthetic input and exit")
    if parser.parse_args().example:
        print(json.dumps(example(), indent=2))
        return 0
    try:
        result = compare(json.load(sys.stdin, object_pairs_hook=unique_fields))
        print(json.dumps(result, allow_nan=False))
        return 0 if result["status"] == "comparable" else 3
    except (ValueError, OverflowError, RecursionError) as exc:
        print(json.dumps(dict(status="invalid", error=str(exc))))
        return 1


if __name__ == "__main__":
    sys.exit(main())
