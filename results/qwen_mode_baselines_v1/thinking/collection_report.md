# Phase 9 local Qwen collection

Run bdf7b8cb0d0f4f8e893f6b2285a4f9e9. Fault rate 0.25.
Twenty synthetic procurement tasks, policies A–D, fault seeds 7, 12 and 23. Each policy ran 60 episodes.

| Policy | Pass / 60 | Success (95% task-cluster interval) | Selected actions | Verifier calls | Tokens | Mean wall seconds |
|---|---:|---|---:|---:|---:|---:|
| A | 43/60 | 71.7% (56.7% to 85.0%) | 0 | 0 | 2,002,743 | 179.2 |
| B | 53/60 | 88.3% (78.3% to 96.7%) | 511 | 661 | 3,716,925 | 369.0 |
| C | 42/60 | 70.0% (51.7% to 86.7%) | 187 | 243 | 2,562,602 | 237.7 |
| D | 51/60 | 85.0% (75.0% to 93.3%) | 229 | 282 | 2,575,039 | 225.4 |

## Paired differences from B

Each difference uses the same task and fault seed. Intervals resample 20 whole tasks with replacement 2,000 times.

- A minus B was -16.7 percentage points (95% interval -26.7 to -8.3).
- C minus B was -18.3 percentage points (95% interval -33.3 to -3.3).
- D minus B was -3.3 percentage points (95% interval -11.7 to 6.7).

## Observed frontiers

Efficient policies maximize success at a given mean per-episode cost. A cheaper or equally costly policy with at least as much success dominates when one inequality is strict.

- calls: A, D, B on the frontier.
- tokens: A, D, B on the frontier.
- seconds: A, D, B on the frontier.

API charges were zero for these local calls. Electricity and ownership cost were unmeasured. The mean-budget envelope in audit.json is descriptive. It does not simulate imposing a hard limit during an episode.

## Audit and artifacts

Replayed 2,266 tool events. Checked all 240 planned task–seed–policy combinations, 20 reference solutions, 20 empty controls and 20 negative controls. Verified the final-state oracle, policy routing and workload counters against the log.

The dashboard plots success against verifier calls per action. The episode index records every terminal outcome. The chronological review lists every fault, selection, verdict, subsequent action and failed oracle requirement. Faults followed by failures are associations. An agent can miss a requirement despite an accurate reread or finish correctly after a corrupted receipt.

With the frozen generation sources, rebuild the audit from the repository root.

```powershell
python experiments/audit_phase8.py output/experiments/bdf7b8cb0d0f4f8e893f6b2285a4f9e9/events.jsonl --config output/experiments/bdf7b8cb0d0f4f8e893f6b2285a4f9e9/config.json
```
