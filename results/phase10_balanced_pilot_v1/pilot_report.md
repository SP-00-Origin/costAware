# Balanced Phase10 pilot

The same two easy and two difficult development tasks were run in both modes. Each variant/mode has four episodes and one fault seed. This is an exploratory pilot,not the full ablation or held-out validation.

| Mode | Variant | Pass / planned | Verifier tokens | Total tokens | Runtime errors |
| --- | --- | ---: | ---: | ---: | ---: |
| nonthinking | D | 2/4 | 26,458 | 138,998 | 0 |
| nonthinking | no_risk | 2/4 | 10,072 | 129,020 | 0 |
| nonthinking | no_schema | 3/4 | 27,380 | 166,419 | 0 |
| nonthinking | no_confidence | 2/4 | 26,463 | 139,027 | 0 |
| nonthinking | random_rate_matched | 2/4 | 21,376 | 132,079 | 0 |
| thinking | D | 3/4 | 47,008 | 204,919 | 0 |
| thinking | no_risk | 3/4 | 24,885 | 195,345 | 0 |
| thinking | no_schema | 4/4 | 28,092 | 167,848 | 0 |
| thinking | no_confidence | 3/4 | 46,082 | 187,508 | 0 |
| thinking | random_rate_matched | 3/4 | 50,129 | 247,885 | 0 |

The modes run sequentially. Agent and verifier thinking change together;this pilot does not isolate which role causes a difference. All other settings are fixed. Random selection matches the mode-specific frozen D expected selection rate,not exact tokens. Overlapping triggers remain active when one trigger is removed. Report actual selections,errors and token costs alongside passes;do not infer equal reliability.

Each cohort release contains the full replay audit,per-episode evidence,variant dashboards,paired differences and frozen source/raw logs. The original full-grid design remains unexecuted.
