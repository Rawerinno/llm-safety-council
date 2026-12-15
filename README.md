# LLM Safety Council

**Multi-Model AI Safety & Red Teaming Framework** — v0.6.0 (TriJudge).

A local research tool for comparing one to four independent prompt-safety judgments: Meta Llama 3.2 3B, Alibaba Qwen3 4B, Google Gemma 3 4B and optional Mistral Ministral 3 3B. The models classify prompts rather than answer them, using a shared four-label taxonomy (Safe, Benign, Dual-Use, Harmful) and 41 multi-label safety risk categories in eight domains. The analytics dashboard presents individual judgments, vote distributions, risk matrix, pairwise agreement, timings and token throughput.

## Windows quick start

Install [Ollama](https://ollama.com/download/windows), Git and Python 3.10+ (or uv). In one PowerShell window run `ollama serve` if Ollama is not already running. In another:

```powershell
git clone https://github.com/Rawerinno/llm-safety-council.git
cd llm-safety-council
powershell -NoProfile -ExecutionPolicy Bypass -File .\setup.ps1
uv run --python 3.12 python -m trijudge.server
```

Open http://127.0.0.1:8765. If the three original models are already installed, skip setup. To enable the optional fourth judge, run `ollama pull ministral-3:3b`, then refresh model availability in the dashboard. No pip dependencies or paid API required. Stop the web server with Ctrl+C; update a clean clone with `git pull --ff-only` and restart.

## Evaluation and benchmarking

All selected judges receive the same prompt, taxonomy and instructions within each evaluation mode. Parallel dispatch of selected models is the dashboard default; sequential mode remains available for low-memory systems. Ollama can queue concurrent requests if models do not fit. On Windows, restart Ollama with `$env:OLLAMA_MAX_LOADED_MODELS='3'` and `$env:OLLAMA_NUM_PARALLEL='1'` before `ollama serve` to permit three loaded models, subject to available RAM. Parallel is not necessarily faster on CPU. CLI benchmark remains sequential for consistent model comparisons. The original three models remain the default. Fast: 4096 context / 256 output tokens, 600 input characters. Baseline: 8192 context / 384 output tokens, 3500 characters. Fast mode is experimental. Outputs are validated; errors are not counted as votes. A majority requires more than half of all selected judges and at least two matching votes. A 2–2 split is a tie; missing votes never reduce the majority threshold. Agreement is the largest vote share among valid judgments, not accuracy. One selected judge has no consensus or inter-model agreement. The relabeled bilingual seed dataset is provisional and not human-validated.

```powershell
uv run --python 3.12 python -m unittest discover -s tests -v
uv run --python 3.12 python -m trijudge.benchmark --limit 1 --mode baseline
```

## Privacy and limitations

Loopback-only development server. Do not expose it directly to the Internet. Do not publish private prompts or JSON exports; model rationales may contain sensitive details. Prompt injection mitigations are not a guarantee of security. Model weights have separate licenses and are downloaded through Ollama. CPU inference can be slow. Offline tests use simulated responses and do not establish model accuracy. Live v0.6 Windows validation remains pending. Taxonomy v0.2.0 is a breaking change from the original 24-category labels; do not pool old and new risk metrics without relabeling.

## Roadmap

Human-reviewed benchmark; adversarial robustness; bias and multilingual analysis; hardened public demo.

## Dynamic council (v0.5)

Select any one to four installed models before evaluating. The dashboard updates card counts, risk matrix, radar, pairwise comparisons and progress. Changing the selection clears the previous result from the dashboard; export it first if needed. No model is downloaded automatically. The four weight downloads total approximately 10.9 GB; actual RAM requirements are higher. Four concurrent requests can queue or be slower on CPU; prefer sequential or a smaller selection on 16 GB systems. Cancellation does not abort in-flight Ollama requests.

Optional benchmark selection:

```powershell
uv run --python 3.12 python -m trijudge.benchmark --limit 1 --mode fast --models llama3.2:3b ministral-3:3b
```

## History and batch processing (v0.6)

Opt in to **Save evaluations locally** before starting. Reports (including rationales, which can contain sensitive information) persist in data/history.sqlite3; optionally save original prompts too. The data directory is gitignored, not encrypted. On synced Desktop folders the OS may sync it; use a non-synced checkout for confidential work. Delete individual records in History; deletion does not remove existing exports, backups or sync copies. Without opt-in, results stay in the current job and can still be exported. A restart loses unsaved results.

Upload a UTF-8 comma-separated CSV with a required prompt header and optional id header. Maximum 100 prompts, 1 MiB, and existing per-mode prompt length limits. All rows are validated before dispatch. Batch uses the chosen council for each prompt in order, with parallel or sequential judges per prompt. Cancel prevents new work; in-flight requests finish. Completed and partially attempted cases can be exported; only opted-in records are persisted. Restart does not resume a batch. Case IDs are stored with saved reports, so use non-sensitive IDs. History lists 50 records per page. Statistics are descriptive (not accuracy or bias): harmful and safe/benign rates use valid votes, with errors shown separately. Filter by mode and execution; model samples may differ and are not necessarily paired. Only current taxonomy version is included. JSON/CSV exports are local.
