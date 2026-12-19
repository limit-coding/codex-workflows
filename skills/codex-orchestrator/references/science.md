# Research scenarios

Apply the relevant section to the requested work. Reuse the project's authoritative tracker, runner, evaluation code and artifact store when they already enforce the same properties. Keep a single source of truth. The helpers below fill missing checks. No helper grants permission, submits jobs or calls a model.

## Design

State the research question, strongest competing explanation and an observation that separates them. Pick a faithful baseline and the least costly test that could change the decision. For a reproduction identify original settings, unavailable inputs, substitutions and what would count as a match. For a plan, stop at design.

Before comparison preserve a small protocol manifest with data revision, split and leakage unit, evaluation code and environment, observation and action budgets, seeds, repetitions, aggregation, metric direction, protected groups, thresholds and stopping criteria. Separate shared conditions from the intentional treatment. Hash the actual frozen manifest. Hash each variant's code, config and overlays separately, including relevant uncommitted changes. Record the parent and what changed. Changed evaluation conditions define a new comparison. Reusing old measurements requires a compatible protocol.

## Execution

Use only the requested scope and existing authorization. For a bounded single run, reuse its project manifest and runtime limits. For long, concurrent or resumable work, establish a durable job identity and reserve the upper cost of training AND required checks before dispatch. Use the [reservation commands](runs.md) where the project lacks equivalent coordination. Keep task reservations in dispatch.py separate from remote attempts. A root can track more queued runs than active coding agents within the authorized limits.

- Apply AGENTS.md storage, scheduler and device policy. For cluster runs use hpc-orchestration. Check live capacity, assigned slots, disk, cache roots and environment compatibility. Preserve explicit user limits on time, device, spend and task count. If execution cannot be bounded, pursue the authorized smaller checks and report what prevents the rest.
- Give each variant its own writable output directory and isolated code copy. Preserve source inputs and old attempts. Give candidate writers development feedback only. Protect immutable inputs, private evaluation data, evaluator and final results with actual backend permissions where available. Use a separate evaluator identity for untrusted candidates. Worktrees, prompts and hashes alone provide no access isolation. State the actual trust boundary.
- Start with a cheap correctness check when informative. Continue through the authorized scope. Keep enough budget for independent evaluation. Use scheduler or runner timeouts and resource caps for enforcement. Never treat an estimate, local ledger or a free GPU as authorization.

## Recovery

On resume, status or a lost response, query the original backend before taking further action. Match a unique attempt tag plus job ID, workspace and artifact lineage. On bare metal also check process start identity, log progress and exit markers. For Slurm check the live queue and historical accounting. If state is uncertain, retain the reservation and work on an independent question. Do not infer termination from silence or free VRAM. Retry only after reconciliation, within existing authorization and bounds, preserving the old run and using a new attempt. Monitoring alone never triggers a retry.

Separate infrastructure failure, budget exhaustion and invalid evaluation from scientific outcomes. Diagnose the first broken invariant. A changed scientific treatment is a new trial. For a valid negative result record the excluded effect, conditions and counterexample. For inconclusive evidence report uncertainty and the cheapest useful next observation. Neither outcome requires a winner.

## Cycles

For optimization or autonomous research the root decides whether to investigate, replicate, branch, simplify, pivot or stop. Begin from the last verified baseline and unresolved question. Use the existing [research record](notebook.md) for significant cycles. One cycle can answer several related questions.

- Compare competing predictions before paying for new code. Use independent workers only for separable approaches. Let them reason independently before sharing short result summaries, failures and references to immutable artifacts. Share earlier when safety or wasted compute is at stake. The root owns shared changes.
- Keep parent, intervention, prediction, result, cost and next question. Separate completing the test from advancing the candidate. Control a suspected mechanism with the smallest useful ablation derived from the actual diff. If several factors changed, limit the claim to the bundle.
- Promote by a reference to a verified artifact. Retain failed variants. Never reset a shared worktree. Stop a branch on repeated failure without new evidence, insufficient remaining verification budget or the agreed stop condition. Search a different explanation if justified. Respect task, budget and time boundaries even when the user asks for continuous work.
- Preserve lessons with scope, exceptions and what would overturn them. Retrieve counterexamples alongside successes. Do not silently change global rules, models or future budgets. Write the next unresolved question so a fresh root can resume after reconciliation.

## Comparison

Reconstruct metrics from independent evaluator outputs. Check the actual model loaded, per-example coverage, initial states, pairing, data overlap and aggregation. Preserve candidate, selected and evaluated IDs separately. A gate can select the starting model. Never attribute its later score to a rejected candidate. Repeated rollouts do not create independent training seeds.

For paired scalar measurements use `python3 scripts/compare.py --example` for the versioned input and `python3 scripts/compare.py < pairs.json` for validation. Use measured values and real hashes from the evaluation path. The intended hash belongs to the model the claim concerns. Run IDs identify distinct evaluations, expected seeds come from the frozen plan. The protocol digest covers all shared conditions. Enter invalid or missing measurements honestly. Preserve raw evidence alongside the input and output.

- Exit 0 means comparable inputs. Delta always means candidate minus baseline. Respect metric direction. Exit 3 means incomplete coverage, exit 1 invalid data. Neither allows promotion using the successful subset.
- The helper validates supplied metadata. It cannot authenticate an evaluator, detect hidden confounds or test significance. Check the diff behind an ablation label. For unpaired studies, single-baseline reproductions, grouped measures or censored runs use the appropriate project analysis instead of fabricating pairs.
- Assess protected groups, uncertainty and decision thresholds. Freeze the selected configuration before independent confirmation. Once a test set informed selection, treat it as development evidence. If no independent set exists, narrow the claim.

## Claims

For a consequential research conclusion, result table or manuscript, use the existing [notebook](notebook.md#local-evidence). Bind compact immutable local evidence to each empirical claim. Record the exact metric field, group, scope and limitations. For a draft distinguish unsupported suggestions from established findings. Never start a new run to fill a gap without authorization.

Give a fresh reviewer raw results, methods, locators and exact proposed statements. Ask for the strongest alternative explanation, recomputation and a check of split, units, baseline, seeds, omissions and manuscript wording. Keep original conclusions out of the review prompt. Different authorized models can be useful for disputed judgments. A fresh context is the default, and the root retains responsibility. Do not claim cross-model review when the same model was used.

Recheck the retained claims against the final text. If an artifact, table or relevant text changed, invalidate the affected approval and re-audit. Keep source-only citations on the ordinary notebook path. An unverified result may be discussed with its limits, never presented as independently established.

## Origins

[Environment and resource design](https://github.com/THU-Team-Eureka/EurekAgent/tree/fb96df897dfb99797a77623aa0dd9ee178fe89d2), [parallel investigation and evidence checks](https://github.com/SakanaAI/AI-Scientist-v3/tree/b6a5bb2f4128e011c8b87faf2f4fc7520139a66f) and [result-to-claim review](https://github.com/wanshuiyin/Auto-claude-code-research-in-sleep/tree/cc50a8d9471dc39dbda1c6487ffcb65deeda3e96) inspired these procedures. The helpers run locally without installing those systems.
