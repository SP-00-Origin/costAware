# Final research audit and reproduction

The revised chapter includes the original H1-H4 hypotheses in Section 3.1,
their evidence assessment in Section 11.1, and explicit D-versus-A/B/C cost and
completion comparisons in the results and conclusion. `hypothesis_assessment.json`
summarizes the distinction between motivating hypotheses and established findings.
This revision changes interpretation and presentation, not recorded outcomes.

The editable manuscript is `docs/costAware_Book_Chapter.docx`. Its source is
`scripts/build_book_chapter.py`, its editable-chart layout is
`scripts/chapter_layout.py`, and `scripts/audit_book_chapter.py` reconciles its
tables, chart caches, citations, black styling and editing permissions.

`failure_taxonomy.json` and `episode_failures.csv` cover all 960 native cases.
Categories are nonexclusive failed requirements, not automatic causal blame.
`evidence_inventory.json` identifies source run IDs and trajectory hashes.
`task_inventory.json` records all 20 tasks. `hardware.json` is a non-identifying
postcollection laptop inventory; its driver version is not asserted for every
historical request.

`scripted_reproduction.zip` contains an isolated source copy and new scripted
outputs. A fresh Python 3.11.15 environment was installed from recorded native
versions rather than cloned. No prior result directories, credentials or model
weights were copied into the source tree. The source-only suite passed 476 tests;
two historical-release packaging tests were excluded there and passed in the full
478-test checkout suite. The clean grid passed 80/80. Two faulted 80-episode grids
had identical semantic fingerprints. Scripted reference trajectories are engineering
controls, not evidence of LLM fault recovery. This was a clean-room check on the
same physical laptop, not independent-hardware repetition of 960 model episodes.

The principal native protocol and frozen artifacts were preserved. Phase 10 is
the authorized 40-case exploratory pilot; its full grid remains unexecuted.
External OFF/ON scores are both 0/2, despite one ON database match at the interaction
limit. No equivalence, broad generalization, monetary saving or energy claim follows.

The chapter includes original native Word charts and accompanying SVG/PDF artwork,
with editable XLSX data and JSON series. No generative image model produced the
figures. The references distinguish prior research, external infrastructure and
the project's measured contribution. Review records and checksums accompany this
release. Source and author responsibility still require human review before submission.
