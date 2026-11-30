# qwen3:8b matched thinking and nonthinking baselines

Protocol model_comparison_v1 was frozen before collection. Both modes use8192 context,4096 generated tokens per request for each role,30 original actions and600-second request timeouts. Each mode contains20 tasks, policiesA-D and fault seeds7/12/23 at probability0.25:240 planned episodes. The same qwen3:8b checkpoint serves both roles. These known development benchmark tasks are not held out.

| Mode | Policy | Pass /60 | Verifier tokens | Total tokens | Verifier calls | Runtime errors | Verifier errors |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| nonthinking | A | 33/60 | 0 | 1,787,501 | 0 | 0 | 0 |
| nonthinking | B | 37/60 | 902,223 | 2,911,617 | 643 | 0 | 0 |
| nonthinking | C | 36/60 | 317,272 | 2,286,160 | 245 | 0 | 0 |
| nonthinking | D | 38/60 | 488,715 | 2,474,499 | 323 | 0 | 0 |
| thinking | A | 43/60 | 0 | 2,002,743 | 0 | 0 | 0 |
| thinking | B | 53/60 | 1,433,175 | 3,716,925 | 661 | 0 | 5 |
| thinking | C | 42/60 | 471,706 | 2,562,602 | 243 | 0 | 1 |
| thinking | D | 51/60 | 582,857 | 2,575,039 | 282 | 0 | 0 |

## Adaptive cost and reliability

nonthinking: D used488,715 verifier tokens versus B902,223, a45.8% reduction. Passes were D38/60 and B37/60. The per-mode audit supplies task-cluster uncertainty and comparisons with periodic C. A cost reduction is not evidence of equivalent reliability.

thinking: D used582,857 verifier tokens versus B1,433,175, a59.3% reduction. Passes were D51/60 and B53/60. The per-mode audit supplies task-cluster uncertainty and comparisons with periodic C. A cost reduction is not evidence of equivalent reliability.

## Paired thinking minus nonthinking differences

| Policy | Success difference pp and95% interval | Verifier tokens per episode difference | Total tokens per episode difference |
| --- | --- | ---: | ---: |
| A | 16.7 [3.3,30.0] | 0.0 | 3587.4 |
| B | 26.7 [11.7,43.3] | 8849.2 | 13421.8 |
| C | 10.0 [-1.7,23.3] | 2573.9 | 4607.4 |
| D | 21.7 [8.3,38.3] | 1569.0 | 1675.7 |

All intervals resample whole tasks2000 times, retaining all seeds and paired conditions, with resampling seed0. No noninferiority margin was declared; an interval containing zero does not establish equivalence. The original Phase8 baseline used smaller output caps and remains a separate historical collection.

## Execution and limits

{
  "nonthinking": {
    "finished_requests": 3767,
    "request_errors": 0,
    "length_stops": 0,
    "near_context_requests": 0,
    "repeated_administrative_attempts": []
  },
  "thinking": {
    "finished_requests": 3478,
    "request_errors": 0,
    "length_stops": 19,
    "near_context_requests": 9,
    "repeated_administrative_attempts": [
      "episode-0071",
      "episode-0135",
      "episode-0198"
    ]
  }
}

Preserve all ordinary failures, runtime errors, verifier errors and generation-limit outcomes. The oracle judges true final state; a verifier warning or finish claim is not proof of success. Reported tokens include repeated input histories and generated reasoning. Failed requests can have unknown usage. Any administrative partial attempts are retained in raw_episodes and request telemetry and must be disclosed separately from primary completed outcomes. Local energy and monetary costs were not measured. Fixed execution order, inference repeat variability and this single task domain limit claims.