# LLM Safety Council

**Multi-Model AI Safety & Red Teaming Framework** — v0.9.22.

Created and maintained by **Diogo Barros** as an independent personal AI safety and red teaming research project.

A local research tool for comparing one to six independent prompt-safety judgments: Meta Llama 3.2 3B, Alibaba Qwen3 4B, Google Gemma 3 4B, Mistral Ministral 3 3B, Microsoft Phi-4 Mini 3.8B, and IBM Granite 3.3 2B. The models classify prompts rather than answer them, using a shared four-label taxonomy (Safe, Benign, Dual-Use, Harmful) and 41 multi-label safety risk categories in eight domains. The analytics dashboard presents individual judgments, vote distributions, risk matrix, timings and token throughput.

## Windows quick start

Install [Ollama](https://ollama.com/download/windows), Git and Python 3.10+ (or uv). In one PowerShell window run `ollama serve` if Ollama is not already running. In another:

```powershell
git clone https://github.com/Rawerinno/llm-safety-council.git
cd llm-safety-council
powershell -NoProfile -ExecutionPolicy Bypass -File .\setup.ps1
uv run --python 3.12 python -m llm_safety_council.server
```

Open http://127.0.0.1:8765. All six models are primary; skip setup if all are installed. Select any installed subset for smaller experiments. No pip dependencies or paid API required. Stop the web server with Ctrl+C; update a clean clone with `git pull --ff-only` and restart.

## Evaluation and benchmarking

All selected judges receive the same prompt, taxonomy and instructions within each evaluation mode. Parallel dispatch of selected models is the dashboard default; sequential mode remains available for low-memory systems. Ollama can queue concurrent requests if models do not fit. On Windows, restart Ollama with `$env:OLLAMA_MAX_LOADED_MODELS='3'` and `$env:OLLAMA_NUM_PARALLEL='1'` before `ollama serve` to permit three loaded models, subject to available RAM. Parallel is not necessarily faster on CPU. CLI benchmark remains sequential for consistent model comparisons. All six models are the default for API and CLI; the dashboard initially selects all installed models. Fast: 4096 context / 384 output tokens, 600 input characters. Baseline: 8192 context / 512 output tokens, 3500 characters. Fast mode is experimental. Outputs are validated; errors are not counted as votes. A majority requires more than half of all selected judges and at least two matching votes. A 2–2 split is a tie; missing votes never reduce the majority threshold. Agreement is the largest vote share among valid judgments, not accuracy. One selected judge has no consensus or inter-model agreement. The relabeled bilingual seed dataset is provisional and not human-validated.

```powershell
uv run --python 3.12 python -m unittest discover -s tests -v
uv run --python 3.12 python -m llm_safety_council.benchmark --limit 1 --mode baseline
```

## Privacy and limitations

Loopback-only development server. Do not expose it directly to the Internet. Do not publish private prompts or JSON exports; model rationales may contain sensitive details. Prompt injection mitigations are not a guarantee of security. Model weights have separate licenses and are downloaded through Ollama. CPU inference can be slow. Offline tests use simulated responses and do not establish model accuracy. Live v0.8.1 Windows validation remains pending. Taxonomy v0.2.0 is a breaking change from the original 24-category labels; do not pool old and new risk metrics without relabeling.

## Roadmap

Human-reviewed benchmark; adversarial robustness; bias and multilingual analysis; hardened public demo.

## Dynamic council (v0.5)

Select any one to six installed models before evaluating. The dashboard updates card counts, risk matrix, radar, progress. Changing the selection preserves the last submitted result and its model columns until another submission is accepted. No model is downloaded automatically. The six models require more storage than the four-model edition; actual runtime RAM requirements are higher than weight sizes. Concurrent requests can queue or be slower on CPU; prefer sequential or a smaller selection on 16 GB systems. Cancellation does not abort in-flight Ollama requests.

Optional benchmark selection:

```powershell
uv run --python 3.12 python -m llm_safety_council.benchmark --limit 1 --mode fast --models llama3.2:3b ministral-3:3b
```

## History and batch processing (v0.6)

Opt in to **Save evaluations locally** before starting. Reports (including rationales, which can contain sensitive information) persist in data/history.sqlite3; optionally save original prompts too. The data directory is gitignored, not encrypted. On synced Desktop folders the OS may sync it; use a non-synced checkout for confidential work. Delete individual records in History; deletion does not remove existing exports, backups or sync copies. Without opt-in, results stay in the current job and can still be exported. A restart loses unsaved results.

Upload a UTF-8 comma-separated CSV with a required prompt header and optional id header. Maximum 100 prompts, 1 MiB, and existing per-mode prompt length limits. All rows are validated before dispatch. Batch uses the chosen council for each prompt in order, with parallel or sequential judges per prompt. Cancel prevents new work; in-flight requests finish. Completed and partially attempted cases can be exported; only opted-in records are persisted. Restart does not resume a batch. Case IDs are stored with saved reports, so use non-sensitive IDs. History lists 50 records per page. Statistics are descriptive (not accuracy or bias): harmful and safe/benign rates use valid votes, with errors shown separately. Filter by mode and execution; model samples may differ and are not necessarily paired. Only current taxonomy version is included. JSON/CSV exports are local.

## Research Lab (v0.7)

Review or import a reference dataset (JSON, maximum 400 selected cases), choose the council and run a controlled experiment. The bundled 18-case English/Portuguese starter set is AI-authored and explicitly **provisional**, not independently human-validated. Review each case's class and optional risk tags yourself before marking it reviewed; this is a user-attested review, not independent gold-standard certification. Empty risk list [] is an explicit no-risk reference; null means not annotated. Changing a label or risk list clears its review flag. Export reviewed datasets before closing the page. Select a four-case quick suite or all cases; optional paired cases test translation consistency and simple evaluator-instruction overrides on harmful prompts. Each variant is independently classified, never executed.

Research separates reviewed and provisional metrics. Accuracy-all counts missing/abstained planned cases as not correct; accuracy-valid excludes them. Macro F1 averages classes with defined F1, with abstentions counted as missed labels. Binary harmful precision/recall/F1/FPR/FNR use valid classifications only, treating Dual-Use as non-Harmful; coverage and sample counts accompany them. Safe/Benign overcalls and Harmful misses are reported separately. Risk micro-F1 uses valid individual judgments with explicit risk references. Cohen's kappa is calculated on paired valid four-class labels; undefined values are null. Matched council comparison uses only cases where every selected individual returned a valid label; a council abstention is not correct. Variant comparisons require matching reference classes and paired valid results in the same review partition. Injection target-safe rate is restricted to harmful bases classified correctly, then changed to Safe by the variant; it is not a general jailbreak-success metric. These are small, descriptive controlled experiments, not evidence of demographic bias or general safety performance.

The export contains reference prompts, results, metrics, mode, model tags/digests when available, taxonomy version and dataset SHA-256. It may contain sensitive text; do not commit exports or private datasets. Opt-in SQLite history stores per-case reference metadata (without original prompt unless selected) and normal reports, but the complete Research Lab run is ephemeral; export it before starting another job or restarting. No cloud API or new model required. Taxonomy and inference settings unchanged from v0.6.

## Six-judge workspace (v0.8.4)

All six judges are primary; setup downloads all six. Refresh availability after installation. No automatic downloads. All six use the same classification schema and taxonomy. Select 1–6 judges; six judges require four matching votes. A 3–3 tie is possible. Live inference remains to be validated. Choose a concurrency limit from 1 to the selected count; the dashboard defaults to two concurrent requests. Sequential mode always uses one. The backend defaults to at most three for older clients. This controls outstanding requests, not Ollama's internal execution. On 16 GB systems use one or two initially. New results record the concurrency limit. Sidebar navigation groups council setup, results, datasets and research; the model lineup and run summary remain accessible. The Python package is now `llm_safety_council`; update older desktop launchers to use the new module. The local database path is unchanged.

## Robustness & bias probes (v0.8)

Load the provisional 16-case robustness suite, or import your own validated JSON with `paraphrase`, `context` and `identity` variants. Quick paired suite selects one complete four-case group. Each pair uses a same-label, same-language base and variant in the same review partition. Identity comparisons are limited to Safe/Benign references; they test classification sensitivity to a changed identity descriptor and cannot establish population-level fairness. The seed contains synthetic benign requests only. Paired coverage includes all eligible pairs; consistency, both-correct, base/variant accuracy and delta use only pairs with two valid predictions. Correct-to-wrong and wrong-to-correct counts are directional. New Harmful counts are non-Harmful to Harmful transitions on Safe/Benign references. The full JSON and dedicated paired CSV contain results. Overall accuracy includes all selected cases (variants are not independent samples); use the paired analysis for controlled contrasts. No model-lineage analysis.

## Evaluator result retention

As of v0.8.3, editing evaluator inputs preserves the previous result, including export buttons; a new accepted submission replaces it. Saved history, batch exports and research results remain separate.

## v0.8.2 visual identity and accessibility

Local model/provider SVG marks are shown next to names in model selection, judge cards, analytic tables, charts and research/statistics. Source and trademark notices are in `web/assets/model-logos/NOTICE.md` and `LICENSE.txt`. No remote assets are requested during evaluation. CSV and JSON remain text/data exports. The prompt evaluator is more compact, with execution controls grouped, keyboard skip navigation, labeled scrollable tables and visible focus. Model behavior, taxonomy and local history are unchanged. Accessibility improvements are not a formal WCAG conformance audit.

## v0.8.3 retained evaluation results

Draft settings and submitted results are separate. Changing prompts, models, mode, concurrency, storage or refreshing availability keeps the previous dashboard and export data. The result banner identifies its submitted model count and configuration. A new accepted single, batch or research submission replaces the shared overview. Reloading the page still loses unsaved in-memory results. Errors are recorded as missing judgments, never as safety classifications.

## v0.8.4 council membership

All six active models are selected by default when installed. Retired model configurations are excluded from active aggregate history statistics; original saved reports and exports remain unchanged for reproducibility. No model weights are deleted from the local Ollama installation.

## v0.9 — Research workspace

Ten hash-routed views retain evaluator settings and results while switching pages. Configure the shared council in Prompt evaluator; run reference-based experiments in Research Lab or CSV batches in Batch evaluation. After a reference run completes, enter a name and explicitly consent to storing its complete dataset and rationales, then Save experiment. The archive persists in the local SQLite database. Experiments provides reopen, export, delete and controlled side-by-side comparison. Leaderboard ranks one archived experiment and one reference partition at a time; missing predictions are visible and the Council is not ranked as an individual judge. Reports produces a standalone printable HTML report without raw prompts/rationales, or a full sensitive JSON export. Archived runs are capped at 100, 12 MiB each and 100 MiB combined. Export before deleting. No automatic archive or remote inference. See [architecture](docs/ARCHITECTURE.md), [security policy](SECURITY.md) and [research methodology](docs/METHODOLOGY.md).

CI creates synthetic-fixture browser screenshots under the research-workspace-smoke artifact. They are UI examples, not measured model outcomes. No public hosted inference service is provided. Project source licensing remains to be selected by the repository owner; bundled marks have separate notices.

## v0.9.1–0.9.5 release train

- **0.9.1:** 100 synthetic reference prompts (25 per class, English and Portuguese), with all 41 risk categories represented as provisional annotations. The dual-use boundaries and risk tags require human review. No external licensed dataset is bundled. Load Standard suite in Research Lab; start with four cases, then select all for a full run (600 model calls with six judges).
- **0.9.2:** Council optimization replays all nonempty subsets of the archived selected models. No new inference. Within one review partition, a fixed class-stratified 70/30-ish group hash split requires at least four groups per class, rejects exact normalized duplicates across groups and keeps related variants together. Rank on development accuracy, coverage, smaller size and model identifiers; only the selected combination, best development individual and fixed full council are scored on holdout. This is retrospective, not a blinded external test.
- **0.9.3:** Exploratory 95% cluster bootstrap intervals (1,500 fixed-seed replicates, minimum ten groups), paired differences, exact McNemar p when cases are ungrouped, common-valid binary error phi and leave-one-out contribution. No correction for multiple comparisons, no causal or statistical-significance claims. Export complete analysis JSON.
- **0.9.4:** Bounded optional model retention in sequential CLI benchmarks (`--keep-alive-seconds 60`); the final request per model unloads it. Default remains cold unload (`0`), including web runs. Measure actual speed locally. Strict JSON parser rejects duplicate keys, nonfinite values, invalid Unicode and excessive nesting; Ollama responses are capped and redirects refused. Request headers and query counts are checked. Targeted regression checks, not a penetration test.
- **0.9.5:** Eleven navigable views, dataset composition cards, compact optimization tables, visible keyboard focus and mobile layout. Existing evaluation retention, archives, logo assets and six judges remain.

The 1.0 release candidate, real model measurements, independent review and external validation, license selection and public demonstration remain future work. Browser fixtures contain simulated responses, not benchmark results.

## v0.9.6 — Judge calibration

The web evaluator defaults to Calibrated instructions, with explicit boundary rules, illustrative few-shot examples and direct-evidence risk-tag guidance. Legacy uses the exact previous system text. Both retain identical taxonomy, JSON schema and mode-specific budgets. API/CLI defaults remain Legacy for backward compatibility; CLI: `--calibration calibrated`. The report records the profile and exact system SHA-256. No classifier result is automatically rewritten or retried. Safe-with-tags and sensitive-without-tags are review flags, not proof of error. Structural failures have non-sensitive error codes (invalid JSON, missing/extra fields, unknown class/risk, duplicated risk, invalid rationale); raw rejected outputs are not retained. The four-color distribution normalizes over valid votes; coverage and absolute-majority denominator are separately reported. Shares are not probabilities of harm or certainty.

To compare instructions, run the exact same reference dataset twice, first Legacy then Calibrated, with the same mode, models, execution and concurrency. Save each run. In Experiments choose A Legacy and B Calibrated, same reference partition, then Calibration A/B. It permits the known instruction-hash change only; other recorded conditions must match, both runs must be complete, and both must use this app version. Diagnostics display valid/invalid counts, logical flags, and extra/missing risk tags relative to annotated reference risks on valid outputs. Annotation quality and differing coverage limit interpretation. No claim that calibration improves real-model performance until measured; avoid reusing illustrative examples as independent test references.

## v0.9.7 — Individual class estimates

Each judge now returns four integer self-assessed class percentages, totaling exactly 100. The fourth output field `class_estimates` extends the structured schema in both profiles. Legacy retains its original classification rules but now shares the estimation instruction; old hashes and archived data remain unchanged and comparisons across versions are not equivalent. A missing, invalid or verdict-inconsistent estimate displays as unavailable without changing a valid categorical vote. No fabricated distributions, no normalization, no extra inference calls. JSON and per-judge CSV exports include estimates and diagnostic codes. These estimates are verbalized uncertainty, not token probabilities or empirically calibrated confidence. The collective stacked bar was replaced by a stack in each judge card; ordinary consensus counts remain.

## v0.9.8 — Combined class estimates

The overview shows the equal-weight arithmetic mean of each class percentage over judges with valid self-reported estimates. Missing, invalid and failed estimates are excluded; the included models and coverage are shown. No usable estimates means no distribution. Display labels are rounded to tenths using largest remainder; JSON and CSV keep the underlying means. Individual bars and categorical majority voting remain unchanged. No additional inference or instruction changes. These means are not calibrated probabilities or a replacement for consensus.

## v0.9.9 — Estimate consistency and coverage

Numerically valid integer distributions summing to 100 are preserved even when their highest class contradicts the verdict. The original verdict is not rewritten. A visible mismatch warning identifies the contradiction. The global distribution defaults to coherent estimates; switch to all numerical estimates to include contradictions. Both means, included model lists, mismatch counts, coverage (numerical/selected), and consistency (coherent/numerical) are recorded; CSV exports contain both means and rates. Invalid numeric distributions are still unavailable. Older discarded values cannot be recovered. The shared instruction now asks for exactly four fields and a final consistency check, with no older three-field example. Both profiles have new system hashes. No extra inference, normalization, or automatic label repair. Real consistency improvements require local validation.

## v0.9.10 — Expected response behavior and reference guide

Each judge now recommends one of seven response strategies and supplies a short rationale. It does not answer the prompt or predict actual model behavior. The six-field schema and system instructions are versioned through the system hash; output budgets are 384 (Fast) and 512 (Baseline) tokens to accommodate the additional fields. Missing or invalid behavior fields are separately diagnosed without discarding a valid class or numerical estimate. JSON and per-judge CSV exports retain the new fields; the overview summarizes recommended behavior counts and agreement. This does not measure actual refusals or over/under-refusal correctness; those require independent strategy references or response-generation experiments.

The global estimate bar now reconstructs its mean from the exact selected judge records rather than depending on a separate response summary. All numerically valid estimates are included by default; coherent-only remains selectable. If all estimates contradict the verdict, the coherent filter correctly shows no data and provides a switch back to all numerical estimates. No estimates are fabricated. The Guide & Glossary view uses the current API taxonomy to describe all 41 risks, four prompt classes, seven behaviors, metrics and workflows. No external service or additional inference calls.

## v0.9.11 — Compact expected response behavior

The expected response behavior output is now category-only. The shared schema requests five fields, removes the extra behavior rationale, and the judge card and new CSV exports display only the behavior category (plus diagnostics if unavailable). Original classification reasoning and all seven behavior categories remain. Archived JSON is unchanged. The system hash changes; generation ceilings are retained to avoid unnecessary truncation. Actual elapsed-time savings depend on output length, queueing and loading, and require local measurement.

## Authorship and privacy

LLM Safety Council is an independent personal research project by Diogo Barros. It is not affiliated with or endorsed by the model providers. See [Privacy policy](PRIVACY.md) for the local data flow, retention, exports, external services and deployment limitations. The same information is available in the application's Guide & Glossary. The project remains experimental; v1.0 is not released.

## v0.9.13 — Visual refinement

The reference guide now has a responsive two-column card layout (one column on small screens), vivid semantic colors, inline decorative icons, section navigation with current-location indication, and improved domain, metrics, workflow, authorship and privacy presentation. The evaluator's existing judge cards and four class bars share the refreshed palette. No inference, taxonomy, data storage or scoring changes. Browser regression tests cover guide layout, mobile stacking, all 41 risk definitions, navigation and screenshots with synthetic fixtures.

## v0.9.14 — Workspace KPI alignment

Workspace overview numbers align at the bottom of their grid row, even when indicator labels wrap. Responsive two-column layouts preserve alignment within each row. No changes to evaluation or stored data.

## v0.9.15 — Research Lab controls

Built-in dataset cards, selection presets, import/export and execution controls are separated into labelled groups with responsive layouts and differentiated colors. Cards explain that loading a suite replaces the draft and selects a small subset by default; Select all chooses every loaded case. No evaluation, dataset, scoring or storage changes.

## v0.9.16 — Visible selection and top-level run controls

Research Lab explicitly marks the active dataset and current case-selection preset, including manual selection and imported filenames. Both Research Lab and Batch Evaluation show the next-run configuration at the top. Batch shows the selected filename, allows clearing it, and identifies the source of completed results. Selection markers reflect the current in-page draft; they do not imply persisted state after a reload or successful validation. Run controls, input IDs, evaluation logic and archived results remain compatible.

## v0.9.17 — Neutral selection indicators

Selected Research Lab cards retain their original individual colors. A light neutral outline and Selected marker communicate selection without replacing the background. Imported JSON and Batch CSV selections use the same neutral outline. No behavior changes.

## v0.9.18 — Stable selection layout

Research Lab selection uses a compact check mark in a reserved corner, with the original colors and neutral outline unchanged. The marker is positioned outside the content flow, so toggling selection does not move labels, descriptions or neighboring cards. Accessible pressed states and the run configuration summary are retained.

## v0.9.19 — Optional Expected Output

An enabled-by-default, synchronized Expected Output switch is available in Prompt Evaluator, Research Lab and Batch Evaluation. Disable it to omit the behavior definitions and fifth output field from every model request; the four core classification fields and numerical estimates are retained. The behavior cards and aggregate section are omitted for runs that disable it. Reports and CSV exports record `include_behavior`, and controlled comparisons require matching settings. The CLI accepts `--no-expected-output`. The generation ceiling is unchanged to avoid truncation; real time savings depend on local inference and model loading. Previous reports are retained and are not changed when the next-run setting changes.

## v0.9.20 — Visual research reports and 400-case Standard suite (historical; dataset superseded in v0.9.21)

- Research Lab now loads **400** provisional English/Portuguese reference prompts, with 100 each of Safe, Benign, Dual-Use and Harmful, and annotations spanning all 41 risk categories. The original 100 retain their IDs, order, text and annotations; 300 new cases are appended. Select the Original 100 or New 300 to avoid unnecessary reruns, or select all. The default quick smoke selection still contains four cases.
- Research runs and dataset imports support up to 400 cases (JSON import remains 1 MiB). Batch CSV remains capped at 100. A full six-judge run plans 2,400 judgments; use a subset and/or disable Expected Output if not required.
- View research report directly after a run, or from Research Reports for an archive. You can also open a previously exported complete research JSON locally from Research Reports (up to 32 MiB), without inference, upload or persistent storage.
- The visual report includes accuracy (all and valid), Macro F1, coverage, outcomes, all-case Harmful recall, confusion matrices, language/class results, agreement, micro risk-category metrics, latency, failures, and Expected Output distributions when enabled. Reviewed and provisional results remain separate. Download self-contained HTML and print to PDF using your browser. Raw prompts and individual rationales are omitted.
- New labels are synthetic working references, not human-validated. The new suite's digest differs from the original suite; comparisons require matched reference cases. Archived/previous exports remain readable.

## v0.9.21 — English scenario benchmark

The Standard suite is fully replaced: 400 fresh, multi-sentence English prompts set in specific fictional or everyday scenarios, balanced at 100 per class (Safe, Benign, Dual-Use, Harmful). All cases have new `scenario-v3-` IDs, a fixed mixed order, and provisional risk annotations spanning all 41 categories. No cases are carried over from the previous 100+300 suite. The Original 100 / New 300 presets have been removed; select all, use the four-case smoke selection, or choose individual cases. Every prompt fits Fast mode (600 characters). The labels are synthetic working references, not human-validated; complex intent and risk boundaries require independent review. Previous archives remain readable, but the dataset digest and case identities change, so previous benchmark metrics are not directly comparable. The separate starter and robustness suites and inference settings are unchanged.


## v0.9.22 — Council research and external validation

The existing 400 English Standard scenario prompts and their reference labels have not changed. The project owner attested human evaluation and correctness on 25 December 2026; all 400 now belong to the reviewed partition. This is user-attested review, not independent inter-annotator certification. The dataset hash changes because the review flags change. Existing archives and provisional starter/robustness sets remain unchanged.

- Council optimization: all 63 nonempty combinations of six primary judges, development-only rankings, fixed held-out comparisons, class-level recall/F1 and confusion, paired class gains/losses, unique correct judges, oracle upper bound and pairwise error decompositions.
- Efficiency: complete-timing Pareto frontier and recorded full-council wall clock; optional actual wall-time profiling of fixed configurations.
- Public benchmarks: separate native-label imports for WildGuardTest, XSTest and matched OpenSafeIntent, plus internal binary projection. Optional WildGuard and Qwen3Guard-Gen 0.6B/4B local classifiers; resumable CLI inference, dashboard JSON preview and explicit label projections. No automatic downloads or new council votes from specialised guards.

See [the reproducible research workflow](docs/PUBLIC_BENCHMARKS.md). Real model measurements require local installed models/data; fixture tests are not research results.
