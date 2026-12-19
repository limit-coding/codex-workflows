# Local experiment reservations

Use one trusted management computer and the same CODEX_HOME. A campaign is a stable authorized budget within a project. Resume its original name and project root. Do not create another campaign to evade a limit. One shared SQLite file under CODEX_HOME/research coordinates participating roots. It does not exclude other users, enforce a backend limit, keep a Mac awake or launch any jobs. For existing jobs outside the ledger use their real tracker and status, never resubmit to register them.

Use the root only. The following is an illustrative CLI contract, not permission to run. Replace the project, campaign, costs, digests and backend with actual values. Choose additive integer units such as GPU-seconds, transitions or cents. Independently enforce wall deadlines, disk capacity and device policies. Reserve the full bounded cost including evaluation, or reserve distinct evaluation work up front. Reconcile every attempt before allocating new work.

```sh
runs="$HOME/.codex/skills/codex-orchestrator/scripts/experiments.py"
project="$PWD"
python3 "$runs" -C "$project" status study
# Only on the first authorized use, with a real total cap
echo '{"gpu_seconds":7200,"transitions":1000000}' | python3 "$runs" -C "$project" init study
python3 "$runs" -C "$project" reserve study < request.json
```

The request contains the digest of the actual common protocol and the variant's frozen input manifest. The latter includes code, config and intended intervention. Seed and replicate together identify the planned repetition. These four fields determine logical identity. Keep them stable across retries. Use backend slurm and an empty gpus list for scheduled jobs. For gpufleet or bare use all selected full physical GPU UUIDs from live inventory. Reserve only after validating authorization and current capacity.

```json
{"protocol_sha256":"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa","variant_sha256":"bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb","seed":1,"replicate":0,"backend":"slurm","host":"example-cluster","gpus":[],"reserve":{"gpu_seconds":3600,"transitions":500000}}
```

A successful reserve returns a unique tag. Recheck physical devices before launch. Use that tag as the Slurm job name, GPU Fleet experiment name or bare process marker, and in a fresh artifact directory. Use stable canonical host names. Immediately bind the Fleet ID, or a unique backend identity including the cluster, job/array index and submission timestamp for Slurm or PID plus process start time for bare metal. Use letters, digits, dots, dashes and underscores. A receipt stays bound even after closing. Only a verified zero-cost prelaunch failure or cancellation can close without a backend ID. Set tag below to the returned value. Use independent live evidence in place of example text.

```sh
echo '{"state":"queued","backend_id":"gpu.12345.20261219T033000","evidence":"scheduler receipt with matching tag"}' | python3 "$runs" -C "$project" observe study "$tag"
python3 "$runs" -C "$project" history study "$tag"
# Only for an attempt originally started through GPU Fleet
gpufleet exp list --json | python3 "$runs" -C "$project" fleet study "$tag"
```

Fleet matches host, tag and GPU UUIDs. Missing, ambiguous, starting or terminal snapshots retain the reservation as unknown until reconciled. An ID or GPU mismatch is an error. On Slurm use squeue and sacct including the correct cluster and job step. On bare hosts check start time, remote marker, exit status and artifacts. Record queued, running or unknown with evidence. Unknown blocks equivalent work and keeps all charges. If a reservation never launched, confirm that independently before recording cancelled and zero actual usage.

Only close a reconciled attempt with succeeded, failed or cancelled and measured actual usage in all configured dimensions. Account for overruns even when they exceed the cap. Success means process completion. Evaluate separately. Never release a still-active job or omit outstanding verification costs. When final spend is uncertain keep unknown and reconcile. A retry needs the immediately preceding failed or cancelled tag as an extra retry_of field and a new output directory. A new scientific change uses a new variant digest. No command automatically retries.

```sh
echo '{"state":"succeeded","backend_id":"gpu.12345.20261219T033000","actual":{"gpu_seconds":3200,"transitions":480000},"evidence":"matched accounting and output manifest"}' | python3 "$runs" -C "$project" observe study "$tag"
python3 "$runs" -C "$project" status study
```
