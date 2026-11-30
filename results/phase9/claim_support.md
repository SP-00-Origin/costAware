# Support and limits of the Phase9 claims

These comparisons retain all models,modes and baselines. D-versus-B and D-versus-C were specified in model_comparison_v1. D-versus-A is included as a secondary comparison. Intervals resample20 whole tasks2000 times at seed0,keeping all three paired fault seeds. They are nominal95% intervals,not multiplicity-adjusted tests.

| Model | Mode | Pair | D / reference passes | Verifier token saving | Total token saving | Success difference pp [95% interval] |
| --- | --- | --- | --- | ---: | ---: | --- |
| qwen3:8b | nonthinking | D vs A | 38/33 | not applicable | -38.4% | +8.3 [-8.3,26.7] |
| qwen3:8b | nonthinking | D vs B | 38/37 | 45.8% | 15.0% | +1.7 [0.0,5.0] |
| qwen3:8b | nonthinking | D vs C | 38/36 | -54.0% | -8.2% | +3.3 [-11.7,16.7] |
| qwen3:8b | thinking | D vs A | 51/43 | not applicable | -28.6% | +13.3 [1.7,25.0] |
| qwen3:8b | thinking | D vs B | 51/53 | 59.3% | 30.7% | -3.3 [-11.7,6.7] |
| qwen3:8b | thinking | D vs C | 51/42 | -23.6% | -0.5% | +15.0 [3.3,26.7] |
| nemotron-3-nano:4b | nonthinking | D vs A | 0/0 | not applicable | 4.1% | +0.0 [0.0,0.0] |
| nemotron-3-nano:4b | nonthinking | D vs B | 0/0 | 30.5% | -1.4% | +0.0 [0.0,0.0] |
| nemotron-3-nano:4b | nonthinking | D vs C | 0/0 | -90.4% | -13.5% | +0.0 [0.0,0.0] |
| nemotron-3-nano:4b | thinking | D vs A | 12/9 | not applicable | -12.2% | +5.0 [-6.7,16.7] |
| nemotron-3-nano:4b | thinking | D vs B | 12/14 | 50.9% | 14.7% | -3.3 [-15.0,8.3] |
| nemotron-3-nano:4b | thinking | D vs C | 12/10 | -10.1% | 8.0% | +3.3 [-5.0,13.3] |

## What is supported

For Qwen thinking,D reduced verifier tokens59.3% and total LLM tokens30.7%,with51/60 observed passes against B53/60. The paired success difference is-3.3pp with an interval from-11.7 to+6.7pp. This supports a workload-saving tradeoff;it does not establish equivalent or noninferior reliability. The interval still permits a meaningful loss.

The paired verifier-token difference is-14,172.0 per planned episode with95% interval[-18,287.2,-10,496.7]. Token savings should be distinguished from unmeasured electricity or monetary costs.

Against periodic C in Qwen thinking,D passed51/60 versus42/60. The paired success difference is15.0pp with95% interval [3.3,26.7]pp. D used more verifier tokens but only0.5% more observed total LLM tokens. This is supporting evidence for the adaptive approach in this benchmark,not proof of equal cost or general superiority. Phase10 isolates the trigger contributions.

Nemotron non-thinking failed under every policy,and thinking success remained low. Those results limit any universal reliability claim. Neither known development tasks nor one collection per deployment establishes held-out generalization. No noninferiority margin was declared,and a confidence interval containing zero does not prove equality.
