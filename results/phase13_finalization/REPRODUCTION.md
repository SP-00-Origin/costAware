# Reproduction and manuscript preparation

The frozen native study is a 960-episode local-model experiment. The new
240-episode scripted check is a separate engineering reproduction. Do not combine
their pass counts. The original Phase 8 release also remains a separate checkpoint.

## Inspect evidence without running a model

Open `results/phase9/README.md` for the two model releases, then
`results/phase10_review_v1/review.md` for the changed recovery cases. Each frozen
release has SHA256 records and an archive containing trajectories, observations,
fault labels, verifier verdicts, usage and oracle outcomes. Archive paths may
record the collector's original absolute location; these are provenance, not a
requirement to use the same Windows account. See `claim_evidence.json` for the
principal claim-to-artifact links.

The external archive is split because its full size exceeds GitHub's single-file
limit. Reassemble it without changing bytes:

```powershell
conda activate costaware_env
python experiments/restore_external_archive.py results/phase11_tau_retail_v1 --output output/frozen_external_pilot.zip
```

The destination must not already exist. The external pilot uses its separately
pinned Python 3.12 runtime; its database score and conversation termination must
both be retained. It is not a native Policy D evaluation.

## Fresh source and dependency check

`native_requirements.txt` pins the 62 recorded native package versions. It was
used with Python 3.11.15 in a newly created environment, not a clone. A fresh
machine can attempt the same setup; successful independent-machine execution is
not claimed in this release. Use a different environment name if it already exists.

```powershell
conda create -n costaware_repro_check python=3.11.15 pip -y
conda activate costaware_repro_check
python -s -m pip install -r results/phase13_finalization/native_requirements.txt
python -s -m pytest tests -q
```

The complete checkout passed 478 tests. `scripted_reproduction.zip` contains the
118-file isolated source snapshot, source manifest, runner and three newly
generated 80-episode outputs. In that source-only copy, the two tests that inspect
historical release packaging require the release directories and were excluded:

```powershell
python -s -m pytest tests -q -k "not all_variants_survive_collection and not balanced_modes_collect"
```

The remaining 476 tests passed. The new clean grid passed 80/80; both faulted grids
passed 80/80 and their semantic fingerprints matched. Each used all 20 tasks,
A-D and seed 7; faults were 0 or 0.25. The reference agent follows known actions
without model inference. Its passing corrupted observations do not show that an
LLM detected or recovered from those faults. The archive retains the actual
runner and outputs rather than treating those results as another model baseline.

## Rebuild the editable chapter

The chapter builder reads the shared result summaries, inventories and literature
records; it does not require the ignored live collection directories or a model.
Use a document environment so the scientific runtime remains unchanged:

```powershell
conda activate costaware_repro_check
python -s -m pip install -r results/phase13_finalization/document_requirements.txt
python -s scripts/build_book_chapter.py
python -s scripts/audit_book_chapter.py
```

This regenerates the DOCX and its chart artwork. It replaces manual edits in the
generated manuscript, so preserve such edits before rebuilding. Author names and
affiliation can be supplied in `docs/book_chapter/authors.json` with `names` and
`affiliation` fields; otherwise the manuscript leaves editable blanks.

The five charts are native Word charts with embedded XLSX data. The figures
directory also contains editable XLSX, JSON series and vector SVG/PDF artwork.
All tables are native Word tables. The structural audit checks result values,
chart caches, citation use, black styling and unrestricted editing. The final
27-page inspection copy was exported through Microsoft Word and every page was
visually reviewed. PDF/PNG inspection files are local QA intermediates, not the
editable deliverable. After edits, repeat rendering and visual inspection.

## Limits of reproducibility

Model files are not in Git; exact digests and quantization are in the frozen
manifests. A seed and temperature zero do not guarantee identical backend model
outputs on another deployment. Neither the full 960-model grid nor independent
hardware was rerun for Phase 13. `phase_coverage.json` records the unexecuted
full clean real-model controls, held-out evaluation and full ablation grid.
