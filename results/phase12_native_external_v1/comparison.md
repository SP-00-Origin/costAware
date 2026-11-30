# Phase12:native versus external evidence

This comparison keeps the controlled procurement experiments and the small external retail pilot as separate tracks. Their scores answer different questions and are not combined.

| Property | Controlled native track | External retail pilot |
| --- | --- | --- |
| Data |20 hand-written synthetic procurement tasks,deterministic states |Official pinned v2.0.0 base retail tasks33/34,selected because scoring is DB-only |
| Completed scope |960 Qwen/Nemotron model-mode baseline episodes;separate40-episode ablation pilot |4 Qwen nonthinking OFF/ON episodes,one seed |
| User interaction |Fixed natural-language task goal |Dynamic local Qwen user simulator with private customer instructions |
| Verification |A/B/C/D;separate labelled D-trigger removals/random pilot |OFF or verify each agent tool result with domain-adapted observation-only concerns |
| Recovery |Frozen native read-retry and replanning rules |Agent replanning;no automatic external tool retry |
| Fault labels |Seeded injected-observation faults;true/observed replay |No injected faults;truth-labelled detection metrics unavailable |
| Success |Deterministic procurement oracle checks all final requirements |Official database evaluator on DB-only tasks;premature termination scores0 |
| Model resources |8192 context,4096 output per role/request,30 original agent actions |Same per-request settings,but30 official interaction steps include conversation turns |
| Runtime |Original costaware_env,Python3.11 |Cloned costaware_tau312_env,Python3.12;user-site imports disabled |
| Additional costs |Agent and verifier |Agent,verifier and user simulator,separately recorded |

## Native results

| Model/mode | Policy | Passed / planned | Runtime errors | Agent tokens | Verifier tokens |
| --- | --- | ---: | ---: | ---: | ---: |
| Qwen/nonthinking | A | 33/60 | 0 | 1,787,501 | 0 |
| Qwen/nonthinking | B | 37/60 | 0 | 2,009,394 | 902,223 |
| Qwen/nonthinking | C | 36/60 | 0 | 1,968,888 | 317,272 |
| Qwen/nonthinking | D | 38/60 | 0 | 1,985,784 | 488,715 |
| Qwen/thinking | A | 43/60 | 0 | 2,002,743 | 0 |
| Qwen/thinking | B | 53/60 | 0 | 2,283,750 | 1,433,175 |
| Qwen/thinking | C | 42/60 | 0 | 2,090,896 | 471,706 |
| Qwen/thinking | D | 51/60 | 0 | 1,992,182 | 582,857 |
| Nemotron/nonthinking | A | 0/60 | 3 | 3,570,519 | 0 |
| Nemotron/nonthinking | B | 0/60 | 0 | 2,496,821 | 878,324 |
| Nemotron/nonthinking | C | 0/60 | 0 | 2,694,287 | 320,565 |
| Nemotron/nonthinking | D | 0/60 | 0 | 2,812,008 | 610,406 |
| Nemotron/thinking | A | 9/60 | 5 | 2,020,488 | 0 |
| Nemotron/thinking | B | 14/60 | 4 | 1,920,739 | 737,273 |
| Nemotron/thinking | C | 10/60 | 10 | 2,136,294 | 328,632 |
| Nemotron/thinking | D | 12/60 | 5 | 1,905,919 | 361,970 |

## External results

| Variant | Passed / planned | Runtime errors | Agent tokens | Verifier tokens | User-simulator tokens |
| --- | ---: | ---: | ---: | ---: | ---: |
| OFF | 0/2 | 0 | 150,436 | 0 | 15,623 |
| ON | 0/2 | 0 | 160,491 | 46,231 | 17,569 |

Separate end-of-budget database-match diagnostic:OFF0/2,ON1/2. This does not replace official success. All four conversations hit max_steps;task34/ON has the correct database state,but the farewell exchange never terminates normally,so the official score is still0. The other three cases do not match the expected database. This distinguishes incomplete interaction from incorrect state.

The local user simulator invents order IDs and purchase details,while the agent sometimes invents lookup details or follows invalid customer IDs. In ON,the verifier raises14 concerns in14 calls,including concerns about truthful errors and valid lookup/status responses. Some concerns involve real procedural risks;without external truth labels these are not a measured false-positive rate. The pilot therefore demonstrates technical integration and exposes interaction/verifier limitations,but provides no reliable external evidence that adaptive verification improves success. All failures remain visible.

## What follows from the comparison

The native track measures whether selective verification changes reliability and resource use under controlled faults. Qwen thinking D used59.3% fewer verifier tokens and30.7% fewer total agent/verifier tokens than B,with51/60 versus53/60 passes. The paired success interval still allows a meaningful loss;equal reliability is unproven. Nemotron outcomes show the method does not rescue a model that struggles with the basic tools and workflow.

The external pilot checks whether a local model,domain tools,public-history verifier and deterministic state evaluation can be connected in another environment. It does not replicate native D or provide an external estimate of D's advantage. Any OFF/ON difference is specific to two closely related retail tasks and the chosen local user simulator. Their different interaction trajectories are not identical experimental exposures.

A change in external score cannot be assigned to verification alone without considering agent behaviour,user-simulator fidelity,context limits and termination. The external report and raw conversations document those factors. A functioning adapter is technical compatibility evidence;it is not proof of general reliability.

Native false-negative and false-positive counts refer to defined injected-observation labels. There is no equivalent label set in this external pilot. External unavailable cells stay not applicable rather than being filled with zeros. Local tokens also are not measured electricity,financial savings or comparable units across tokenizers.

## Scope at the requested stopping point

Phase10's authorized exploratory pilot and interpretation are complete;its full grid remains unexecuted. Phase11 supplies the pinned adapter,pilot,evidence and compatibility limitations. Phase12 supplies this two-track table and explicit measurement boundaries. These scoped deliverables do not establish held-out generalization or equal reliability. Phase13 final statistics,clean-machine reproduction and manuscript revision have not been started.

Sources:../phase9/README.md;../phase10_review_v1/review.md;../phase11_tau_retail_v1/phase11_report.md. Every table value comes from the input files whose hashes are in two_track_results.json.
