# Phase10 selection-trigger ablations

Fresh Qwen3:8b thinking D control and four selector variants;all other settings remain fixed. Balanced development pilot:two easy and two hard tasks,one fault seed,five variants. Same tasks in both modes. Not the full300-case ablation or a held-out validation.

| Variant | Pass / planned | Verifier tokens | Selected / original actions | Checks | Terminal errors | Verifier errors |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| D | 3/4 | 47,008 | 18/35 | 21 | 0 | 0 |
| no_risk | 3/4 | 24,885 | 10/38 | 14 | 0 | 0 |
| no_schema | 4/4 | 28,092 | 11/34 | 11 | 0 | 0 |
| no_confidence | 3/4 | 46,082 | 18/34 | 22 | 0 | 0 |
| random_rate_matched | 3/4 | 50,129 | 18/40 | 22 | 0 | 0 |

| Variant minus fresh D | Success difference pp and95% interval | Verifier tokens per episode difference and95% interval |
| --- | --- | --- |
| D | +0.0 [0.0,0.0] | +0.0 [0.0,0.0] |
| no_risk | +0.0 [0.0,0.0] | -5530.8 [-13983.5,571.5] |
| no_schema | +25.0 [0.0,75.0] | -4729.0 [-8622.5,-1237.5] |
| no_confidence | +0.0 [0.0,0.0] | -231.5 [-1944.0,1478.0] |
| random_rate_matched | +0.0 [0.0,0.0] | +780.2 [-6770.0,7665.2] |

Random probability is229/490=0.467347,calibrated before this collection from frozen D. This matches an expected selection rate,not exact realized selections,calls or tokens. The fixed-trace diagnostic separately uses exactly K selection slots on identical frozen B trajectories;it measures corruption coverage only,not interactive success or equal token cost.

Intervals resample whole tasks2000 times at seed0,retaining all seeds and paired variants. Every planned episode,including errors,remains in the denominator. No noninferiority margin or equivalence claim is declared. Removing a trigger does not remove overlapping triggers or the verifier diagnostics. Fault exposure may diverge with actions even under aligned seeds. These are known development tasks;no held-out claim is made.

{
  "episodes": 20,
  "replayed_tool_events": 196,
  "reference_and_negative_controls": 4,
  "runtime_errors": 0,
  "length_stops": 4,
  "context_warnings": 1,
  "provider_request_errors": 0,
  "D_signal_overlaps": {
    "risk": 12,
    "none": 17,
    "schema": 5,
    "risk+schema": 1
  },
  "frozen_hashes_verified": true
}

On fixed B traces,D covers102 injected observations;uniform exactly-K selection expects58.18,using238 slots in either selector. Uncorrupted actions may still require verification for workflow safety.

Fresh D passes3/4 versus historical D3/4 on matched cases;4 outcomes agree.Historical cases remain separate repeat-variability evidence.
