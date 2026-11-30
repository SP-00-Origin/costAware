# nemotron-3-nano:4b matched thinking and nonthinking baselines

Protocol model_comparison_v1 was frozen before collection. Both modes use8192 context,4096 generated tokens per request for each role,30 original actions and600-second request timeouts. Each mode contains20 tasks, policiesA-D and fault seeds7/12/23 at probability0.25:240 planned episodes. The same nemotron-3-nano:4b checkpoint serves both roles. These known development benchmark tasks are not held out.

| Mode | Policy | Pass /60 | Verifier tokens | Total tokens | Verifier calls | Runtime errors | Verifier errors |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| nonthinking | A | 0/60 | 0 | 3,570,519 | 0 | 3 | 0 |
| nonthinking | B | 0/60 | 878,324 | 3,375,145 | 588 | 0 | 0 |
| nonthinking | C | 0/60 | 320,565 | 3,014,852 | 251 | 0 | 0 |
| nonthinking | D | 0/60 | 610,406 | 3,422,414 | 458 | 0 | 0 |
| thinking | A | 9/60 | 0 | 2,020,488 | 0 | 5 | 0 |
| thinking | B | 14/60 | 737,273 | 2,658,012 | 406 | 4 | 2 |
| thinking | C | 10/60 | 328,632 | 2,464,926 | 191 | 10 | 2 |
| thinking | D | 12/60 | 361,970 | 2,267,889 | 206 | 5 | 3 |

## Adaptive cost and reliability

nonthinking: D used610,406 verifier tokens versus B878,324, a30.5% reduction. Passes were D0/60 and B0/60. The per-mode audit supplies task-cluster uncertainty and comparisons with periodic C. A cost reduction is not evidence of equivalent reliability.

thinking: D used361,970 verifier tokens versus B737,273, a50.9% reduction. Passes were D12/60 and B14/60. The per-mode audit supplies task-cluster uncertainty and comparisons with periodic C. A cost reduction is not evidence of equivalent reliability.

## Paired thinking minus nonthinking differences

| Policy | Success difference pp and95% interval | Verifier tokens per episode difference | Total tokens per episode difference |
| --- | --- | ---: | ---: |
| A | 15.0 [3.3,28.3] | 0.0 | -25833.8 |
| B | 23.3 [10.0,38.3] | -2350.8 | -11952.2 |
| C | 16.7 [5.0,31.7] | 134.4 | -9165.4 |
| D | 20.0 [8.3,35.0] | -4140.6 | -19242.1 |

All intervals resample whole tasks2000 times, retaining all seeds and paired conditions, with resampling seed0. No noninferiority margin was declared; an interval containing zero does not establish equivalence. The original Phase8 baseline used smaller output caps and remains a separate historical collection.

## Execution and limits

{
  "nonthinking": {
    "finished_requests": 3725,
    "request_errors": 3,
    "length_stops": 0,
    "near_context_requests": 97,
    "repeated_administrative_attempts": []
  },
  "thinking": {
    "finished_requests": 2405,
    "request_errors": 0,
    "length_stops": 89,
    "near_context_requests": 105,
    "repeated_administrative_attempts": []
  }
}

Preserve all ordinary failures, runtime errors, verifier errors and generation-limit outcomes. The oracle judges true final state; a verifier warning or finish claim is not proof of success. Reported tokens include repeated input histories and generated reasoning. Failed requests can have unknown usage. Any administrative partial attempts are retained in raw_episodes and request telemetry and must be disclosed separately from primary completed outcomes. Local energy and monetary costs were not measured. Fixed execution order, inference repeat variability and this single task domain limit claims.