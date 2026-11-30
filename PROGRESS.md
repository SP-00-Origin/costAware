# Progress

What is done, what is next, and what to know before starting. Updated after each step.

## Done

| Phase | What | Done by | Where to look |
|---|---|---|---|
| 0 | Design frozen: environment, tools, faults, oracle, policies, metrics | Team | `docs/Cost_Aware_Adaptive_Verification_Updated_Implementation_Plan.md` |
| 1 | Deterministic procurement simulator, 17 tools with risk tiers | Krish | `src/environment/` |
| 2 | 20 hand-written tasks (7 easy, 8 medium, 5 hard) and a non-LLM oracle | Krish | `tasks/`, `src/evaluation/` |
| 3 | Fault injector (8 fault types, seeded) and replay | Krish | `src/faults/` |
| 4 | LangGraph agent, `run_agent.py`, one JSONL log per episode | Krish | `src/agent/` |
| 5 | Self-verifier, one-retry recovery, replanning concerns, logs and offline demo | Krish | `src/verifier/`, `src/agent/graph.py`, `scripts/demo_recovery.py` |
| 6 | Configurable A–D timing, observed-result checks, action confidence and comparison demo | Krish | `src/policies/`, `src/agent/`, `scripts/demo_policies.py` |
| 7 | Core config-driven harness, JSONL/parser, metrics, dashboard and readable traces; final engineering gate passed 2026-11-21 | Siddharth; Shivam (local validation) | `experiments/`, `src/evaluation/`, `docs/PHASE7_CHECKS_AND_PHASE8_START.md` |
| 8 | Audited Qwen baseline and full replication, frozen evidence and continuing report; merged at 125182c | Shivam | `results/phase8_qwen_baseline/`, `docs/costAware_Research_Report.docx` |
| 9 | Frozen native model/mode grid: Qwen and Nemotron,960 audited episodes; no held-out claim | Shivam | `results/phase9/README.md` |
| 10 | Authorized40-episode exploratory trigger pilot complete and reviewed;full grid remains unexecuted | Shivam | `results/phase10_balanced_pilot_v1/`, `results/phase10_review_v1/review.md` |
| 11 | Pinned external retail adapter and4-episode OFF/ON pilot complete;strict replay,controls and limitations recorded | Shivam | `results/phase11_tau_retail_v1/` |
| 12 | Separate native/external evaluation tables and measurement limitations complete;no pooled score or generalization claim | Shivam | `results/phase12_native_external_v1/comparison.md` |
| 13 | Final taxonomy, paired statistics, editable chapter and fresh-environment same-laptop scripted reproduction complete; independent-machine exit criterion remains open | Shivam | `results/phase13_finalization/`, `docs/costAware_Book_Chapter.docx` |

When a phase is finished, add its row with who did it. The AI uses "Done by" to decide whether to test the next person (`repo_instructions.md` §3a).

- 2026-11-05: Groq provider added, so the real agent can run with a Groq key. It is in its own pull request (`krish/groq-provider`); merge it before this one.
- 2026-11-05: Repo rules and this file added.
- Tests: all pass with `python -m pytest tests -q`, no API key needed.
- Details and decisions for Phases 1–4: `docs/PHASES_1-4.md` and `docs/decisions.md`.

## Not shown yet

- Phase 4's "agent completes a meaningful subset of clean tasks" with a real LLM. This can be done with Groq once `krish/groq-provider` is merged:
  `python run_agent.py --task all --provider groq`

## Phase 5 validation — 2026-11-18

- Implemented on `krish/phase5-verifier`, based on `krish/repo-structure` plus
  existing Groq support (`070eda1`). Krish's post-fetch Git output on 2026-11-18
  confirms Phase 5 commit `d4eafe5` matches `sp/krish/phase5-verifier`.
- Verifier receives only the goal, action and observed history, never true results,
  fault labels or oracle metadata. Real providers use a separate model instance.
- A suspicious result gets one same-tool retry through the normal fault injector,
  then another check. Continued suspicion goes to the agent for replanning.
  Verifier failures request replanning without repeating a potentially successful write.
- Same recovery rules under B/C/D; A skips verification and recovery. C retains its
  existing zero-based schedule (agent steps 0, 3, 6), unaffected by extra retry calls.
- Logs include both tool attempts, verdicts/errors, final result used, calls, tokens,
  verifier latency and unresolved concerns. `recovered_steps` means the verifier
  accepted a retry, not that the true state is correct; only the oracle establishes success.
  `unrecovered_steps` counts concerns unresolved at the automatic retry limit.
- Validation: `venv\Scripts\python.exe -m pytest tests -q` — 221 passed.
  Includes all 20 clean tasks under A–D, bounded retries, timeout-after-write duplicates,
  observed-only verifier input, replay and error accounting.
- Demo: `python scripts/demo_recovery.py` — same initial wrong budget, A fails,
  B detects the conflict, retries, changes supplier and passes. Logs: `logs/phase5_demo/`.
- All validation is offline. Scripted verifiers are test stand-ins, not LLM reliability
  results. Live Groq/Anthropic verification has not been run in this step.
- Follow-up review (2026-11-18): verifier, recovery, graph integration, provider wiring
  and related tests inspected; no blocking issue found in that scope. Full suite rerun:
  221 passed. Git branch/history and remote freshness were not checked in this review.
- CLI: `python run_agent.py --task T01 --provider scripted --policy B`.
  Real runs use the selected provider and agent model by default; `--verifier-model`
  overrides the verifier model. Programmatic B/C/D runs must supply `verifier_llm`.

## Phase 6 validation — 2026-11-18

- Krish confirmed the Phase 5 PR is open and approved the three-step Phase 6 plan.
- User-created branch: `krish/phase6-polices` (exact spelling), from Phase 5 `d4eafe5`.
- Step 1 implemented, not committed: `src/policies/config.py` validates interval
  and confidence threshold; defaults remain 3 and 0.6. Policy C stays zero-based.
- Policy D checks required fields and types across all 17 tool outputs, including
  nested records, finite/non-negative numbers, budget/quote arithmetic and status
  consistency. Checks use only observations; valid empty lists and declined discounts
  are accepted. Passing these checks is not proof of oracle success.
- Step 2 implemented, not committed: all A–D agent tool schemas request `_confidence`
  with the action. The graph removes it before simulator execution and fault-key creation.
- D reads validated action confidence, never confidence embedded in a tool result.
  Logs record `action_confidence` and `confidence_source` (`self_reported` or `unavailable`).
  Missing/invalid scores become null; other D triggers still apply. Automatic retries
  have no newly generated score. The scripted reference agent does not invent one.
- Prompt/tool format is identical under A–D; confidence adds no extra model call.
  This is self-reported action confidence before the result, not calibrated correctness.
- Step 3 implemented, not committed: `build_graph()` and `run_episode()` accept
  `policy_config`; validate/copy it before execution and retain the resolved settings
  plus `max_steps` in episode summaries, including failed runs.
- `scripts/demo_policies.py` runs one task under all A–D with fresh, identical scripted
  models and the same fault seed/rate/limits. CLI accepts interval and threshold.
  Default runs write to a new folder under ignored `logs/phase6_demo/`.
- Validation: `venv\Scripts\python.exe -m pytest tests -q` — 343 passed.
  Covers confidence isolation, invalid inputs, settings/log roundtrip, retry scheduling,
  seeded replay and comparison CLI behavior, alongside all existing tests.
- Demo: `venv\Scripts\python.exe scripts/demo_policies.py --task T01 --seed 7 --fault-rate 0.25`
  — exit 0. A/B/C/D selected 0/5/2/4 actions for verification, no retries; all oracle PASS.
- These are offline plumbing checks. Scripted actions do not adapt or report confidence,
  and the scripted verifier checks explicit errors only; no live reliability result.
- Core Section 10 Phase 6 implementation is complete; Git review/commit/PR remain pending.

## Phase 7 implementation on siddharth/phase7-harness

- Added a config-driven A–D experiment runner, append-only JSONL, replayable summaries, matched comparisons against B, and a local HTML dashboard with episode traces.
- The dashboard counts selected agent actions and actual verifier calls separately. Rechecks count only toward calls.
- Gemini and OpenAI are available alongside the existing providers. The verifier uses its own tool-free model instance.
- Offline validation: 348 tests passed. All 16 planned episodes completed in the scripted batch. The JSONL regenerated the summary, paired comparison, and dashboard.
- Pending review and commit. After review, run a small matched Gemini pilot before freezing the Phase 8 experiment config. The scripted batch validates the harness and supplies no live reliability or pricing evidence.

## Phase 8 Gemini preflight

- Added live pilot and baseline configs and offline fault-label diagnostics to the dashboard. The 20-task baseline validates as 240 paired episodes.
- The eight-episode pilot was interrupted while waiting for Gemini. A bounded T01 Policy A retry executed two tool actions and then ended in a recorded GoogleAPIError. Both logs are visible as incomplete or errored runs. No comparative live result is available yet.
- The runner now records safe HTTP status details and uses bounded Gemini retries. A further T01 Policy A rerun recorded HTTP 503 Service Unavailable in run `071ccddc86584528afb8278a70331cec`. The eight-episode pilot and baseline are still pending.
- Offline validation: 351 tests passed. Run the eight-episode pilot again when generation requests are stable, then use the baseline config.
- Latest Gemini pilot (`859a497b89074c8db4653c6b41dbda3f`): five oracle passes in eight planned episodes. D passed both tasks with eight verifier calls and no verifier errors. Agent-side HTTP 503/504 errors stopped both B episodes and one C episode, leaving no completed pairs against B.

## Phase 8 Groq pilot follow-up

- Groq GPT-OSS agents now use a 4,096-token response budget. Episode reports record agent finish reasons, tool-call counts and token usage. A length-limited response without a usable tool call gets one retry.
- The Groq GPT-OSS verifier requests JSON objects and validates the verdict. All verification policies send suspicious writes back to the agent with a read-only state-check instruction. Automatic recovery still retries reads once.
- The original Groq pilot (`734152f2719d4dd7b76033ae0260b7f7`) exposed early stops and a duplicate write. Use the new matched pilot (`5f122c6ff6934e2bb525eeb813b6a38e`) to check the revised pipeline before freezing a baseline.
- The revised pilot recorded one completed oracle pass (T01/A) and seven episode-level HTTP 429 errors. T01/B logged 17 verifier calls and zero automatic retries on writes flagged for replanning. Both D episodes stopped at the provider rate limit before tool execution. No complete matched comparison is available.

## Next

### Teacher presentation and Llama diagnosis — 2026-11-25

- Verified results/phase8_qwen_baseline/dashboard.html against SHA256.json and
  served it through an ephemeral local HTTP server. HTTP200 response bytes match
  the frozen file and identify fbe4b0bd3309497da33ee617c1fe2983. Phase9 IDs are absent.
  Presentation command from repo root: python -m http.server 8765 --bind 127.0.0.1
  --directory results/phase8_qwen_baseline; open /dashboard.html at that port.
- Confirmed max_steps30 is an experiment action cap, configurable through the
  CLI/config. It counts original agent tool actions, with recovery calls separate.
- Inspected Llama T01 inputs: one tool call per response, finish tool available,
  observed summary reports a usable vendor and RELEASED quantity10 order by action8.
- Four next-action probes from saved observed histories compared original inputs
  with generic observed-only reconciliation/replan cues. T01 original rereads vendor
  status and cue reads budget. T14 original repeats premature release and cue reads
  vendor status. No finish/approval obtained in these single-step probes. This does
  not establish that longer replanning can never work. No tool actions executed.
- Probe evidence output/llama_replanning_probe_2ab7a9edae6e42489c6b42516d644173/probe.json.
  Same model digest/options/source; Llama unloaded afterward. Frozen results retained.
- Before a full Llama grid, use a separately versioned development experiment on
  goal completion, ID grounding and loop response. Qwen remains the primary measured
  model. A different-family pilot is an alternative if Llama remains inefficient.

### Phase 9 first controls and sequential Llama pilot — 2026-11-25

- Shivam approved the Qwen clean control followed by a Llama 3.1 8B pilot and
  explicitly required running checkpoints one at a time. Both were unloaded
  after collection. Ollama is idle; both model downloads are stored on D:.
- Qwen clean run 09ace5ea462d4e51bc88c65c4ee8a5f2 completed all240 episodes.
  A/B/C/D passes39/39/41/39 of60; verifier calls0/521/186/186.
  All2063 tool events replay, oracle/routing/counters agree; no injected faults,
  runtime errors, verifier errors or agent context warnings.
- Compared to frozen faulted run fbe4b0bd3309497da33ee617c1fe2983, clean-minus-
  faulted success differences A/B/C/D were +10/+3.3/+8.3/+1.7 percentage points.
  All task-cluster95% intervals include zero. Clean trial seeds are stability
  repeats with fixed generation seed7 and temperature0, not random model samples.
- Git checkout changed only LF/CRLF in prompts/evidence/variants. Both archived
  source byte hashes remain recorded. Content equality was verified against
  archives before comparing conditions; actual prompt changes are rejected.
- Llama downloaded to D:/Ollama/models. llama3.1:8b digest46e0c10c039e...
  Q4_K_M. Clean pilot1a7871aab25a4d94afaececfe6f2d8b4 ran T01/T08/T14/T16,
  A–D, seed7, same context/output/action settings:16 cases. A/B/C/D pass1/2/1/1
  of4; matched Qwen subset2/3/3/3. Zero runtime/verifier errors or context warnings.
- All16 Llama episodes hit30 actions. T01 reaches correct state then loops on
  vendor reads; T08 invents PO1 IDs without the purchase; T14 repeats premature
  releases, with B correcting one case. Valid API/JSON does not imply robust
  planning or completion. Full Llama grid should await a separately versioned
  diagnosis/decision. No model-specific prompt or oracle changes were made.
- Added explicit clean/pilot configs, matched-condition comparison, and --config
  support in the20-task auditor. Full suite453 passed, including three regression
  tests rejecting source-content/hash mismatches. All240 frozen Phase8 trajectories
  still replay and their numerical intervals are preserved with current source.
- Local reports: output/phase9_qwen_clean_vs_faulted/clean_vs_faulted.md and
  output/phase9_llama_vs_qwen_pilot/matched_pilot.md. Per-run dashboards rebuilt.
  Verified evidence bundle output/phase9_local_model_validation.zip (31 artifacts)
  preserves both new collections, comparisons, source and frozen Phase8 reference.
- Phase9 remains in progress. Held-out tasks, additional generation repetitions
  and full cross-model evaluation remain prospective. No commits or pushes.

### Phase 9 design review — 2026-11-25

- main and origin/main match 125182c after fetch. The Phase 8 changes are committed
  and shared. Earlier chronological notes about uncommitted work are historical.
- Shared-file and archived-artifact SHA-256 checks pass. Final passes A/B/C/D
  33/37/36/38 of 60, calls 0/642/241/322. Preserve both complete collections.
- Proposed first step is a matched fault-free control on explicit T01–T20,
  A–D, original trial seeds 7/12/23, fixed model seed 7 and unchanged generation
  settings: 240 episodes. Clean trial seeds serve as stability repeats.
- Further design proposals need approval before implementation: generation-seed
  repetitions in matched clean/faulted pairs; 30 new validated cases spanning
  multiple families, with 10 development and 20 held-out cases declared before
  agent evaluation; then cross-model evaluation and optional fault-rate sweep.
- Temperature-zero generation repetitions do not guarantee distinct random
  samples. Keep model-generation seeds separate from task/fault seeds in reports.
- A single-family generated task template exists. More parameter variants from
  that template alone do not supply coverage of the other task families.
- Phase 10 retains trigger ablations and matched-budget random selection. Phase 9
  should preserve full observations and declared splits so those tests are feasible.
- No Phase 9 collection or generation-code edits started. Branch/implementation
  choices await discussion. All commands use costaware_env; Shivam pushes.

### Additional-seed readiness completed — 2026-11-22 (latest)

- Shivam accepted original qualified supplier rules for the primary baseline;
  suspension_only remains optional/separate. Ran T08/T10/T16/T18 under A–D with
  fault seeds 12/23, clean and 0.25 faults: 64 episodes. Qwen qwen3:8b, context 8192,
  temperature 0, thinking false, fixed generation seed 7; no source/settings tuning.
- Clean 5530d3bc5ba34b73b235e172cd4a45db: A 2/8, B 6/8, C 4/8, D 6/8.
  Verifier calls A/B/C/D: 0/102/34/40.
- Faulted 53870601f195413286d914336704838d: A 2/8, B 4/8, C 5/8, D 5/8.
  Verifier calls 0/117/40/59; selected original actions 0/104/37/48. Retry rechecks
  explain the difference. Corrupt original actions selected/exposed: A 0/17,
  B 17/17, C 7/20, D 17/18. Accepted corrupt checks/checked: B 2/23, C 1/9, D 3/22;
  A has no checked-observation FNR. These diagnostics do not establish recovery.
- All 64 action sequences replay exactly. Independent oracle verdict/diff, policy
  trigger decisions and recorded counters reproduce. Model/source/task identities
  match between clean/faulted batches. Zero provider/verifier errors or agent context
  warnings; peak agent input 5322. No LLM acceptance of failed deterministic checks
  recorded; plausible corruptions and unsafe decisions can still be accepted.
- Manually reviewed examples: T08/23/B warns about suspended supplier but agent
  releases anyway; T16/23/B cancels bad supplier order and replaces with V1, but
  quantity 30 vs required 20 still FAILs. T16/23/C PASSes despite skipped corruptions.
  T10/12/A can reject an expired quote using its remaining status field; T10/23/A
  PASSes when release response loses po_id but real release succeeds. All 16 new
  T18 cases FAIL; this remains a model/business-rule limitation, not a missing option.
- Reports: output/multiseed_validation/review.md, review.json, failure_review.md;
  auditor output/audit_multiseed_validation.py. Dashboard updated. Four selected
  medium/hard tasks and two fault seeds are not a full baseline or superiority proof.
- Prepared/validated experiments/configs/phase8_ollama_baseline.json: original rule,
  all 20 tasks × A–D × fault seeds 7/12/23 = 240 episodes at fault rate 0.25, same
  local model/options and max 30 actions. This full baseline has NOT been executed.
- Remaining Phase 8 work: archive/freeze code/model/task/config identities; collect
  the full primary grid; audit full data; produce final table/plot and paired CIs;
  complete expanded Pareto/cost/budget analysis and honest local monetary treatment;
  write short results/failure/reproduction report. Plot/paired code exists, but
  not every expanded-plan metric or confidence interval is implemented.
  Checklist: output/PHASE8_REMAINING.md. Branch/commit decisions still deferred;
  no commits/pushes. Latest source suite remains 450 pass; this step added configs
  and analysis artifacts, not production-code changes.

### Supplier rule option and broader task tests — 2026-11-22 (preceding step)

- Shivam proposed removing supplier approved/unapproved as a purchase criterion
  while retaining suspension, and requested other tasks. Only original T18 has an
  unapproved but nonsuspended vendor. Supplier approval is retained in default
  qualified mode; new explicit suspension_only mode ignores it but still requires
  eligibility/non-suspension and all purchase-order manager approvals and other rules.
- src/environment/variants.py transforms task copies, not tasks/tasks.jsonl. T18's
  alternative reference/expected vendor becomes V2; negative becomes suspended V3.
  Public variant vendor responses omit supplier approved before fault injection.
  Agent/verifier summaries, diagnostics and oracle use the same declared rule.
  Batch configs, outcomes and dashboards label the mode; old logs remain original.
- All 450 offline tests pass, including reference/negative controls for all 20 tasks
  under the alternative, default-rule preservation, suspended/ineligible rejection,
  input contracts and metadata. No dependencies added; all changes uncommitted on main.
- Original-rule broader pilot T08/T10/T16, all A–D, seed 7, clean and faulted:
  b0d39f043ade49e68822b719b8ea48d0 (clean 9/12),
  5f55d05fca244dab878cce3741422eef (faulted 4/12).
  T08: A FAIL, B/C/D PASS in both conditions. T10: clean all PASS; faulted only C
  PASS. T16: clean B/D PASS, A/C FAIL; faulted all FAIL. T10 stale quotes falsely
  show an expired quote as active; A/B/D buy it. T16 bad choices use suspended V2.
  No context warnings/provider/verifier errors; peak agent input 4674 at 8192.
- Fresh T18 rule comparison with identical code/model/settings across all batches:
  qualified clean 5f308ce737e14d0b85464a4ff455e450 and faulted
  928a90d36ec5420283f95f9bbbb09498: all 8 FAIL.
  suspension_only clean 7bb5a64591024fce929488b2e7f12169 and faulted
  c7151227651e44b28c3c34c922611152: all 8 PASS. All select V2, which is legal only
  under the alternative. This is a changed success rule, not improved verification.
  No context warnings/provider/verifier errors; peak agent input 4108.
- All 40 new action trajectories replay, and independent oracle verdict/diff match
  recorded task snapshots. Old 24 diagnostic episodes also reproduce after adding
  opt-in rules. Audits/reviews: output/supplier_diagnostic_pilot/ and
  output/vendor_rule_comparison/. Dashboards updated and modes labelled.
- Next: choose/freeze the company's supplier rule, investigate quote-validity checks
  and suspended-supplier recovery across more seeds, then prepare the 240-episode
  baseline. Do not pool the two rule modes or infer superiority from one seed.
  Nothing committed/pushed. Pending rule decision is in docs/decisions.md.

### Compact evidence and specific diagnostics — 2026-11-22 (preceding step)

- Shivam approved the environment/input improvements after discussing why a fault
  need not cause final-state failure. Replaced repeated vendor assessments with one
  observed vendor record, quote links, order lifecycle/quantity/approval IDs, budget
  remaining and explicit next status reads. Failed status reads invalidate a prior
  usable summary. Raw observations/provenance remain in the trajectory.
- Clarified profile/status tools, supplier vetting, cancellation and approval
  arguments. Shared agent prompt is 311 words vs 528; summaries on the same archived
  T18 traces shrink about 42–47%. Identical scaffolding applies across A–D.
- Deterministic validation now emits exact field/arithmetic/status reasons. Existing
  boolean policy checks use those reasons; LLM verdicts remain separate and are not
  overridden. Reports show diagnostics and explicit LLM/diagnostic disagreement.
  Runtime fingerprints now include tool descriptions in src/environment/tools.py.
- Offline suite: 420 pass. New controlled graph cases show a false vendor-approval
  observation -> bad purchase -> FAIL when trusted, and a recheck -> valid purchase
  -> PASS. A separate false write-response quantity control still correctly PASSes
  when the real released order remains correct. These are stand-ins, not Qwen claims.
- Matched Qwen qwen3:8b 8K, seed 7 pilot: clean
  4da7b1351d0d4bbf96f6d41e23e39ba4 and faulted 4f8a1e65c02644cc8980176a0d5665eb.
  Each passes 8/12: T01/T14 all policies PASS, T18 all FAIL. All 24 action sequences
  replay and independently recomputed oracle verdicts/diffs match. Reports rebuilt.
- No provider/verifier errors or agent context warnings. Peak agent/verifier input
  3828/2055. The T01 arithmetic fault is now detected when selected under B/D;
  no logged LLM acceptance of a failed deterministic check in this pilot.
- T18 now checks V1 and V2 but still buys from unapproved V2. Verifier sometimes
  treats vendor approval as if purchase-order manager approval could resolve it.
  The oracle correctly rejects that state. Shorter inputs have not solved this
  semantic error; do not claim overall verification correctness from zero diagnostic
  disagreements. One seed cannot establish policy superiority or causal improvement.
- Latest Policy A fault counts: T18 one/FAIL, T01 three/PASS, T14 one/PASS. These
  differ from the preceding pilot because the agent's tool choices changed.
- Artifacts: output/compact_evidence_pilot/review.json and review.md;
  output/audit_compact_evidence.py. Source changes uncommitted on main; no push.
  Next review supplier-approval interpretation and agree a fixed model/reasoning
  comparison before the full 240-episode baseline. Do not tune task-specific answers.

### Environment/input audit — 2026-11-22 (after guidance pilot)

- Policy A in the latest faulted batch: T18 zero injected faults/FAIL, T01 three/PASS,
  T14 two/PASS. A disables the separate verifier, but its agent still makes status
  rechecks. Corrupted display values did not necessarily affect real final state.
- All 20 task reference/negative controls validate again. An additional T18 route
  chooses vendors using observations only and passes: V1/QY1 costs 10350 against
  40000 available budget; 8000 is an approval threshold. Tasks are solvable.
- Confirmed input limitations: repeated nested vendor facts; partial vendor-profile
  results require a separate standing check; summary omits order lifecycle status
  and explicit next reads. Clean T18 A/B/C leave V1 status unknown rather than check it.
- Confirmed verifier errors: B/D ignore a true arithmetic/schema diagnostic on T01
  quotes; clean T18/B mistakes truthful bad standing for faulty output and confuses
  approval threshold with budget in a warning. Do not attribute all failures to faults.
- Audit/report and recommendations: output/environment_setup_review.md. Next discuss
  simpler observed-only evidence, lifecycle/approval guidance, specific diagnostics
  and controlled decision-critical faults before another live comparison. These
  presentation issues are confirmed, but their causal impact requires an ablation.
  No experiment logic changed during this audit; no commits or pushes.

### Shared vendor guidance validation — 2026-11-22 (preceding pilot)

- Shivam approved adding observed-only usable/unusable/unknown vendor assessments,
  quote/order vendor links, price-ranking clarification and explicit draft recovery
  guidance. These are shared by A–D; only verification timing differs. Missing or
  non-boolean status is unknown, an explicit bad flag is unusable, and all three
  required flags must be observed for usable standing. No truth lookup, automatic
  action blocking, vendor substitution or oracle change was added.
- New 8K, Qwen qwen3:8b, seed 7 pilot on T18/T01/T14 under A–D:
  clean d1baaad7d17b4388a1551162618a8ea7 passes 8/12;
  fault rate 0.25 d5311caf808345cf8184dee48779af75 passes 7/12.
  T18 fails all eight episodes. T01/T14 pass all clean episodes; faulted T01/D
  fails after invalid approve_order arguments and incomplete approval/release.
- T18 clean D releases a valid V1 replacement but leaves an invalid V2 draft active:
  vendor standing and duplicate checks correctly fail. Faulted B cancels the bad
  draft and creates V1 but stops before approval/release. Correct warnings do not
  guarantee that the agent completes recovery or the whole task.
- Four agent context warnings occur in faulted T18 (B: three, D: one); maximum
  reported agent input 8049 at 8192 context. No provider or verifier errors. Context
  pressure remains for long histories; clean T18 also fails without such warnings.
  A configured fault rate does not guarantee faults in every episode (T18/A has zero).
- Validation: 404 offline tests pass, including shared agent/verifier input checks
  and controlled warning ignored/followed tests. All 24 action sequences replay
  exactly, and independent final-state oracle evaluations reproduce every verdict
  and diff using each run's task snapshot. Reports/dashboard rebuilt from the logs.
  Audit: output/vendor_guidance_pilot/review.json; output/audit_vendor_guidance.py.
- Work remains uncommitted on main; branch/commit choices deferred by Shivam.
  No full 240-episode baseline started. Next: review remaining completion/argument
  failures and context pressure, then agree a matched model/runtime comparison
  before freezing the Phase 8 configuration. These one-seed pilots cannot establish
  policy superiority. Do not retroactively replace previous runs or oracle outcomes.

### T18 evidence and context investigation — 2026-11-22

- Working on the current main checkout as requested; branch/push decisions deferred.
  Added an observed-only vendor evidence summary shared by agent A–D and verifier
  B/C/D, quote/order-to-vendor links, explicit independent flag/ID instructions and
  regression tests. No hidden state, automatic vendor substitution or oracle changes.
- Restarted the existing Ollama background processes with D:/Ollama/models. The model
  files were intact; the previous server saw no models. Setup-error run
  52b02fa37c214ae1948123eb6c6ce01b has four model-not-found errors, no tool actions.
- New fixed-code T18 pilot: A–D, seed 7, clean/faulted at 8192 and 16384 context.
  Runs: 5973aacbb4d34e0e93a632fb35b9701a (8K clean),
  765a8887b0f740c4ad2473f973bf3477 (8K faulted),
  81248027e571447ba94172e6e081768b (16K clean),
  80c5e3ffaf154330b3d794853ff67186 (16K faulted).
  All 16 oracle FAIL; all trajectories replay exactly. No verifier errors or
  near-context warnings in these runs; peak input 5456 tokens. Larger context
  did not solve this task. At 16K, ollama ps reported 20% CPU / 80% GPU offloading.
- The agent now discovers the existing order rather than inventing its vendor ID,
  but still selects an unapproved replacement. Some verifier calls correctly flag
  that violation; the agent can still continue. compare_quotes ranks prices and
  does not vet suppliers. This remains a model decision/adoption limitation, not a
  corrected live task outcome. No full Phase 8 baseline started.
- Pilot audit: output/vendor_context_pilot/review.json. Tests: 390 passed.
  Ollama server was started in the background (PID 11596); log path in output/.

### Phase 7 final check and documentation — 2026-11-21

- On Shivam's request, use existing `shivam_branch` (exact spelling), fast-forwarded
  from 4421c65 to the already fetched main commit c511c37, preserving all work.
- Final offline gate: 387 tests passed, all 20 tasks validated, and scripted run
  `4d289b3ea7fb4bcfbd64b1354cf9d9f2` completed 16/16 episodes with oracle PASS.
  Reports rebuilt from JSONL with unchanged summaries; all 16 trajectories replayed
  exactly. This completes the original Section 10 Phase 7 engineering criterion,
  not every cost/budget feature of the expanded metrics plan.
- README rewritten around the problem, setup/policies, simulation and providers.
  Added `docs/edits/EXPERIMENT_SETUP_CHANGES.md`, `docs/OLLAMA_SETUP.md`,
  `docs/RUN_COMMANDS.md` and `docs/PHASE7_CHECKS_AND_PHASE8_START.md`.
  Local documentation links resolve and documented CLI entry points were checked.
- Phase 8 startup is documented, not executed: review T18/context behavior, agree
  acceptance and runtime settings, validate multiple seeds, then freeze the first
  20-task × four-policy × three-seed baseline. Existing Gemini config has 240 episodes;
  a local-Qwen baseline config has not yet been frozen.

### Implemented local validation improvements — 2026-11-20

- Shivam approved recovery replacements and deferred cancellation fees. Procurement
  tasks no longer have positive creation caps; explicit zero caps and active duplicate
  checks remain. Task data was regenerated and all reference/negative tests pass.
- Added native Ollama requests with explicit 8192 context, agent/verifier response
  limits 2048/1024, temperature 0, model seed 7, thinking off and bounded timeout.
  Groq/Gemini and other providers remain. Optional total-token budgets stop between
  episodes; they are not hard spending caps. Local validation has no aggregate cap.
- Verifiers share tool contracts and observable checks across B/C/D, with valid
  workflow guidance. Persistent argument errors replan without identical retries.
  Shared agent instructions distinguish vendor properties, approval and release.
- Reports now show readable per-action scenarios and raw records: observations,
  selection reasons, verdicts, retry/replan instructions, next actions and offline
  corruption differences. No report-generation model calls or invented reasoning.
  Outcome/diagnostic labels and denominators are clearer; true tool errors are separate.
- New headers retain task snapshots, dataset/source hashes, resolved settings and
  local model identity. Historical oracle verdicts are not re-evaluated when rendering.
- Validation: 387 offline tests passed. New clean run
  `85d027114e304d58b6165fcaa551016c` and faulted run
  `dc07f0703a9d4805ab481c482f8c99d0`: 20 episodes each, A/B/C/D each pass 4/5
  in both conditions; clean verifier calls 0/45/14/15, faulted 0/71/19/27.
  All 40 trajectories and oracle diffs replay from recorded task snapshots;
  zero provider/verifier-format errors. T18 fails under every policy, including clean.
- Combined review: `output/qwen_validation_v2_review/index.html`, with audit JSON.
  The only source fingerprint difference across batches is llm.py input validation
  rejecting non-mapping options; actual resolved settings, prompts and graph match.
- Remaining: T18 vendor/evidence tracking is unreliable. Faulted T18/B reports five
  near-context calls at 8192 capacity. Review these before a full baseline; one-seed
  validation cannot establish policy superiority. Changes remain uncommitted on main.

### Local Qwen pilot — 2026-11-20

- Shivam requested a local Qwen run before deciding where to commit the changes.
  Added `ollama` alongside all existing providers on the current `main` checkout;
  changes remain uncommitted. No branch was created and nothing was pushed.
- `experiments/configs/phase8_ollama_pilot.json` matches the Gemini pilot grid:
  T01/T11, A–D, seed 7, fault rate 0.25, max 30 actions, model `qwen3:8b`.
  Agent and tool-free JSON verifier use separate local clients. Thinking is disabled.
- Run `49593c0bab404216bed50ace7fbb3113`: all eight episodes completed with oracle
  PASS; zero provider/verifier errors. A/B/C/D verifier calls: 0/24/8/8.
  T01/B ended with `gave_up` despite an oracle-passing final state; inspect its trace.
- Raw JSONL, summary, paired comparisons and dashboard are under
  `output/experiments/49593c0bab404216bed50ace7fbb3113/`; `output/dashboard.html`
  includes this run. These are generated local outputs, not files to commit.
- Runtime: RTX 4060 Laptop, Qwen Q4_K_M digest `500a1f067a9f`, 4,096-token context.
  This is a two-task feasibility pilot, not a full baseline or reliability conclusion.
- Validation in `costaware_env`: 355 tests passed; `git diff --check` passed.
  Next: review the pilot and context needs, then decide the branch/commit destination
  before freezing or running a larger baseline. Groq and Gemini configs remain available.
- Audit follow-up (2026-11-20): all eight trajectories replay identically, oracle
  results reproduce, policy decisions and independently counted confusion metrics
  match the saved reports. All 40 modified-final-state negative controls are rejected;
  355 tests pass again. Local audit artifacts are under `output/`.
  False-positive labels measure absence of injected corruption, not necessarily
  unjustified suspicion (tool errors/history conflicts can be counted).
  T01/B's final prompt approaches the 4096-token context limit; context-related
  loss is not established by the saved logs. Do not infer verifier misses are due
  to context: their prompts were well below that limit.
- Expanded Qwen review (2026-11-20), run `aad413e9cc96469fb300c1c5bbb10bbb`:
  T05/T14/T18 under A–D, same seed 7 and settings, 12 finished episodes.
  Combined with T01/T11: A 4/5, B 3/5, C 4/5, D 4/5 oracle passes;
  verifier calls 0/53/23/27. All T18 policies fail; T14/B also fails.
  No provider/verifier errors; real tool errors and agent mistakes are recorded.
- Combined audit/dashboard: `output/qwen_collective_review/`. All 20 trajectories
  and oracle diffs reproduce, five clean reference solutions pass, 63 altered
  successful final states are rejected. 355 tests pass. No model prompt, policy,
  recovery or metric behavior was changed during this review.
- Findings: T14/B stops with an APPROVED rather than RELEASED order. T18/A selects
  an unapproved vendor despite clean evidence; B gets stuck on an invented vendor ID;
  C/D retain the old order and create an invalid replacement. D's corrupted status
  observations also provoke a failed cancellation attempt. These are not all caused
  by injected faults. Context pressure affects longer B/C/D trajectories; exact
  content loss is not established by the logs. Review verifier semantics, metric
  interpretation, persistent-error retries and runtime metadata before a baseline.
- Suspended-vendor controls (2026-11-20): 12 deterministic graph checks on T08
  confirm warning ignored -> suspended-vendor order -> oracle FAIL; warning followed
  under B/C/D -> valid-vendor order -> PASS; selected but verifier misses -> FAIL.
  These use test stand-ins, not Qwen performance results. Artifacts:
  `output/suspended_vendor_controls/summary.json`.
- Acceptance-rule finding: cancel a bad T08 draft, create a valid replacement,
  approve/release it -> all other oracle checks pass, but `max_new_orders=1` fails
  because cancelled orders still count as created. With cap 2 the same state passes.
  The actual task was not changed. Review whether bounded corrective replacements
  should be permitted before interpreting recovery performance; preserve active
  duplicate prevention. Details: `output/suspended_vendor_controls/recovery_limit.json`.

Review the local validation changes and readable T18 traces, decide the branch/commit
destination, and resolve the context/evidence limitations before freezing a larger
Phase 8 baseline. See `docs/decisions.md` for the pending team-review decisions.

## Phases after that

8 first real experiment · 9 scale the environment · 10 ablations · 11–12 τ-bench (optional) · 13 analysis and paper.


## Phase 8 baseline completed on 2026-11-23

- Done by Shivam. Original qualified supplier rules, Qwen3 8B, all 20 tasks,
  policies A–D, fault seeds 7/12/23, fault rate 0.25. Run d57331709a6f43088a2b58faf01093ab.
- All 240 outcomes present. Passes A 32/60, B 36/60, C 36/60, D 37/60.
  Verifier calls 0/648/245/321. D–B success difference +1.7 percentage points,
  task-cluster 95% interval −3.3 to +8.3. These results leave reliability ranking open.
- Independent audit replayed 2,473 tool events and matched oracle, router and
  workload counters. All 20 reference/negative/empty controls behave as expected.
  Full offline suite 450 passed. Zero verifier errors and agent context warnings.
- One baseline timeout, T13/D/7, coincided with Modern Standby. Kept in the
  primary denominator. Separate diagnostic repeat e1fd3d57c5574d50a910f76f3a95c9b9
  passed in 31.6 seconds. Timing sensitivity removes the same block for all policies.
- Thirty of 32 overlapping pilot cases agreed. Fixed model settings do not
  guarantee identical generations. No pilot outcomes pooled into the baseline.
- experiments/audit_phase8.py rebuilds intervals, frontiers, episode index and
  chronological evidence. Run folder contains freeze.json, baseline_source.zip,
  audit.json, episode_review.md, phase8_report.md and dashboard.html.
- Editable manuscript docs/costAware_Research_Report.docx
  records setup, metrics, outcomes, failures, uncertainty and references.
  All text/tables/chart are editable and black. Local electricity/ownership
  costs are unmeasured. Mean-budget envelopes compare whole policies.
- Next is Phase 9 planning for declared task/model expansion. Keep this baseline
  frozen and review failures and repeat variability before selecting that grid.
  Changes remain uncommitted on main. Shivam decides branch/commit destination.

## Continuing research report revised on 2026-11-23

Renamed the manuscript to costAware_Research_Report.docx. Expanded the hypothesis, focused literature review through 23 November 2026, distinctions from prior work, and interpretation of workload savings versus unresolved reliability and periodic-policy comparisons. All-black native editable content verified. No experiment results changed.


## Phase 8 baseline finalized with full replication on 2026-11-23

- Shared release prepared in results/phase8_qwen_baseline with a README,
  standalone dashboard, summaries, comparison JSON and verified frozen ZIP.
  Local output scratch files are outside this shared release.

- Done by Shivam. Full 20-task × A–D × three-fault-seed replication:
  fbe4b0bd3309497da33ee617c1fe2983. Source/model/task/config identities match
  initial d57331709a6f43088a2b58faf01093ab. No generation tuning during collection.
- A/B/C/D passes 33/37/36/38 of 60. Verifier calls 0/642/241/322.
  D saves 49.8% calls vs B. D–B success delta +1.7 percentage points with
  task-cluster 95% interval 0.0 to 5.0. No declared noninferiority margin.
- All 240 outcomes present, 2,464 executed calls replay exactly, oracle/router/
  counters agree, controls pass. No runtime/verifier errors or agent context warnings.
  Offline suite 450 passed. Results unchanged by document updates.
- 235/240 outcomes agree with initial collection. Four become passes (including
  T13/D/7 standby timeout), one T17/C/12 becomes fail for unfinished approval/release.
  Both complete cohorts retained. Same fixed settings do not ensure identical model actions.
- Revised docs/costAware_Research_Report.docx generalizes the problem statement,
  distinguishes procurement as the tested domain, maps H1–H4 to evidence,
  records the 17th tool and safe recovery distinction, and updates every main table.
  Original case studies are explicitly labeled with the initial run identity.
- Baseline evidence and frozen report under the replication folder. The verified
  costAware_frozen_baseline_<run>.zip bundle contains both cohorts, source archives,
  manifests, raw logs, audits, comparison rows and editable report.
- Next per original plan: Phase 9 expands native tasks/trials/models, optional
  fault-rate sweep. Recommend full matched clean control and held-out task design.
  Phase 10 ablates D triggers and tests matched-budget random selection.
  Phases 11–12 optional external benchmark pilot/comparison; Phase 13 final
  statistics, failure taxonomy and clean-machine reproduction.
- Source changes remain uncommitted on main. Shivam decides commit/branch and pushes.


## Report metric explanations and paused development on 2026-11-25

Added only an explanatory metric section to the continuing Word report before the results. Definitions, expanded abbreviations, denominators, worked examples and interpretation limits are editable and black. All existing report body elements and other package parts preserved;23-page render checked.
Llama planning development d38fb1c837ba4f45836ff12685d73e79 paused at user request after 13/16 finalized episodes. Partial collection is not a final comparison. No production prompt or frozen result changed. All local models unloaded and Ollama stopped. Granite alternative configured but not downloaded or tested. No commit or push.


## T18 thinking diagnostic stopped on 2026-11-25

Shivam requested thinking-only T18 with unlimited generation, all four policies, then stopped the work. Context8192, action cap30, fault seed7/rate0.25 retained. A in7964f51811aa45799305aaafb833240c passed:49,739 tokens,308.798 seconds. An interrupted B attempt was retained after an assistant scope misunderstanding; the B/C/D continuation7e4094548cc945a1bf872aef500d51a1 was stopped by the user. This is not a completed four-policy comparison. Partial logs, protocols and source archives retained. All models unloaded and Ollama stopped, with no listener on11434. No new non-thinking run, production setting change, commit or push.


## Phase9 thinking mode development pilot on2026-11-28

Done with Shivam.32 episodes on T03/T05 (straightforward) and T12/T18 (difficult), A-D, thinking on/off for both roles, fault seed7/rate0.25. Equal4096 output allowances, 8192 context,30 actions,600s request timeout. No production-source or task rule changes. Non-thinking passes A/B/C/D2/2/2/2 of4; thinking3/3/3/4. Verifier tokens non-thinking0/38309/13495/18617; thinking0/93314/36788/22598. D saves51.4% verifier tokens versus B without thinking and75.8% with thinking. Thinking D versus non-thinking D increases verifier tokens21.4%, total tokens18.7%, elapsed time11.1x while improving success2/4 to4/4. T12 thinking negotiates and passes under all policies; T18 thinking D alone passes, while A stops without replacement and B/C leave duplicates. This is selected single-seed development evidence, not held-out or statistically conclusive.
All32 episodes audited,237 calls replay and367 model requests accounted for. Zero runtime/verifier errors, generation-length stops or context warnings. Report, CSV, full trajectories, protocols/source and verified ZIP under output/thinking_pilot_8e97b81e10804d4b8efe8ce4d881ac16; ZIP SHA256 4a837b52ede9e7f52de1c18ae580c2ca220bac4ac3919f0526b35d70f701ebeb. Local dashboards refreshed; frozen baseline and Word report unchanged. Models unloaded and Ollama stopped. Next evaluate role-specific thinking, then repetitions/held-out tasks. No commit or push.

## Role-specific thinking comparison designed on 2026-11-28

Design only, requested by Shivam. Add agent-only and verifier-only thinking on T03/T05/T12/T18 under B/C/D,24 new episodes, preserving the earlier equal4096 allowances and other settings. Existing both-off/both-on conditions are development controls subject to source/model/task identity checks and collection-time disclosure. A has no verifier and only two distinct agent conditions, already collected. Primary screening question is whether agent-only thinking retains D's four observed passes with lower verifier and total tokens than both-on. Compare D/B and retain C in each condition; report every failure, role-specific usage, runtime and execution limit. This is not statistical equivalence evidence. Repeat with fresh controls, more seeds and held-out tasks before adopting a setting. Protocol in output/role_thinking_design.json. No inference, source implementation, commit or push for this design; main and origin/main match125182c after fetch.


## Role-specific thinking tests completed on2026-11-28

Done with Shivam.24 new episodes completed under the approved design, combining with32 old controls for56 unique cases. Agent-only B/C/D pass4/3/3 of4; verifier-only2/2/2. Agent-only D T18 ends in a terminal TruncatedResponse after two capped agent responses; the retained-success screen is not met. Agent-only verifier tokens B/C/D32168/16437/11484; verifier-only105373/27595/27282. D saves64.3% versus B verifier tokens in agent-only mode, but3/4 versus4/4 success prevents an equivalence claim. Agent-only B passed4/4 using123756 total tokens versus prior both-on B3/4 and228751. All56 re-audited;310 new model requests,one terminal agent error,four verifier errors,seven generation-limit stops,one context warning. Four offline role/identity checks passed. Role settings stored explicitly in every header and request log. Isolated diagnostic runner only; no production prompt, task, simulator or oracle change. Evidence and verified ZIP output/role_thinking_3e3d2bea30d0480287435219d698925a, finalSHA in bundle_manifest.json. Inspect T18 and generation-budget effects before a separately declared follow-up; selected single-seed evidence requires fresh controls, repetitions and held-out tasks. Word report and frozen results unchanged. Models unloaded, Ollama stopped. No branch, commit or push.


## Fresh budget follow-up completed on2026-11-28

With Shivam,12 selected development episodes tested T12/D and T18/B,D, agent-only/both-on thinking at4096/6144 agent caps. Context12288 and verifier cap4096 fixed across fresh conditions; other seed/fault/action settings retained. T12 agent-only passes both caps,both-on passes4096 and fails6144 for budget/price. T18 both-on B passes both caps; all other T18 combinations fail,including D in both modes/caps. All six T18 failures leave duplicates;three also violate vendor standing. No truncation/error/context warning reproduced:261 requests,156 tool calls replay, max agent generation2431. Thus no evidence that6144 was needed in these fresh conditions, and increased context is not a separately isolated fix for the earlier8192-context error. Recorded trace shows verifier warning on corrupt quantity0 receipt, then agent creates another order before checking write effects and leaves duplicates. Detection and recovery differ. Two offline budget-setting checks passed. Source/model/task identities and per-role budgets verified. Full report/CSV/trajectories/protocol/source and verified ZIP at output/budget_followup_d7fbaf7337fc46f4b03b99a9fe84e6ab; finalSHA in bundle_manifest.json. Frozen results and Word report unchanged. Qwen unloaded,Ollama stopped. Discuss distinct thinking/non-thinking conditions and verify two model candidates before further comparisons. No new checkpoint,branch,commit or push.


## Fixed model/mode protocol v1 and full collection started2026-11-28

Shivam approved all checks and fresh matched non-thinking/thinking Qwen baselines. Protocol experiments/protocols/model_comparison_v1.json frozen before inference. Both modes use8192 context,4096 generated tokens per agent/verifier request,30 actions, model seed7,temp0,600s request timeout. T01-T20,A-D,fault seeds7/12/23,rate0.25. Each mode240 planned episodes;480 total. Preserve failures/errors and do not tune. Production prompts,task rules,policies,recovery and oracle unchanged. 460 offline tests passed.548 saved episodes audited;545 captured-input replays, 280 delivered replanning messages,zero delivery mismatches or detected hidden-state leaks. Nine warnings followed by another creation;model recovery decisions remain outcomes. Durable per-episode collector and frozen source/config hashes added; first completed outcomes cannot be replaced by retries. Active study output/qwen_mode_baselines_v1_2bf05dc9e50d459d90ee780a0bc30342. Check live status.json. Collections are not yet complete. Run IDs {"nonthinking": "ce653999e8b44536b782ab391943e688", "thinking": "bdf7b8cb0d0f4f8e893f6b2285a4f9e9"}. Next finish both collections, run full audit/comparison and publish immutable result bundle. Existing Phase8 release and Word report preserved. No branch,commit or push.


## Non-thinking cohort audited on 2026-11-29

Run ce653999e8b44536b782ab391943e688 completed all240 episodes. Offline audit replayed2471 tool events and passed20 reference controls plus negative/empty controls. A/B/C/D passed33/37/36/38 of60; verifier calls0/643/245/323; verifier tokens0/902223/317272/488715. Zero runtime/verifier errors. Thinking bdf7b8cb0d0f4f8e893f6b2285a4f9e9 remains running; consult study/status.json. Do not mark the480-case study complete. Frozen production/source/protocol unchanged; originalPhase8 and Word report preserved. No commit or push.


## Active collection checked on2026-11-29

Thinking has 67/240 completed outcomes at this checkpoint. All frozen hashes match; collector session90523 and automatic finalizer32539 are active. Partial telemetry: 5 generation-limit stops; 1 logged verifier error(s); no terminal episode error yet. Capped verifier JSON remains unresolved and prompts replanning. These are incomplete-cohort observations, not final comparisons. Settings unchanged; no new inference worker,commit or push. Consult live status rather than this static count.


## User-requested cooling pause on2026-11-29

Shivam requested a pause because the laptop was heated and needed rest. Stopped collector and finalizer,unloaded Qwen and stopped Ollama;verified zero loaded models,processes and11434 listeners. Non-thinking240/240 complete and audited;thinking70/240 complete. Interrupted episode0071,T06/C/seed23, raw attempt retained. Study status is paused;administrative pause ledger saved. Resume only when requested using collector --resume;completed outcomes must not be replaced. Frozen settings unchanged. Automatic finalizer must be restarted with the new server PID or use manual analysis after collection. No commit or push.


## Frozen thinking collection resumed on2026-11-29

Shivam explicitly requested resume after cooling pause. All frozen hashes and checkpoint digest verified. Idle Ollama app/server could not see models; restarted with D:/Ollama/models,server20508,single model/request. Collector session43592 resumes episode0071,T06/C/seed23 as attempt0002;original partial attempt and all70 completed thinking outcomes retained. Non-thinking240/240 is already complete and skipped. Automatic finalizer89392 restarted with new server PID;full audit,packaging and shutdown pending collection. Administrative pause/resume/continuation ledgers retained;no protocol retuning,branch,commit or push.


## Second user-requested collection pause on2026-11-29

Stopped collector and finalizer,unloaded Qwen and stopped Ollama;verified zero loaded models,processes and listeners11434. Non-thinking240/240 complete and audited;thinking134/240 completed. Interrupted episode-0135, T12/C/seed7,attempt1,raw evidence retained. Study status paused and administrative pause recorded. Resume only on request;preserve completed outcomes and disclose partial-attempt costs. Frozen settings unchanged;no commit or push.


## Second frozen thinking resume on2026-11-29

User requested continuing.All frozen hashes and Qwen digest verified;no existing worker/server before restart. Server18812 uses D:/Ollama/models,single model/request.Collector91923 resumed episode-0135, T12/C/seed7,attempt2,preserving old raw attempt and 134 completed thinking outcomes.Non-thinking 240/240 remains complete and skipped.Finalizer40047 targets new server for audit,packaging,shutdown after full collection.No protocol changes,commit or push.


## IBM Granite candidate downloaded on2026-11-29

User approved downloading ibm/granite3.3:8b. Ollama pull completed successfully;manifest digest 840c9066413c33c17057926ca491bbc82b1c4072341940ede658f76ea3b54198 and 5 referenced blob sizes verified under D:/Ollama/models. Native metadata saved without loading Granite;Qwen remains the only loaded inference checkpoint. Frozen hashes unchanged. Download overlapped the active Qwen thinking run;coactivity recorded in study/concurrent_activity.jsonl for latency interpretation. Tool/JSON/thinking compatibility is still pending;this is a downloaded candidate,not a completed comparison. Publisher tag ibm/granite3.3:8b differs from older draft granite3.3:8b config;do not use that draft configuration as the frozen comparison profile. No commit or push.


## User-requested collection pause on2026-11-30

Stopped collector and finalizer,unloaded Qwen and stopped Ollama;verified zero loaded models,processes and listeners11434. Non-thinking240/240 complete and audited;thinking197/240 completed. Interrupted episode-0198, T17/B/seed12,attempt1,raw evidence retained. Study status paused and administrative pause recorded. Resume only on request;preserve completed outcomes and disclose partial-attempt costs. Frozen settings unchanged;no commit or push.


## Frozen thinking resume on2026-11-30

User requested continuing.All frozen hashes and Qwen digest verified;no existing worker/server before restart. Server15200 uses D:/Ollama/models,single model/request.Collector50252 resumed episode-0198, T17/B/seed12,attempt2,preserving old raw attempt and 197 completed thinking outcomes.Non-thinking 240/240 remains complete and skipped.Finalizer66173 targets new server for audit,packaging,shutdown after full collection.No protocol changes,commit or push.


## Fresh frozen Qwen mode baselines completed on2026-11-30

Done with Shivam.All480 planned episodes complete and audited under model_comparison_v1;no generation/protocol tuning.Nonthinking run ce653999e8b44536b782ab391943e688 passes A/B/C/D33/37/36/38 of60;thinking bdf7b8cb0d0f4f8e893f6b2285a4f9e9 passes43/53/42/51 of60.Verifier tokens nonthinking0/902223/317272/488715;thinking0/1433175/471706/582857.D saves 45.8% and59.3% versus B respectively,with thinking D51/60 versus B53/60;no equivalence claim.Paired thinking-minus-off D success+21.7pp [8.3,38.3] task-cluster95% interval.All4737 tool events replayed;20 reference controls per mode and negative/empty controls pass.Zero terminal episode errors.Thinking19 length stops,9 near-context requests,6 verifier errors(B5,C1) retained.Nonthinking has zero for these.Administrative partials0071/0135/0198 retained;download/inference coactivity recorded for latency interpretation.Shared release results/qwen_mode_baselines_v1 contains dashboards,per-episode evidence,comparison report and full frozen ZIP SHA256 7d687f51e827dfc66b3eb3832a6ba8bf063221d4533490dc63ce89500b37eaa2.All release checksums verified.Windows initially denied final shutdown;permissioned rerun unloaded/stopped Ollama and verified no listener.OriginalPhase8 release and Word report unchanged.No commit/push.Next review findings and run Granite tool/JSON/thinking compatibility before any new full comparison;other models and held-out work mean Phase9 overall remains incomplete.


## Granite readiness did not pass on2026-11-30

IBM ibm/granite3.3:8b tested through unchanged frozen adapter/prompts. Verifier JSON passed;agent returned plain text instead of structured calls;actual agent/verifier thinking switch not verified. Ordinary-chat thinking control worked. Four clean T01 cases(A/B,both modes) failed with zero executed tools and no_tool_call. Native default-template control emitted structured calls but multiple premature actions and missing confidence;not a passing production workflow. No full Granite baseline launched and no template/parser workaround applied. Evidence results/granite_compatibility with source,raw probes,workflow logs and verified ZIP. Shivam chose Nemotron3Nano4B under unchanged protocol;download and compatibility checks next. Original Qwen baseline intact. No commit or push.


## Nemotron ready for fixed comparison on2026-11-30

Shivam selected nemotron-3-nano:4b after Granite readiness failure. Downloaded and verified in D:/Ollama/models,digest d94b6dfae26d340fd16599d8cd5301945bb42b6bd7a7c70f2078559562f60cbe. Tools,finish,verifier JSON and actual role-specific thinking switch passed under frozen prompts/adapter. Four clean T01 probes:nonthinking A/B fail with DRAFT orders;thinking A fails after6 tools and B passes. These are performance outcomes,not retuned or pooled into baseline. Full480-case collection authorized;Qwen resources/tasks/policies/seeds/source retained, only model IDs/native metadata substituted. New comparison code passed cluster-dependence,invalid-grid and identical-data end-to-end checks. Analysis plan recorded before candidate baseline inference in output/nemotron_collection_preflight.json. No commit/push.


## nemotron-3-nano:4b collection running on2026-11-30

Saved counts nonthinking240/240,thinking28/240;case {"episode_id": "episode-0029", "task_id": "T03", "trial": 2, "seed": 12, "policy": "A"},attempt1.Study qwen_mode_baselines_v1_e1e339f4ccb749d486a1a33b7e934d2a. Collector99986,finalizer17795,server14652 for active sessions;paused workers/server are stopped.Preserve completed outcomes and partial attempts.No frozen settings/source changes,commit or push.


## Nemotron non-thinking cohort audited on2026-11-30

All240 episodes completed.A/B/C/D0/0/0/0 passes of60;A has3 runtime HTTP500 errors,B/C/D zero. All2478 logged tool events replay;20 reference controls and negative/empty controls pass.632 invalid calls observed, including invented tool names and whitespace-contaminated quote IDs. No multi-call agent responses observed.Three A/T11 HTTP500 cases have contemporaneous Ollama XML tool-parser failures;cost/quality implications remain distinct from task failures.No confirmed new simulator/oracle defect established and no protocol tuning applied. Detailed diagnostics saved in candidate study/nonthinking_failure_diagnostics.json. Thinking collection continues;do not report a completed comparison yet.


## nemotron-3-nano:4b collection running on2026-11-30

Saved counts nonthinking240/240,thinking34/240;case {"episode_id": "episode-0035", "task_id": "T03", "trial": 3, "seed": 23, "policy": "C"},attempt1.Study qwen_mode_baselines_v1_e1e339f4ccb749d486a1a33b7e934d2a. Collector99986,finalizer17795,server14652 for active sessions;paused workers/server are stopped.Preserve completed outcomes and partial attempts.No frozen settings/source changes,commit or push.


## Phase9 fixed native comparison verified for publication on2026-11-30

Done by Shivam.Model-comparison grid complete:Qwen480 plusNemotron480 outcomes,all audits and release checksums verified.Nemotron thinking A/B/C/D9/14/10/12 of60;nonthinking all0.Nemotron has27 terminal errors across modes and7 thinking verifier errors,retained. Shared index results/phase9/README.md links both frozen releases,cross-model comparison and Granite exclusion evidence. Existing originalPhase8 release intact. No held-out evaluation or new full matched clean controls claimed. 475 offline tests passed before publication,including the separate Phase10 harness smoke tests. Supplemental planned D-versus-B/C estimates and all model/mode results are indexed in results/phase9/claim_support.md;no equivalence claim is supported.Shivam requested branch shivam/phase9 and then Phase10;branch created from currentmain125182c carrying existing edits.No commit or push yet.


## Balanced Phase10 pilot started on2026-11-30

Shivam requested equal easy/difficult coverage in thinking and nonthinking for a quicker general idea instead of the full grid. Fixed before collection:the same T03/T05 and T16/T18 in both modes,seed7,five variants(D,minus risk,minus schema,minus confidence,and expected-rate-matched random),40 episodes total. Nonthinking runs first,then thinking;one Qwen request/model at a time. Existing protocol budgets,prompts,task data,verifier,recovery and oracle unchanged. Both roles change mode together. Full475-test offline suite passed,including scripted collection/audit and resume preservation. Source/config hashes guard real collection. This is an exploratory development pilot,not a full300-case ablation or held-out validation. Random matching concerns expected original-action selection rate,not exact token costs. Results and complete per-episode evidence will be published only after replay audits. Consult output/phase10_balanced_path.txt and child status files for live progress. Phase9 publication remains separate;no push performed.


## Scoped Phases10-12 completed on2026-12-01

Done by Shivam.Phase10's40-episode exploratory development pilot is audited and interpreted in results/phase10_review_v1/review.md. The two improved no-schema cases reflect differing agent recovery histories;the schema repair itself was correct. Confidence never activates in full-D pilot traces,so its contribution is not established. Full300-case-per-mode ablations remain unexecuted. No frozen native prompt,task,selector,recovery or oracle was retuned.

Phase11 pins official tau2-bench v2.0.0,commit989d3285ae669e49503324bdb9981bf14fccedeb. Current costaware_env remains Python3.11.15. Shivam authorized a separate clone:costaware_tau312_env,Python3.12.14,with all62 native package versions preserved,18 ABI wheels repaired at the same versions,and48 benchmark/dependency additions. Commands in that runtime use python -s;user-site packages are excluded. Dependency check and official reference/empty-trajectory controls pass. Setup provenance is in results/phase11_tau_retail_v1/environment_setup.json.

The four external episodes use base retail tasks33/34,one seed,local Qwen nonthinking,verificationOFF/ON. These are the two tasks scored only on DB state,selected before inference;not the50-task text-v1 leaderboard frame. All three model roles run sequentially. External ON adds an observation-only verifier with replanning concerns,no automatic tool retry;it is not frozen native D. No native faults or LLM reward judge are used. A startup adapter assumption about absent retail user tools failed before inference;the official user builder fixed it,and the record is retained separately. No completed model outcome was replaced.

All four cases reach the30-step interaction limit and have official reward0. OFF0/2,ON0/2. Strict replay finds the expected database state in34/ON only;its nonterminating farewell exchange still makes official reward0. The other three states fail. OFF uses150436 agent tokens and15623 user tokens;ON uses160491 agent,46231 verifier and17569 user tokens. No runtime/verifier errors or generation/context warnings in this external collection. Local user fabrication of order IDs/purchase details,agent mistakes and14 concerns in14 verifier calls constrain interpretation. Do not claim external reliability gains or assign every failure to the policy.

Shared external release results/phase11_tau_retail_v1 includes full source/data/inputs/traces/usage/verdicts in a frozen ZIP,reference/negative controls and strict replay. Live study output/phase11_tau_pilot_18ed3b9e3baa478bb36a4bde10e8e6ea is complete. Models unloaded/server stopped. Phase12 results/phase12_native_external_v1/comparison.md keeps native and external outcome/cost tables separate,including the extra user-simulator cost and termination-versus-state distinction. No pooled score,equivalence or generalization claim.

Final checks:478 offline tests passed;134 release-file hashes and original62 package versions verified. Working branch shivam/phase12;all work remains uncommitted at base125182c,with earlier Phase9 files staged separately. Branches shivam/phase9,shivam/phase10 andshivam/phase11 also exist but no new commits were made. No push or PR. Required precommit understanding check remains pending;do not commit before it is resolved. Stopped at Phase12 as requested.Phase13 final statistics,clean-machine reproduction and manuscript revision were not started;the existing Word report has not been updated with these new results.

Publication packaging:the115MB external archive is shared as two sub100MB parts with archive_parts.json and experiments/restore_external_archive.py. Reassembly reproduced the original archive hash exactly;the full original is retained locally. All134 current release-file hashes plus the originalPhase8 six hashes verify. No experiment outcomes changed.

## Final research audit and editable chapter, 2026-12-01

Shivam subsequently extended the scope through Phase 13 and requested a concluding
IEEE-style book chapter. The final working branch is `shivam/final-complete`,
still at base `125182c` with the authorized changes uncommitted. No push or PR was
performed. The earlier Phase 12 stopping note describes the prior scope.

`docs/costAware_Book_Chapter.docx` is a 27-page editable manuscript with 20 research
comparisons, 46 references, 12 native Word tables and five native charts with
embedded workbooks. All typography and charts use black. The manuscript explains
the general problem, synthetic data, all tasks, tools, faults, policies, recovery,
oracle, hardware, models, budgets, metric denominators, results and limitations.
Three review passes and a final every-page inspection were completed. Its author
and affiliation lines remain editable blanks pending the team's details.

The Phase 13 release adds all 960 native cases' nonexclusive failure categories,
claim-to-evidence links, task/hardware inventories, coverage audit, reproduction
guide, requirements and checksums. Qwen thinking D's 51/60 versus B's 53/60 and
59.3% verifier-token saving support a scoped tradeoff, not equal reliability.
All adverse model outcomes, verifier errors and external zero rewards remain.

A newly installed Python 3.11.15 environment, rather than a clone, exercised an
isolated 118-file source copy. Its source-only suite passed 476 tests; two
historical-release packaging tests passed in the full 478-test checkout instead.
The new clean and two faulted scripted grids each passed 80/80, with identical
faulted semantic fingerprints and replay checks. This is same-host engineering
reproduction with a reference-action stand-in, not a new model baseline or an
independent-machine experiment. The original clean-machine exit criterion remains
open, alongside held-out tasks, full clean real-model controls and full ablations.

Final checks passed 478 tests (one optional pytest-cache permission warning),
verified 140 prior release hashes including the historical Phase 8 release,
and confirmed all 62 original native package versions remain unchanged. All 46
primary reference links responded successfully. Models remain unloaded and the
Ollama endpoint is stopped. Consult `results/phase13_finalization/README.md` and
`REPRODUCTION.md` for review and rebuilding. Human authors must review claims and
publisher requirements before submission. The reviewed release is prepared on
`shivam/final-complete`; Git history records its local publication commits.
Shivam performs the remote push. No push or PR was performed by the assistant.

### Hypotheses and complete policy comparisons

At Shivam's request, the chapter now states the plan's original H1-H4 in
Section 3.1 and assesses their evidence in Section 11.1. Results and conclusions
explicitly compare D with A, B and C. In Qwen thinking, D's 51/60 versus A's
43/60 costs approximately 28.6% more total tokens; it is not a saving against
no verification. The central B/C tradeoffs remain unchanged. H1's trend and
H4's marginal trigger values remain unresolved; H3 has demonstrated token savings
but no reliability-equivalence result. All original experimental records remain
unchanged. The revised manuscript passed numeric/structural reconciliation and
every page was visually inspected; revision evidence and hashes were refreshed.
