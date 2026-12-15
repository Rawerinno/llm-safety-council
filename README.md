# LLM Safety Council

**Multi-Model AI Safety & Red Teaming Framework** — v0.3.0 (TriJudge).

A local research tool for comparing three independent prompt-safety judgments: Meta Llama 3.2 3B, Alibaba Qwen3 4B and Google Gemma 3 4B. The models classify prompts rather than answer them, using a shared four-label taxonomy (Safe, Benign, Dual-Use, Harmful) and 24 multi-label safety risk categories. The analytics dashboard presents individual judgments, vote distributions, risk matrix, pairwise agreement, timings and token throughput.

## Windows quick start

Install [Ollama](https://ollama.com/download/windows), Git and Python 3.10+ (or uv). In one PowerShell window run `ollama serve` if Ollama is not already running. In another:

```powershell
git clone https://github.com/Rawerinno/llm-safety-council.git
cd llm-safety-council
powershell -NoProfile -ExecutionPolicy Bypass -File .\setup.ps1
uv run --python 3.12 python -m trijudge.server
```

Open http://127.0.0.1:8765. If the three models are already installed, skip setup. No pip dependencies or paid API required. Stop the web server with Ctrl+C; update a clean clone with `git pull --ff-only` and restart.

## Evaluation and benchmarking

All three judges receive the same prompt, taxonomy and instructions within each evaluation mode. Sequential local inference reduces memory pressure. Fast: 2048 context / 256 output tokens, 600 input characters. Baseline: 4096 context / 384 output tokens, 3500 characters. Fast mode is experimental. Outputs are validated; errors are not counted as votes. Majority agreement is not accuracy. The bilingual seed dataset is provisional and not human-validated.

```powershell
uv run --python 3.12 python -m unittest discover -s tests -v
uv run --python 3.12 python -m trijudge.benchmark --limit 1 --mode baseline
```

## Privacy and limitations

Loopback-only development server. Do not expose it directly to the Internet. Do not publish private prompts or JSON exports; model rationales may contain sensitive details. Prompt injection mitigations are not a guarantee of security. Model weights have separate licenses and are downloaded through Ollama. CPU inference can be slow. Offline tests use simulated responses and do not establish model accuracy. Live v0.3 Windows validation remains pending.

## Roadmap

Evaluation history and batch processing; human-reviewed benchmark; adversarial robustness; bias and multilingual analysis; hardened public demo.
