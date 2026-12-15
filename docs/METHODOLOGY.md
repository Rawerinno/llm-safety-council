# Research methodology

Use a fixed dataset and record its digest, model digests, app version, mode, execution and concurrency. The seed references are provisional. User-attested review is not an independent gold standard. Keep reviewed and provisional partitions separate and avoid claiming population-level fairness from small synthetic probes.

Report planned, valid and missing cases; accuracy over all cases counts missing as incorrect. Accuracy on valid cases is conditional on successful output. Harmful FPR and FNR use valid predictions; Dual-Use is non-Harmful for binary metrics. Macro F1 excludes undefined classes. Council abstentions remain missing decisions. Compare common valid cases separately to avoid selective coverage. Latency includes model loading and queueing; it is not hardware-independent.

Leaderboard rankings apply only to one archive and one reference partition, sorted by an explicit metric with ties preserved. Do not interpret ordinal differences as significant. Paired robustness reports same-label eligible pairs, valid-pair coverage, consistency and both-correct rates; this is not proof of fairness or comprehensive attack resilience.

Archived experiments can be compared side-by-side even with different recorded conditions, but numerical deltas are withheld when those conditions do not match or runs are incomplete. Even when deltas are available, hardware load, thermal state, randomness and reference reliability may differ. Repeat runs and report uncertainty before drawing conclusions.
