# Reviewer-requested public materials: release scope

| Reviewer request or manuscript evidence | Material in this package | Why it is included |
|---|---|---|
| Public implementation, processed data, experiment configurations | Selected source scripts, shared algorithm module, per-experiment requirements/configuration, final processed CSV outputs | Directly answers the reproducibility request without publishing unrelated projects or exploratory files. |
| Rule construction and conditional transition effects (Major 1) | Machine-readable S1 rule CSV; rule-generation code; main manuscript contains the consolidated S1 and its notes | Allows inspection of the exact curated rules; does not claim operational validation. |
| Complete Top-10 path sequences (Minor 5) | Complete Top-10 path CSV | Lets reviewers inspect every state/technique sequence without adding another appendix table. |
| Ordering, Oracle, direct multigraph baseline, and edge-expanded counts (Major 3–4; Minor 3) | Core source; Oracle outputs; boundary/tie audits; method comparison and edge expansion audit | Supports the algorithmic and semantic comparisons reported in the paper. |
| Ablation and Smax sensitivity (Minor 2 and 4) | Relevant final ablation, toy-case, path-validation, and Smax output files | Supports each reported validation claim. |
| Search runtime variability and scalability (Minor 6; related performance request) | Final K/scalability summaries and run-level records | Gives the data behind reported medians/IQRs. |
| More target objectives/configurations plus end-to-end time and memory (Major 6) | Full-pipeline config/protocol, 120-row summary, and 600-row raw run file | Directly supports Table 6 panels and the reported range of configurations. |
| Search-cost sensitivity (Minor 1) | Five-configuration sensitivity CSV and exact/boundary-inclusive paths | Supports Table 7 and tie-aware interpretation. |

## Excluded

Unrelated project/source code, manuscript drafts, reviewer correspondence, caches/bytecode, duplicate figure exports, exploratory/diagnostic outputs not used in the revised paper, and the obsolete `4_4_full_pipeline_nleo32_anyLEO.csv` export. That last file has values inconsistent with the current 120-configuration summary and must not be uploaded as a result for the current manuscript.

## Before upload

1. Verify that all included output values match the final manuscript and that the included scripts are the source used for the final run.
2. Check permission to redistribute SPARTA and TLE snapshots; if needed, replace them with source/version/checksum retrieval instructions.
3. Choose the archive license and add final authorship/citation metadata.
4. Deposit the archive, then replace the blank repository field in Code availability and cite the same record in Data availability and the response to reviewers.
