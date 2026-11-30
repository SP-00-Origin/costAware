# Phase 9 native model comparison

The fixed native comparison is complete: two checkpoints, thinking disabled/enabled for both roles, four policies,20 tasks and three fault seeds. This gives960 completed episode outcomes, including retained runtime errors. This is experiment inference, not model training. The20 synthetic procurement tasks were already used in development;no held-out-task result is claimed.

## Shared evidence

| Evidence | Location |
| --- | --- |
| Qwen3 8B, both modes,480 cases | [Mode comparison](../qwen_mode_baselines_v1/comparison_report.md) and [dashboard](../qwen_mode_baselines_v1/dashboard.html) |
| Nemotron3Nano4B, both modes,480 cases | [Mode comparison](../nemotron-3-nano_4b_mode_baselines_v1/comparison_report.md) and [dashboard](../nemotron-3-nano_4b_mode_baselines_v1/dashboard.html) |
| Matched checkpoint comparison | [Report](../qwen_nemotron_model_comparison_v1/comparison.md) and [case-level table](../qwen_nemotron_model_comparison_v1/case_comparison.csv) |
| Granite deployment did not pass readiness | [Diagnostic report](../granite_compatibility/compatibility_report.md) |
| Original Phase8 baseline | [Historical release](../phase8_qwen_baseline/README.md) |

Each checkpoint release has summaries,audits,per-episode reviews,dashboards,a full frozen ZIP and SHA256.json. The ZIP contains raw episode/request evidence,source/configuration snapshots,readiness evidence and model/backend metadata. Keep these archives intact. Local output/ contains scratch work and is not the shared release. Model weights and API keys are not included.

## Main results

| Checkpoint and mode | A pass /60 | B pass /60 | C pass /60 | D pass /60 |
| --- | ---: | ---: | ---: | ---: |
| Qwen3 8B,non-thinking |33|37|36|38|
| Qwen3 8B,thinking |43|53|42|51|
| Nemotron3Nano4B,non-thinking |0|0|0|0|
| Nemotron3Nano4B,thinking |9|14|10|12|

With thinking enabled,D used59.3% fewer verifier tokens than B on Qwen and50.9% fewer on Nemotron. D passed51 versus53 cases on Qwen and12 versus14 on Nemotron. These are observed cost/reliability tradeoffs,not proof of equivalent reliability. No noninferiority margin was declared;paired task-cluster intervals and actual costs are in the reports.

Nemotron non-thinking had three terminal HTTP500 errors;its thinking cohort had24 terminal errors and seven verifier errors. It frequently used invalid tools/IDs,stopped without completing the workflow or reached the generation allowance. These outcomes remain in the denominator and must not be presented as simulator failures or removed to improve results. Replay and deterministic reference controls passed. Granite's readiness failures are separate and are not pooled into this comparison.

## Fixed settings and limitations

Both checkpoints used8192 context,4096 generated tokens per agent/verifier request,30 original actions,temperature0,model seed7,fault probability0.25 and fault seeds7/12/23. Both roles use the same checkpoint/mode. The simulator,task data,recovery and final-state oracle were held fixed. See [protocol](../../experiments/protocols/model_comparison_v1.json).

The models differ in capacity,architecture,tokenization and native deployment. This does not isolate a model-family effect or rank their best possible tuned performance. Local tokens are resource proxies;energy and monetary cost were not measured. Qwen's requested cooling pauses,partial attempts and concurrent model download are documented in its archive. Timing comparisons require those qualifications.

## Reproduction and next phase

The [claim support note](claim_support.md) explains the planned D-versus-B/C comparisons in plain language. [Paired estimates](policy_pair_comparisons.json) retain every model and mode,including negative results and nominal task-cluster uncertainty intervals.

Use costaware_env and the repository requirements. experiments/collect_frozen_modes.py collects paired profiles;its --model and --compatibility-record options substitute a verified checkpoint. experiments/audit_phase8.py audits an explicit events.jsonl with --config. experiments/analyze_frozen_modes.py packages a completed paired study. experiments/compare_model_baselines.py compares two completed studies. The frozen ZIP contains the exact generation source/configs for historical reproduction;record any relocation of archived absolute paths rather than rewriting original evidence.

The current manuscript remains a continuing report;these new Phase9 findings are not yet incorporated into its results section. Phase10 will separately label trigger ablations without overwriting these baselines. Full matched clean controls,held-out tasks and additional repetitions are possible extensions,not completed evidence. External benchmark feasibility and final statistics/reproduction/report work remain separate steps.
