# Phase10 selection-trigger ablations

Fresh Qwen3:8b nonthinking D control and four selector variants;all other settings remain fixed. Balanced development pilot:two easy and two hard tasks,one fault seed,five variants. Same tasks in both modes. Not the full300-case ablation or a held-out validation.

| Variant | Pass / planned | Verifier tokens | Selected / original actions | Checks | Terminal errors | Verifier errors |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| D | 2/4 | 26,458 | 14/32 | 17 | 0 | 0 |
| no_risk | 2/4 | 10,072 | 5/34 | 8 | 0 | 0 |
| no_schema | 3/4 | 27,380 | 14/39 | 14 | 0 | 0 |
| no_confidence | 2/4 | 26,463 | 14/32 | 17 | 0 | 0 |
| random_rate_matched | 2/4 | 21,376 | 13/33 | 15 | 0 | 0 |

| Variant minus fresh D | Success difference pp and95% interval | Verifier tokens per episode difference and95% interval |
| --- | --- | --- |
| D | +0.0 [0.0,0.0] | +0.0 [0.0,0.0] |
| no_risk | +0.0 [0.0,0.0] | -4096.5 [-7845.5,-347.5] |
| no_schema | +25.0 [0.0,75.0] | +230.5 [-2692.5,4101.0] |
| no_confidence | +0.0 [0.0,0.0] | +1.2 [-0.5,3.0] |
| random_rate_matched | +0.0 [0.0,0.0] | -1270.5 [-3910.2,653.5] |

Random probability is264/573=0.460733,calibrated before this collection from frozen D. This matches an expected selection rate,not exact realized selections,calls or tokens. The fixed-trace diagnostic separately uses exactly K selection slots on identical frozen B trajectories;it measures corruption coverage only,not interactive success or equal token cost.

Intervals resample whole tasks2000 times at seed0,retaining all seeds and paired variants. Every planned episode,including errors,remains in the denominator. No noninferiority margin or equivalence claim is declared. Removing a trigger does not remove overlapping triggers or the verifier diagnostics. Fault exposure may diverge with actions even under aligned seeds. These are known development tasks;no held-out claim is made.

{
  "episodes": 20,
  "replayed_tool_events": 181,
  "reference_and_negative_controls": 4,
  "runtime_errors": 0,
  "length_stops": 0,
  "context_warnings": 0,
  "provider_request_errors": 0,
  "D_signal_overlaps": {
    "risk": 9,
    "schema": 4,
    "none": 18,
    "risk+schema": 1
  },
  "frozen_hashes_verified": true
}

On fixed B traces,D covers106 injected observations;uniform exactly-K selection expects61.47,using267 slots in either selector. Uncorrupted actions may still require verification for workflow safety.

Fresh D passes2/4 versus historical D2/4 on matched cases;4 outcomes agree.Historical cases remain separate repeat-variability evidence.
