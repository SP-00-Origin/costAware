# Phase 9 local Qwen collection

Run f92def94541a4542b08e8b521a33517b. Fault rate 0.25.
Twenty synthetic procurement tasks, policies A–D, fault seeds 7, 12 and 23. Each policy ran 60 episodes.

| Policy | Pass / 60 | Success (95% task-cluster interval) | Selected actions | Verifier calls | Tokens | Mean wall seconds |
|---|---:|---|---:|---:|---:|---:|
| A | 0/60 | 0.0% (0.0% to 0.0%) | 0 | 0 | 3,570,519 | 13.9 |
| B | 0/60 | 0.0% (0.0% to 0.0%) | 432 | 588 | 3,375,145 | 20.2 |
| C | 0/60 | 0.0% (0.0% to 0.0%) | 197 | 251 | 3,014,852 | 14.3 |
| D | 0/60 | 0.0% (0.0% to 0.0%) | 387 | 458 | 3,422,414 | 17.9 |

## Paired differences from B

Each difference uses the same task and fault seed. Intervals resample 20 whole tasks with replacement 2,000 times.

- A minus B was +0.0 percentage points (95% interval 0.0 to 0.0).
- C minus B was +0.0 percentage points (95% interval 0.0 to 0.0).
- D minus B was +0.0 percentage points (95% interval 0.0 to 0.0).

## Observed frontiers

Efficient policies maximize success at a given mean per-episode cost. A cheaper or equally costly policy with at least as much success dominates when one inequality is strict.

- calls: A on the frontier.
- tokens: C on the frontier.
- seconds: A on the frontier.

API charges were zero for these local calls. Electricity and ownership cost were unmeasured. The mean-budget envelope in audit.json is descriptive. It does not simulate imposing a hard limit during an episode.

## Audit and artifacts

Replayed 2,478 tool events. Checked all 240 planned task–seed–policy combinations, 20 reference solutions, 20 empty controls and 20 negative controls. Verified the final-state oracle, policy routing and workload counters against the log.

The dashboard plots success against verifier calls per action. The episode index records every terminal outcome. The chronological review lists every fault, selection, verdict, subsequent action and failed oracle requirement. Faults followed by failures are associations. An agent can miss a requirement despite an accurate reread or finish correctly after a corrupted receipt.

With the frozen generation sources, rebuild the audit from the repository root.

```powershell
python experiments/audit_phase8.py output/experiments/f92def94541a4542b08e8b521a33517b/events.jsonl --config output/experiments/f92def94541a4542b08e8b521a33517b/config.json
```
