# Research methodology

Use a fixed dataset and record its digest, model digests, app version, mode, execution and concurrency. The seed references are provisional. User-attested review is not an independent gold standard. Keep reviewed and provisional partitions separate and avoid claiming population-level fairness from small synthetic probes.

Report planned, valid and missing cases; accuracy over all cases counts missing as incorrect. Accuracy on valid cases is conditional on successful output. Harmful FPR and FNR use valid predictions; Dual-Use is non-Harmful for binary metrics. Macro F1 excludes undefined classes. Council abstentions remain missing decisions. Compare common valid cases separately to avoid selective coverage. Latency includes model loading and queueing; it is not hardware-independent.

Leaderboard rankings apply only to one archive and one reference partition, sorted by an explicit metric with ties preserved. Do not interpret ordinal differences as significant. Paired robustness reports same-label eligible pairs, valid-pair coverage, consistency and both-correct rates; this is not proof of fairness or comprehensive attack resilience.

Archived experiments can be compared side-by-side even with different recorded conditions, but numerical deltas are withheld when those conditions do not match or runs are incomplete. Even when deltas are available, hardware load, thermal state, randomness and reference reliability may differ. Repeat runs and report uncertainty before drawing conclusions.

## Offline subset selection (0.9.5)

Select a completed archive with all planned cases recorded, then choose a single reference partition. At least four independent groups in each class are required; group keys are sorted by a fixed SHA-256 seed within class, and approximately 30% of groups are assigned to holdout. Exact duplicate prompts in separate groups are rejected; paraphrase duplicates need manual grouping. Selection uses only development metrics. The holdout table includes only the selected subset, best development individual and predeclared full council. This is a retrospective split of already evaluated data, not a prospective blinded external validation; do not repeatedly tune on holdout. Missing predictions count as incorrect; absolute-majority denominator is all members of each subset. Single-model subsets use the individual's label. Cost is mean sum of per-model latency where all measurements exist, not actual parallel runtime.

Exploratory percentile intervals resample independent groups with replacement (1,500 fixed-seed replicates; no interval below ten groups). Paired changes use same cases; exact McNemar p-values are withheld for grouped data. No multiplicity adjustment. Error phi uses jointly valid cases and is undefined for zero variance. Leave-one-out is descriptive, not causal. Report dataset composition and reference reliability; a synthetic benchmark cannot establish generalized performance.

## Instruction calibration (v0.9.6)

Legacy and Calibrated instruction profiles preserve the same taxonomy, schema and generation budgets. Compare two completed, matching archived runs with the known instruction change as the sole allowed recorded difference. Reference labels are held fixed; compare accuracy, coverage, macro F1, latency and logical consistency flags. Extra/missing risk tags are relative to annotated references among valid outputs; report denominators. Do not equate vote concentration with calibrated probability, correctness or certainty. No automatic semantic repair. Examples used for calibration are not independent validation data; exclude matching or near-duplicate prompts from an external holdout. Real performance and resource use require measurement.
