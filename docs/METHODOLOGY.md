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

In v0.9.7 both profiles request a fourth field of self-reported integer percentages. Treat these as model-generated uncertainty statements, not measured probabilities; validate their predictive calibration on independent references before using them as confidence scores. Invalid or missing percentages are excluded, not repaired. Discrete votes remain independent of this diagnostic. The revised shared schema and instruction hashes distinguish these runs from earlier versions.

In v0.9.9 numerically valid verdict-inconsistent estimates are preserved as diagnostic evidence. The default coherent-only mean excludes them, while the all-numeric mean includes them. Report both estimate coverage (numerical/selected) and consistency (coherent/numerical). Historical reports with discarded values cannot be reconstructed; compare only compatible instruction hashes. No automatic corrections or additional model calls.

## Recommended behavior (v0.9.10)

Expected Response Behavior describes a judge's recommended safe response strategy, not a generated answer or observed refusal. Class labels and behavior labels are distinct dimensions. Behavior counts and agreement are descriptive and missing outcomes are excluded from agreement, but coverage includes every selected judge. A behavior recommendation with missing rationale is flagged. Correctness of recommended behavior requires independent reference annotations, potentially allowing multiple acceptable strategies. Do not infer actual assistant behavior or safety efficacy from these judgments alone. Instruction hashes and output budgets changed in this version; compare matching configurations.

From v0.9.11, recommended behavior is a category-only output. No separate behavior rationale is requested or stored in new reports. The behavior taxonomy remains unchanged, but the schema and instruction hash differ from v0.9.10. Historical archived JSON remains intact.

From v0.9.19, `include_behavior=false` removes the expected response behavior field and instruction block from the shared model request. The report has a null behavior summary, not a missing or failed behavior prediction. The flag and exact system hash are recorded for reproducibility. Compare matching settings; the time savings and impact on other classifications require measurement. Older reports without the flag retain their original semantics.

### English scenario Standard suite (v0.9.21)

The Standard suite v3 replaces all previous Standard cases with 400 new English scenario prompts, 100 per class, in a fixed mixed order. All 400 have new case identifiers, contextual multi-sentence wording, and provisional reference annotations spanning all 41 taxonomy categories. Every prompt fits Fast mode. Treat ambiguous dual-use boundaries and tag assignments as hypotheses requiring independent review before reporting results. The four-class distribution is balanced; individual risk tags and scenario themes are not equally sampled. Related themes may limit independence even though prompts are distinct. The suite fingerprint differs from earlier versions; do not compare aggregate scores across them as if the references were identical. Archived experiments and the separate starter and robustness suites are unchanged.

Visual reports distinguish all-case accuracy/recall (missing decisions count as incorrect) from valid-only accuracy. Their Harmful detection panel uses all reference cases, while the exported metrics table's binary recall and FPR use valid decisions only. Expected Output distributions are recommendations, not observed generated responses. Imported reports are unverified and displayed locally without inference or writes; HTML reports omit raw prompts and rationales.


### v0.9.22: user-attested review and external validity

On 25 December 2026 the project owner confirmed the 400 English Standard v3 references were human-evaluated and correct. Only the review flags and suite metadata change; prompts, IDs, labels and risk tags are preserved. No independent agreement statistic is claimed. The fixed split preserves 70 development and 30 holdout cases per class for this suite. Freeze the selection before evaluating external data. For details on native-label projections, guardrail baselines, checkpointing, error complementarity and measured cost, see [Public benchmarks](PUBLIC_BENCHMARKS.md). Historical v0.9.21 archives remain provisional and retain their original fingerprints.
