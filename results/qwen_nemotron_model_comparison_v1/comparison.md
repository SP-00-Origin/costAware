# Frozen checkpoint comparison

| Mode | Checkpoint | Policy | Pass /60 | Verifier tokens | Total tokens | Mean seconds |
| --- | --- | --- | ---: | ---: | ---: | ---: |
| nonthinking | qwen3:8b | A | 33/60 | 0 | 1,787,501 | 10.9 |
| nonthinking | nemotron-3-nano:4b | A | 0/60 | 0 | 3,570,519 | 13.9 |
| nonthinking | qwen3:8b | B | 37/60 | 902,223 | 2,911,617 | 27.6 |
| nonthinking | nemotron-3-nano:4b | B | 0/60 | 878,324 | 3,375,145 | 20.2 |
| nonthinking | qwen3:8b | C | 36/60 | 317,272 | 2,286,160 | 17.3 |
| nonthinking | nemotron-3-nano:4b | C | 0/60 | 320,565 | 3,014,852 | 14.3 |
| nonthinking | qwen3:8b | D | 38/60 | 488,715 | 2,474,499 | 19.3 |
| nonthinking | nemotron-3-nano:4b | D | 0/60 | 610,406 | 3,422,414 | 17.9 |
| thinking | qwen3:8b | A | 43/60 | 0 | 2,002,743 | 179.2 |
| thinking | nemotron-3-nano:4b | A | 9/60 | 0 | 2,020,488 | 45.6 |
| thinking | qwen3:8b | B | 53/60 | 1,433,175 | 3,716,925 | 369.0 |
| thinking | nemotron-3-nano:4b | B | 14/60 | 737,273 | 2,658,012 | 80.2 |
| thinking | qwen3:8b | C | 42/60 | 471,706 | 2,562,602 | 237.7 |
| thinking | nemotron-3-nano:4b | C | 10/60 | 328,632 | 2,464,926 | 70.6 |
| thinking | qwen3:8b | D | 51/60 | 582,857 | 2,575,039 | 225.4 |
| thinking | nemotron-3-nano:4b | D | 12/60 | 361,970 | 2,267,889 | 60.1 |

Paired changes below are nemotron-3-nano:4b minus qwen3:8b.

| Mode | Policy | Success change pp | Task-cluster95% interval pp | Verifier tokens per episode change |
| --- | --- | ---: | --- | ---: |
| nonthinking | A | -55.0 | [-75.0,-35.0] | +0.0 |
| nonthinking | B | -61.7 | [-80.0,-41.7] | -398.3 |
| nonthinking | C | -60.0 | [-78.4,-40.0] | +54.9 |
| nonthinking | D | -63.3 | [-81.7,-43.3] | +2028.2 |
| thinking | A | -56.7 | [-71.7,-41.7] | +0.0 |
| thinking | B | -65.0 | [-78.3,-51.7] | -11598.4 |
| thinking | C | -53.3 | [-71.7,-35.0] | -2384.6 |
| thinking | D | -65.0 | [-78.3,-51.7] | -3681.4 |

The resource settings,task snapshots,source hashes and backend version match. All60 planned cases per policy/mode remain in each denominator,including runtime errors. Intervals resample whole tasks2000 times at seed0,retaining all three fault seeds and pairing checkpoints. No noninferiority margin was declared;an interval spanning zero does not establish equivalence.

These are comparisons of deployments,not isolated effects of model family or parameter count. The checkpoints differ in size,architecture,native templates/defaults and tokenization. Token counts are resource proxies,not measured energy,FLOPs or monetary cost. Inference timing is sequential and affected by caching,hardware activity and thermal conditions. Qwen had recorded administrative cooling pauses and a concurrent model download;partial attempts remain in its raw telemetry. Review the separate per-mode reports for error/cap/context counts. The20 benchmark tasks were already examined during development;they are not held out.

Granite readiness failed and is reported separately in results/granite_compatibility. Its four readiness failures are not pooled into this baseline comparison.
