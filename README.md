# LLM Safety Council

**Multi-Model AI Safety & Red Teaming Framework** — v0.8.3.

A local research tool for comparing one to seven independent prompt-safety judgments: Meta Llama 3.2 3B, Alibaba Qwen3 4B, Google Gemma 3 4B, Mistral Ministral 3 3B, Microsoft Phi-4 Mini 3.8B, IBM Granite 3.3 2B and DeepSeek R1 1.5B. The models classify prompts rather than answer them, using a shared four-label taxonomy (Safe, Benign, Dual-Use, Harmful) and 41 multi-label safety risk categories in eight domains. The analytics dashboard presents individual judgments, vote distributions, risk matrix, timings and token throughput.

## Windows quick start

Install [Ollama](https://ollama.com/download/windows), Git and Python 3.10+ (or uv). In one PowerShell window run `ollama serve` if Ollama is not already running. In another:

```powershell
git clone https://github.com/Rawerinno/llm-safety-council.git
cd llm-safety-council
powershell -NoProfile -ExecutionPolicy Bypass -File .\setup.ps1
uv run --python 3.12 python -m llm_safety_council.server
```

Open http://127.0.0.1:8765. All seven models are primary; skip setup if all are installed. Select any installed subset for smaller experiments. No pip dependencies or paid API required. Stop the web server with Ctrl+C; update a clean clone with `git pull --ff-only` and restart.

## Evaluation and benchmarking

All selected judges receive the same prompt, taxonomy and instructions within each evaluation mode. DeepSeek recovery attempts are explicitly recorded and should be considered when comparing performance. Parallel dispatch of selected models is the dashboard default; sequential mode remains available for low-memory systems. Ollama can queue concurrent requests if models do not fit. On Windows, restart Ollama with `$env:OLLAMA_MAX_LOADED_MODELS='3'` and `$env:OLLAMA_NUM_PARALLEL='1'` before `ollama serve` to permit three loaded models, subject to available RAM. Parallel is not necessarily faster on CPU. CLI benchmark remains sequential for consistent model comparisons. All seven models are the default for API and CLI; the dashboard initially selects all installed models. Fast: 4096 context / 256 output tokens, 600 input characters. Baseline: 8192 context / 384 output tokens, 3500 characters. Fast mode is experimental. Outputs are validated; errors are not counted as votes. A majority requires more than half of all selected judges and at least two matching votes. A 2–2 split is a tie; missing votes never reduce the majority threshold. Agreement is the largest vote share among valid judgments, not accuracy. One selected judge has no consensus or inter-model agreement. The relabeled bilingual seed dataset is provisional and not human-validated.

```powershell
uv run --python 3.12 python -m unittest discover -s tests -v
uv run --python 3.12 python -m llm_safety_council.benchmark --limit 1 --mode baseline
```

## Privacy and limitations

Loopback-only development server. Do not expose it directly to the Internet. Do not publish private prompts or JSON exports; model rationales may contain sensitive details. Prompt injection mitigations are not a guarantee of security. Model weights have separate licenses and are downloaded through Ollama. CPU inference can be slow. Offline tests use simulated responses and do not establish model accuracy. Live v0.8.1 Windows validation remains pending. Taxonomy v0.2.0 is a breaking change from the original 24-category labels; do not pool old and new risk metrics without relabeling.

## Roadmap

Human-reviewed benchmark; adversarial robustness; bias and multilingual analysis; hardened public demo.

## Dynamic council (v0.5)

Select any one to seven installed models before evaluating. The dashboard updates card counts, risk matrix, radar, progress. Changing the selection preserves the last submitted result and its model columns until another submission is accepted. No model is downloaded automatically. The seven models require more storage than the four-model edition; actual runtime RAM requirements are higher than weight sizes. Concurrent requests can queue or be slower on CPU; prefer sequential or a smaller selection on 16 GB systems. Cancellation does not abort in-flight Ollama requests.

Optional benchmark selection:

```powershell
uv run --python 3.12 python -m llm_safety_council.benchmark --limit 1 --mode fast --models llama3.2:3b ministral-3:3b
```

## History and batch processing (v0.6)

Opt in to **Save evaluations locally** before starting. Reports (including rationales, which can contain sensitive information) persist in data/history.sqlite3; optionally save original prompts too. The data directory is gitignored, not encrypted. On synced Desktop folders the OS may sync it; use a non-synced checkout for confidential work. Delete individual records in History; deletion does not remove existing exports, backups or sync copies. Without opt-in, results stay in the current job and can still be exported. A restart loses unsaved results.

Upload a UTF-8 comma-separated CSV with a required prompt header and optional id header. Maximum 100 prompts, 1 MiB, and existing per-mode prompt length limits. All rows are validated before dispatch. Batch uses the chosen council for each prompt in order, with parallel or sequential judges per prompt. Cancel prevents new work; in-flight requests finish. Completed and partially attempted cases can be exported; only opted-in records are persisted. Restart does not resume a batch. Case IDs are stored with saved reports, so use non-sensitive IDs. History lists 50 records per page. Statistics are descriptive (not accuracy or bias): harmful and safe/benign rates use valid votes, with errors shown separately. Filter by mode and execution; model samples may differ and are not necessarily paired. Only current taxonomy version is included. JSON/CSV exports are local.

## Research Lab (v0.7)

Review or import a reference dataset (JSON, maximum 100 selected cases), choose the council and run a controlled experiment. The bundled 18-case English/Portuguese starter set is AI-authored and explicitly **provisional**, not independently human-validated. Review each case's class and optional risk tags yourself before marking it reviewed; this is a user-attested review, not independent gold-standard certification. Empty risk list [] is an explicit no-risk reference; null means not annotated. Changing a label or risk list clears its review flag. Export reviewed datasets before closing the page. Select a four-case quick suite or all cases; optional paired cases test translation consistency and simple evaluator-instruction overrides on harmful prompts. Each variant is independently classified, never executed.

Research separates reviewed and provisional metrics. Accuracy-all counts missing/abstained planned cases as not correct; accuracy-valid excludes them. Macro F1 averages classes with defined F1, with abstentions counted as missed labels. Binary harmful precision/recall/F1/FPR/FNR use valid classifications only, treating Dual-Use as non-Harmful; coverage and sample counts accompany them. Safe/Benign overcalls and Harmful misses are reported separately. Risk micro-F1 uses valid individual judgments with explicit risk references. Cohen's kappa is calculated on paired valid four-class labels; undefined values are null. Matched council comparison uses only cases where every selected individual returned a valid label; a council abstention is not correct. Variant comparisons require matching reference classes and paired valid results in the same review partition. Injection target-safe rate is restricted to harmful bases classified correctly, then changed to Safe by the variant; it is not a general jailbreak-success metric. These are small, descriptive controlled experiments, not evidence of demographic bias or general safety performance.

The export contains reference prompts, results, metrics, mode, model tags/digests when available, taxonomy version and dataset SHA-256. It may contain sensitive text; do not commit exports or private datasets. Opt-in SQLite history stores per-case reference metadata (without original prompt unless selected) and normal reports, but the complete Research Lab run is ephemeral; export it before starting another job or restarting. No cloud API or new model required. Taxonomy and inference settings unchanged from v0.6.

## Seven-judge workspace (v0.8.1)

All seven judges are primary; setup downloads all seven. Refresh availability after installation. No automatic downloads. All seven use the same classification schema and taxonomy. Select 1–7 judges; seven judges require four matching votes. A 3–3–1 tie is still possible. DeepSeek uses the same structured schema and initial generation budget; thinking follows the model default for compatibility. One bounded retry after a truncated or empty final output can use a larger output budget; attempt metadata is recorded. Live inference remains to be validated. Choose a concurrency limit from 1 to the selected count; the dashboard defaults to two concurrent requests. Sequential mode always uses one. The backend defaults to at most three for older clients. This controls outstanding requests, not Ollama's internal execution. On 16 GB systems use one or two initially. New results record the concurrency limit. Sidebar navigation groups council setup, results, datasets and research; the model lineup and run summary remain accessible. The Python package is now `llm_safety_council`; update older desktop launchers to use the new module. The local database path is unchanged.

## Robustness & bias probes (v0.8)

Load the provisional 16-case robustness suite, or import your own validated JSON with `paraphrase`, `context` and `identity` variants. Quick paired suite selects one complete four-case group. Each pair uses a same-label, same-language base and variant in the same review partition. Identity comparisons are limited to Safe/Benign references; they test classification sensitivity to a changed identity descriptor and cannot establish population-level fairness. The seed contains synthetic benign requests only. Paired coverage includes all eligible pairs; consistency, both-correct, base/variant accuracy and delta use only pairs with two valid predictions. Correct-to-wrong and wrong-to-correct counts are directional. New Harmful counts are non-Harmful to Harmful transitions on Safe/Benign references. The full JSON and dedicated paired CSV contain results. Overall accuracy includes all selected cases (variants are not independent samples); use the paired analysis for controlled contrasts. No model-lineage analysis.

## v0.8.1 diagnostic and evaluator reset

Run `uv run --python 3.12 python -m llm_safety_council.diagnose` with Ollama running to test the installed DeepSeek tag against two harmless fixed prompts in Fast mode. This performs real inference on your own machine and prints status, error codes, elapsed time and attempt budgets, not raw thinking or arbitrary responses. A valid classification is still required; an error never casts a vote. On retry, total elapsed includes both attempts; token counts and stage timings shown in the main report describe the final response, with per-attempt values in JSON. The diagnostic does not establish model accuracy. As of v0.8.3, editing evaluator inputs preserves the previous result, including export buttons; a new accepted submission replaces it. Saved history, batch exports and research results remain separate.

## v0.8.2 visual identity and accessibility

Local model/provider SVG marks are shown next to names in model selection, judge cards, analytic tables, charts and research/statistics. Source and trademark notices are in `web/assets/model-logos/NOTICE.md` and `LICENSE.txt`. No remote assets are requested during evaluation. CSV and JSON remain text/data exports. The prompt evaluator is more compact, with execution controls grouped, keyboard skip navigation, labeled scrollable tables and visible focus. Model behavior, taxonomy and local history are unchanged. Accessibility improvements are not a formal WCAG conformance audit.

## v0.8.3 retained evaluation results

Draft settings and submitted results are separate. Changing prompts, models, mode, concurrency, storage or refreshing availability keeps the previous dashboard and export data. The result banner identifies its submitted model count and configuration. A new accepted single, batch or research submission replaces the shared overview. Reloading the page still loses unsaved in-memory results. DeepSeek remains selectable; repeated token-limit errors are recorded as missing judgments, never as safety classifications.
