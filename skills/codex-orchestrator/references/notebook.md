# Local research record

Use one stable project directory and a short topic slug. Store concise source anchors, factual findings, open questions and decisions only. Omit private reasoning, chat transcripts, credentials, large quotations and sensitive material. Respect no-save requests. Records are local plain JSON under `$CODEX_HOME/research/<project-hash>/` (default `~/.codex/research/`). Only the coordinator writes them. The helper does not fetch sources, run agents, or prove that a human or worker read anything.

## Find and resume

Set `project` to the stable project root even when working in a subdirectory or temporary worktree. Use a separate slug for a changed research question. For a continuation, list the project records, inspect the matching topic, and resume from its last unresolved check. Never import another project's notes by default. Use current source versions. If storage is unavailable, use session notes and disclose that the record was not saved.

```sh
notes="$HOME/.codex/skills/codex-orchestrator/scripts/research.py"
project="$PWD"
python3 "$notes" -C "$project" list
python3 "$notes" -C "$project" show demo
```

Run `show` only for an existing topic. The first `round` creates the notebook. Retain the same absolute directory and topic across shells.

## Save a round

The following uses synthetic data to show the format. Replace all fields with observed information. Use stable source URLs or revision-qualified file paths, exact locators and actual contributor IDs. Each claim represents one statement–source pair. When several references are cited for a statement, track each pair.

```sh
python3 "$notes" -C "$project" round demo <<'JSON'
{"question":"Does the ablation hold data fixed?","finding":"The table lists equal counts. Split compatibility remains open.","next":"Check the split in the appendix.","claims":[{"id":"C1","claim":"Both methods used 100 examples.","source":"example-paper-v1.pdf","locator":"Table 2, rows A and B","by":"scout-a"}]}
JSON
```

Use an empty `claims` array for an inconclusive search and `next: null` when no new search is warranted. Include the stopping reason in `finding`. Add another round only when useful. To correct or update C1, append a new claim with a new ID and `"replaces":"C1"`. This retires C1 and the new wording starts pending. Recheck dependent statements separately.

## Verify exact claims

Record each independent check only after the reviewer has inspected the original evidence. Supply a distinct reviewer ID and a basis with a source anchor. Keep unsupported candidates in the history without citing them. A later audit updates the current verdict while retaining past decisions.

```sh
python3 "$notes" -C "$project" audit demo <<'JSON'
[{"id":"C1","reviewer":"audit-b","verdict":"supported","basis":"Table 2, rows A and B, training count column reads 100 for each."}]
JSON
python3 "$notes" -C "$project" check demo C1
```

Before delivery, pass every retained claim ID to `check`. Code 0 means all listed records have a supported verdict. Code 3 means at least one is pending, unavailable, partial, contradicted, superseded or absent. Resolve or omit it. If all candidates fail, report the evidence gap. Keep author and reviewer labels accurate. The helper checks labels and status, while the root checks independence, relevance, freshness and actual citation coverage. Never create an invented verifier to pass this check.

## Local evidence

For local empirical claims attach an optional `artifacts` list when recording a round. Use a stable project root across temporary worktrees. Paths must be unique regular files beneath that root, project-relative with no symlinks. Provide paths, never precomputed hashes. Prefer compact frozen protocol, raw evaluation records, comparison input/output and the precise manuscript excerpt or table under review. A manifest alone protects only its bytes. Independently verify referenced remote content.

```json
{"question":"Was the planned comparison valid?","finding":"Both seeds were evaluated.","next":null,"claims":[{"id":"R1","claim":"Both planned seeds have paired results.","source":"eval/pairs.json","locator":"rows grouped by arm and seed","by":"analyst","artifacts":["eval/protocol.json","eval/pairs.json","eval/comparison.json"]}]}
```

Use the normal round and audit commands. Then run `python3 "$notes" -C "$project" check --strict demo R1` for the retained empirical IDs. The helper computes SHA-256 at registration and rechecks current files at audit/check. A missing or changed artifact yields stale, an otherwise supported legacy claim without bindings yields unbound in strict mode. Check exits 3 unless all named IDs are supported. For changed evidence preserve the old record and submit a new claim with replaces and fresh review. A matching hash only confirms unchanged bytes. A reviewer must still judge what they support.
