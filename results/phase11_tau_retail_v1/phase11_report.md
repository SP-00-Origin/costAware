# Phase11 pinned external retail pilot

Official tau2-bench release v2.0.0,commit 989d3285ae669e49503324bdb9981bf14fccedeb. Base retail tasks33/34 are the two DB-only tasks;they were selected before inference to preserve deterministic scoring. This is a four-episode custom compatibility/performance pilot,not a text-v1 leaderboard evaluation.

| Variant | Passed / planned | Errors | Agent tokens | Verifier tokens | User-simulator tokens |
| --- | ---: | ---: | ---: | ---: | ---: |
| OFF | 0/2 | 0 | 150,436 | 0 | 15,623 |
| ON | 0/2 | 0 | 160,491 | 46,231 | 17,569 |

The same Qwen3:8b checkpoint runs all three roles sequentially with thinking off,8192 context,4096 output tokens and model seed7. Official agent/user prompts,domain tools and database evaluator are retained;local transport is substituted. ON adds an observation-only verifier and uncertain concerns for replanning. It does not reproduce the native procurement selector or automatic read retry. No injected native faults or LLM-based reward judge are used.

All errors remain in planned denominators. Premature termination is not success even if a partial database effect happens to match. State replay and per-task reference/empty controls are in audit.json. Role-specific calls,resource warnings and verifier errors are in summary.json. Unknown usage from failed requests is not silently treated as measured zero.

Two closely related tasks and one local user simulator cannot establish generalization,equivalence or adaptive-Policy-D superiority. User generation can vary with agent history. No external scores are pooled with native scores. Native fault detection/selection confusion metrics are unavailable here because the external pilot has no seeded corruption labels.

A startup-only adapter failure occurred before any inference in the retained readiness record;the official user builder fixed the missing-user-tools assumption. No completed model outcome was replaced. The original costaware_env remains on Python3.11;this run uses the separate cloned Python3.12 environment with user-site imports disabled.

{"task_id": "33", "policy": "OFF", "termination": "max_steps", "recorded_reward": 0.0, "replayed_database_reward": 0.0, "db_check": {"db_match": false, "db_reward": 0.0}, "messages": 31, "strict_tool_output_replay": true}

{"task_id": "33", "policy": "ON", "termination": "max_steps", "recorded_reward": 0.0, "replayed_database_reward": 0.0, "db_check": {"db_match": false, "db_reward": 0.0}, "messages": 31, "strict_tool_output_replay": true}

{"task_id": "34", "policy": "OFF", "termination": "max_steps", "recorded_reward": 0.0, "replayed_database_reward": 0.0, "db_check": {"db_match": false, "db_reward": 0.0}, "messages": 31, "strict_tool_output_replay": true}

{"task_id": "34", "policy": "ON", "termination": "max_steps", "recorded_reward": 0.0, "replayed_database_reward": 1.0, "db_check": {"db_match": true, "db_reward": 1.0}, "messages": 31, "strict_tool_output_replay": true}

## Conversation and termination review

The conversations must be reviewed alongside the rewards. Repeated requests,invalid order identifiers and the30-step interaction limit can prevent task completion. The local user simulator sometimes invents purchase information;the retained messages include an ORD123456 claim that is absent from the benchmark database. This undermines customer-simulation fidelity and prevents attributing failures solely to the agent or verification. No prompt was tuned after these outcomes.

trace_diagnostics.json lists invalid order-ID calls,which were mentioned by the user before the call,tool errors and tool sequences. Full messages and role-specific model inputs are retained in the frozen archive. This is a source-of-error diagnostic,not a ground-truth classification of every conversational error.
