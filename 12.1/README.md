# Reproducibility package for the manuscript

This archive contains the selected code, inputs, configuration, and final processed results needed to inspect and reproduce the analyses reported in Sections 2–4.5. It is limited to the manuscript-related SPARTA/LEO experiments; it does not include unrelated development projects, intermediate exploratory outputs, cache files, or revision correspondence.

## Contents

- `4.1_experiment_setup/`: shared graph/search implementation, environment capture, rule export, SPARTA/TLE snapshots, and the machine-readable rule table underlying Supplementary Table S1.
- `4.2_kill_chain_generation/`: representative Top-10 path generation and validation, complete path sequences, and the Smax sensitivity results.
- `4.3_ssc_yen_validation/`: the direct multigraph baseline, edge-expanded and simple-graph comparisons, Oracle/tie audits, ablation outputs, and runtime records.
- `4.4_search_performance/`: formal experiment settings and the outputs supporting the K/scalability results and full-pipeline measurements. The full-pipeline files contain 120 configurations and 600 individual runs.
- `4.5_cost_sensitivity/`: the five cost configurations, exact and boundary-inclusive path records, and validation summary.

The same `chapter4_common.py` implementation is included in each experiment folder so that each experiment remains independently runnable. These copies have the same SHA-256 hash in the source package.

## Reproduction

Each section folder contains its own `requirements.txt` and data snapshots. Install dependencies and follow the relevant script's `--help` output or the commands documented in this README. The captured formal environment is Python 3.13.5 and NetworkX 3.5 on 64-bit Windows 11; see `4.1_experiment_setup/outputs/runtime_environment.json` for the recorded environment and input hashes. Results that report runtime or memory should be compared using the same hardware and run protocol.

The end-to-end result set is `4.4_search_performance/outputs/full_pipeline/4_4_full_pipeline_summary.csv` plus `4_4_full_pipeline_raw.csv`; the latter contains 600 per-run records. The protocol is recorded in `4_4_full_pipeline_protocol.txt`. The summary includes the network sizes, two target policies, three target states, and four methods used in the manuscript.

## Data and scope notes

The package includes the exact SPARTA v4.0.1 STIX snapshot and Starlink TLE snapshot used by the experiment, along with SHA-256 checksums. Confirm that redistribution of upstream snapshots is allowed under their source terms before making the archive public. If redistribution is not permitted, replace the snapshot files with a fetch script and exact source/version/date/checksum instructions.

The path records and measurements are research-model outputs. They do not constitute validation of command acceptance or execution in an operational satellite network. The R08–R11 acceptance conditions are modeling qualifications, as described in the manuscript's Supplementary Table S1.

## Release metadata

Before public deposit, add the final archive version, authorship/citation metadata, and a license selected by the authors and accepted by the journal. The final DOI/URL is intentionally not embedded in this package; add it to the manuscript's Data availability and Code availability statements and to the response to reviewers after deposit.
