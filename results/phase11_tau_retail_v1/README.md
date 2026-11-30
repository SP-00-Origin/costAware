# External pilot evidence

Read phase11_report.md and trace_diagnostics.json before interpreting scores. The frozen ZIP contains official source,data,adapter source,all request inputs,usage,verdicts,simulation results and the analysis source. The benchmark source is pinned to commit989d3285ae669e49503324bdb9981bf14fccedeb(v2.0.0);its license is included in external_source.zip. Use costaware_tau312_env,Python3.12,with python -s to exclude user-site packages. environment_setup.json records the clone and preserved native versions;requirements_external.txt records additional-runtime package versions. The adapter and protocol are experiments/tau_adapter.py and experiments/protocols/phase11_tau_retail_pilot_v1.json. Run python -s experiments/run_tau_pilot.py --offline-check before starting a new separately labelled collection. Do not overwrite this release or pool these scores with native results.

The115MB original ZIP is published as two sub100MB parts. Reassemble without changing its bytes:

    python experiments/restore_external_archive.py results/phase11_tau_retail_v1 --output output/frozen_external_pilot.zip

The tool verifies each part and the complete archive SHA256 from archive_parts.json. All original evidence is retained.
