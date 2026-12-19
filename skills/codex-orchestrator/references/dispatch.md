# Root dispatch procedure

## Reserve before launching

Use one local SQLite file per coordinated run in a private scratch directory outside the repository. Retain its location in the root's working notes for recovery. Use Python 3.9+ on macOS or Linux. The helper records assignments. The root still launches native agents or CLI workers and checks their actual outputs. Keep task descriptions and evidence short and free of secrets.

```sh
scripts="$HOME/.codex/skills/codex-orchestrator/scripts"
run=$(mktemp -d)
repo=$(git rev-parse --show-toplevel)
python3 "$scripts/dispatch.py" "$run/run.db" init -C "$repo"
python3 "$scripts/dispatch.py" "$run/run.db" claim api --goal 'Validate port inputs' --write src/ports.py --write tests/test_ports.py --check 'Run port tests'
```

Replace example paths, IDs and checks with project-specific values. Keep the same absolute run path across shells. For non-Git work use the actual project directory. Use a distinct ID per deliverable. Omit `--write` for a read-only task. Pass repo-relative files or directories, without globs. A successful claim returns the attempt number. Give that ID, attempt and assigned scope to the worker. If the claim fails, reconcile before launching anything. Check for omitted dependencies or indirect collisions such as a shared test database, port, GPU or build directory.

For an isolated coding worker add `--cli` to `claim`. Use the returned absolute `report` path as the output of `worker.py --structured -o` for this attempt. Only a valid completed report at that path enables `accept`. A retry allocates a different path. Check the process exit, review the diff and independently verify the result before accepting it. For native agents the root checks evidence directly.

Claims serialize checks against one run's active reservations. They catch duplicate IDs, more than three reservations, overlapping paths and unmet `--after` prerequisites. They do not lock files, control unregistered workers, or coordinate different runs. A skipped or failed launch must be reconciled like any other unfinished assignment.

## Isolate parallel edits

For a clean, trusted Git baseline, capture one commit before dispatch. Make a separate checkout for each writer. A detached checkout omits local edits, untracked inputs and ignored dependencies. When those matter, prefer a single writer in the existing checkout with independent read-only checks. Preserve user work. Never reset or stash it to prepare an assignment.

```sh
base=$(git -C "$repo" rev-parse HEAD)
git -C "$repo" worktree add --detach "$run/api" "$base"
```

Check command success before dispatch. Give the worker the absolute checkout path, require it to stay there, and request no commits. Use the CLI helper with `-C "$run/api" --structured` if a native worker cannot use that directory within the parent permission boundary. Do not combine Codex's managed `--worktree` option with the helper's `--ephemeral`. Worktrees share repository metadata and are not security sandboxes.

Review `git status --short`, `git diff --check`, and `git diff "$base"` in each checkout. Check HEAD and examine new files separately. Diff against the base omits untracked files. Inspect unexpected changes before proceeding. Bring reviewed edits into the main checkout one at a time, checking each patch with `git apply --check` first. Verify each applied change and run the integrated suite. Remove only owned, clean worktrees after accounting for commits and files. Keep unintegrated changes and report their paths.

## Accept, block, or recover

The root records its own verification. Replace the example evidence with observed results. Only accept when the requested scope is complete. A downstream task can list multiple `--after` IDs. For a high-risk review, give a fresh reviewer the criteria and integrated result without the author's conclusions.

```sh
python3 "$scripts/dispatch.py" "$run/run.db" accept api 1 'Root checked the applied diff and reran all port tests successfully'
python3 "$scripts/dispatch.py" "$run/run.db" claim audit --after api --goal 'Check input regressions' --check 'Reproduce boundary cases'
python3 "$scripts/dispatch.py" "$run/run.db" status
```

After an interruption, use `status` and reconcile with the live agent, process, artifacts and diff. A running record is a reservation, not a heartbeat. Never release it while the worker could still be writing. If the worker stopped and a gap remains, record the blocker. A retry increments the attempt and rechecks availability. Old attempts cannot complete a later one.

```sh
python3 "$scripts/dispatch.py" "$run/run.db" block audit 1 'Worker exited before fixtures were available'
python3 "$scripts/dispatch.py" "$run/run.db" retry audit 'Checked partial results and supplied missing fixtures'
```

Retry once only when justified. Keep blocked tasks visible and do not present downstream work as complete. For genuinely new scope after acceptance, create a new ID and rerun affected checks.
