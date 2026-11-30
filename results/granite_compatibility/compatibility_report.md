# Granite 3.3 compatibility assessment

IBM `ibm/granite3.3:8b` was downloaded and checked before a planned fixed-protocol comparison. The installed digest was `840c9066413c33c17057926ca491bbc82b1c4072341940ede658f76ea3b54198`. Production prompts, tools, adapter, policies, recovery, task data and oracle were unchanged from the frozen Qwen study. These are readiness diagnostics, not a 240-case baseline or cross-model policy ranking.

## Observed behaviour

| Check | Non-thinking | Thinking requested |
| --- | --- | --- |
| Ordinary chat native reasoning channel | Absent | Present, 487 characters in the control |
| Agent tool call under frozen system prompt | Plain-text description; no structured call | Plain-text description; no structured call |
| Verifier JSON on complete and incomplete status observations | Valid JSON in both probes | Valid JSON in both probes |
| Agent/verifier reasoning channel under frozen prompts | Absent | Absent; thinking switch not verified |
| Clean T01 with policy A | FAIL, zero executed tools | FAIL, zero executed tools |
| Clean T01 with policy B | FAIL, zero executed tools | FAIL, zero executed tools |

All four actual workflow cases used fault probability zero, seed 7, 8192 context, 4096 generated tokens per role/request, 30 actions and a 600-second timeout. They stopped with `no_tool_call`; the requested final order was absent. This differs from a policy missing an injected fault: the agent did not reach an executable procurement action. There were no injected faults in this pilot.

The default-template control, with only the custom system message removed, produced structured vendor-status and finish calls. It emitted both before observing the status and omitted the required confidence argument, so this is evidence that native tool syntax can be parsed, not evidence that the production action protocol passed. Neither default-template tool request exposed a reasoning channel, even with thinking requested.

The downloaded native template builds its default tool and reasoning instructions inside branches that depend on whether a user system message and tools are present. Our existing system prompts replace that default message. This template structure is consistent with the observed failure, but the checks do not establish that every Granite deployment or prompt will fail. Verifier JSON alone does not validate agent tooling or thinking-mode comparability.

## Decision and retention

The full 480-episode Granite comparison was not launched because structured agent tooling and thinking mode were not verified in the frozen deployment. No prompt/parser workaround or template edit was applied. A custom Granite deployment would require separate identification and evaluation rather than silently changing this comparison. Shivam chose to try Nemotron 3 Nano 4B under the unchanged protocol instead. Its compatibility remains to be established.

Raw probe requests record public answers, tool calls, token counts and reasoning-channel lengths/hashes without storing reasoning text. Native controls, all four workflow trajectories, original settings and frozen production source are retained. The downloaded Granite checkpoint remains on D:, but it is unloaded. Qwen's completed baseline is unchanged.
