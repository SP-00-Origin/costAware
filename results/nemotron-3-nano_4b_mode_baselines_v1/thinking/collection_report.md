# Phase 9 local Qwen collection

Run b0426acbc8494502a4c35c99eb7642bb. Fault rate 0.25.
Twenty synthetic procurement tasks, policies A–D, fault seeds 7, 12 and 23. Each policy ran 60 episodes.

| Policy | Pass / 60 | Success (95% task-cluster interval) | Selected actions | Verifier calls | Tokens | Mean wall seconds |
|---|---:|---|---:|---:|---:|---:|
| A | 9/60 | 15.0% (3.3% to 28.3%) | 0 | 0 | 2,020,488 | 45.6 |
| B | 14/60 | 23.3% (10.0% to 38.3%) | 300 | 406 | 2,658,012 | 80.2 |
| C | 10/60 | 16.7% (5.0% to 31.7%) | 130 | 191 | 2,464,926 | 70.6 |
| D | 12/60 | 20.0% (6.7% to 35.0%) | 155 | 206 | 2,267,889 | 60.1 |

## Paired differences from B

Each difference uses the same task and fault seed. Intervals resample 20 whole tasks with replacement 2,000 times.

- A minus B was -8.3 percentage points (95% interval -18.3 to 0.0).
- C minus B was -6.7 percentage points (95% interval -15.0 to 1.7).
- D minus B was -3.3 percentage points (95% interval -16.7 to 8.3).

## Observed frontiers

Efficient policies maximize success at a given mean per-episode cost. A cheaper or equally costly policy with at least as much success dominates when one inequality is strict.

- calls: A, C, D, B on the frontier.
- tokens: A, D, B on the frontier.
- seconds: A, D, B on the frontier.

API charges were zero for these local calls. Electricity and ownership cost were unmeasured. The mean-budget envelope in audit.json is descriptive. It does not simulate imposing a hard limit during an episode.

## Audit and artifacts

Replayed 1,522 tool events. Checked all 240 planned task–seed–policy combinations, 20 reference solutions, 20 empty controls and 20 negative controls. Verified the final-state oracle, policy routing and workload counters against the log.

The dashboard plots success against verifier calls per action. The episode index records every terminal outcome. The chronological review lists every fault, selection, verdict, subsequent action and failed oracle requirement. Faults followed by failures are associations. An agent can miss a requirement despite an accurate reread or finish correctly after a corrupted receipt.

With the frozen generation sources, rebuild the audit from the repository root.

```powershell
python experiments/audit_phase8.py output/experiments/b0426acbc8494502a4c35c99eb7642bb/events.jsonl --config output/experiments/b0426acbc8494502a4c35c99eb7642bb/config.json
```
