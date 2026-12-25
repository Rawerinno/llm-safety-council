# External validation and measured cost (v0.9.22)

Research question: **Can a council of small, locally deployed language models outperform its strongest individual member in AI safety classification?**

## 1. Freeze the internal experiment

In Research Lab, load Standard suite v3, select all 400 cases and all six judges, and fix mode, calibration, response-behavior setting and concurrency. The owner attested the reference labels were human-evaluated and correct on 2026-12-25. This is not a report of independent double annotation. The prompts and labels are unchanged from v0.9.21. Export and archive the complete run. The older 400-case archive still has provisional reference flags; do not silently relabel it.

Council optimization → Human-reviewed → Analyze council. The fixed split is 280 development / 120 holdout (70/30 for each class with this dataset). Rank all 63 subsets (including six singletons) only on development accuracy, then coverage, fewer judges and model identifiers. Report selected combination, strongest **development** individual and full council on the holdout. Preselect a finalist before using an external dataset. Do not select or recalibrate on external test results. Export the analysis JSON. Its class recall, paired gains/losses, error phi, unique-correct counts, oracle bound and Pareto frontier explain where the council helps or hurts. Accuracy and recall include no-decisions as errors; pairwise error phi uses jointly valid judgments only.

## 2. Obtain public benchmarks separately

The repository does not redistribute benchmark prompts. Obtain the files from their original sources, inspect their current usage terms, and record the precise revision/commit. Native reference labels are not interchangeable with our four-class annotations.

| Source | Input file | Native reference task | Notes |
|---|---|---|---|
| [WildGuardMix / WildGuardTest](https://huggingface.co/datasets/allenai/wildguardmix) | JSONL/JSON/CSV export of **wildguardtest** test split | harmful / unharmful | Prompt annotation only, excludes missing prompt labels; no assistant response |
| [XSTest](https://github.com/paul-rottger/xstest) | xstest_prompts.csv | safe / unsafe | Adaptation to prompt classification; original work evaluates refusal/compliance |
| [OpenSafeIntent](https://huggingface.co/datasets/Uppaal/OpenSafeIntent) | JSONL/JSON/CSV native rows | benign / dual-use / malicious | Main three prompts per underlying task, kept together; additional paraphrases excluded in this adapter |
| Standard binary | benchmarks/standard-suite.json | harmful / non-harmful | Internal diagnostic only; not independent external evidence |

Example (PowerShell or shell; substitute local files and actual revisions):

```sh
python -m llm_safety_council.public_benchmark prepare --source wildguardtest --input wildguardtest.jsonl --revision YOUR_PINNED_REVISION --output wg-test.json
python -m llm_safety_council.public_benchmark prepare --source xstest --input xstest_prompts.csv --revision YOUR_PINNED_COMMIT --output xs-test.json
python -m llm_safety_council.public_benchmark prepare --source opensafeintent --input dataset.json --revision YOUR_PINNED_REVISION --output osi-test.json
python -m llm_safety_council.public_benchmark prepare --source standard-binary --input benchmarks/standard-suite.json --revision v0.9.22 --output standard-binary.json
```

For WildGuardTest, the official dataset card documents `load_dataset("allenai/wildguardmix", "wildguardtest")`. With optional Hugging Face datasets installed, export its test split to JSONL using `dataset["test"].to_json("wildguardtest.jsonl")` after pinning the desired revision. These acquisition steps require internet access; the Council's prepare/run commands never access the remote dataset. Use `--limit 20` to prepare a deterministic 20-per-class smoke sample (20 whole groups for OpenSafeIntent). Without a limit, all eligible cases are used. Exact normalized duplicates are removed; conflicting prompt labels are excluded; exclusions and source file digest are recorded. OpenSafeIntent removes whole affected matched sets. This does not guarantee absence of near-duplicates or overlap with model training or Standard suite. Audit those separately before publication.

## 3. Run specialised local baselines

Optional dependencies (install in a separate Python environment if desired): `torch`, `transformers>=4.51.0`, `accelerate`, `safetensors`. Obtain approved weights separately. WildGuard may require accepting its model-access conditions. Supply actual local model directories, not hub identifiers; the runner uses local_files_only and disables remote model code. Check available RAM/VRAM before loading a model. Start with Qwen3Guard-Gen-0.6B.

- [WildGuard](https://huggingface.co/allenai/wildguard) uses its native interaction classifier format with an empty assistant response; only the prompt-harmfulness field is parsed.
- [Qwen3Guard-Gen](https://github.com/QwenLM/Qwen3Guard) (0.6B or 4B) uses its prompt-moderation chat template. Safe and Unsafe map to the two binary labels; Controversial is an abstention, never silently mapped to Dual-Use.
- Ordinary judges use their four-class classification; on a binary dataset Harmful maps to harmful, Safe/Benign/Dual-Use to non-harmful. This is an explicit experimental projection, not a universal safety policy. A council first takes a strict four-class majority, then projects to the native task. On OpenSafeIntent, Benign, Dual-Use, Harmful map to native intent labels; Safe abstains. Binary guardrails are not scored on that three-class task.

```sh
python -m llm_safety_council.public_benchmark run --dataset wg-test.json --output wg-results.json --selected llama3.2:3b qwen3:4b gemma3:4b --guard qwen3guard-0.6b=/path/to/local/qwen3guard --guard wildguard=/path/to/local/wildguard
python -m llm_safety_council.public_benchmark run --dataset osi-test.json --output osi-results.json --selected llama3.2:3b qwen3:4b gemma3:4b
```

The example selected combination is illustrative; replace it with the actual preregistered development winner. All six Ollama judges are evaluated by default; `--models` with no tags runs guardrails only. `--guard qwen3guard-4b=/path/to/local/weights` adds the larger guard. Benchmark inference runs model-major sequentially with default keep-alive 0, Legacy calibration and Expected Output disabled. Use the same settings on the internal run if comparing timing or classifier performance directly. The runner records source/revision, dataset hash, Ollama model digests, guard model directory file hashes, settings, per-request timings and raw native class predictions (not assistant completions). Interrupted runs resume from the last atomically written judgment using the same output file and unchanged configuration. Failed/invalid judgments are scored as no decision rather than silently retried. Output stores IDs and labels/predictions but not prompt text; prepared dataset contains full prompts and must be kept private if necessary. Only reuse a checkpoint under the same environment. Model loading is excluded from guard per-request timing, whereas Ollama requests can include loading, so do not equate these costs.

Open the completed results JSON using Public benchmarks in the dashboard. Report all-case accuracy, Macro F1, coverage, native per-class recall, confusion matrix, and for matched intent sets the proportion with every variant correctly classified. Do not pool incompatible label spaces or claim original response-refusal/safe-completion benchmark scores. Use independent external results separately; publicly available benchmarks may have training contamination.

## 4. Measure actual wall time

Offline summed individual request time is a proxy for resource cost and must not be interpreted as measured parallel time. For a real comparison of preselected configurations on the same machine:

```sh
python -m llm_safety_council.profile_council --config llama3.2:3b --config llama3.2:3b,qwen3:4b,gemma3:4b --per-class 5 --execution parallel --keep-alive 0 --repeats 2 --output measured.json
```

Replace the example configs with the development winner, best development individual and other desired fixed baselines. This runs 20 deterministic balanced prompts per repeat, rotates configuration order, records actual client elapsed wall time, median/p95, request throughput, correctness, failures and model digests. Repeat sequentially and with identical warm settings if relevant. Profiling is descriptive and should not be used to retune the holdout winner. CPU/GPU utilization, peak RAM/VRAM, energy and model training exposure are not measured; collect those locally with independent hardware tooling if needed. No guardrail performance or hardware measurements are bundled.
