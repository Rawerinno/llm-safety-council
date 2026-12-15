# Architecture

```text
Browser (local HTML/CSS/JS, hash-routed views)
  | HTTP loopback, strict Host/Origin
Python HTTP server (allowlisted routes)
  | Jobs: one active run, bounded concurrent model requests
  | Research: fixed taxonomy, reference validation, scoring
  | History and experiment archive: SQLite, opt-in
  v
Ollama 127.0.0.1:11434
  Six independent model calls, no tool execution
```

The evaluator separates draft settings from submitted reports. Navigation hides views without discarding in-memory state. Each judge gets the same profile-specific instructions and taxonomy; Qwen thinking control is disabled. Invalid or missing judgments never become votes. The majority denominator includes all selected judges.

Research records retain dataset SHA-256, system SHA-256, options, app version, Ollama version and model digests when available. Archive creation is explicit, reads the server's completed current research job and uses an immutable snapshot. Archives and per-case history are independent. Compare checks recorded conditions; it does not establish hardware equivalence. HTML report generation escapes text, omits prompt/rationale content, and generates a standalone no-script document. All SVG marks are local.

## Developer workflow

```powershell
uv run --python 3.12 python -m unittest discover -s tests -v
npm install --no-save --package-lock=false playwright@1.51.1
npx playwright install chromium
node tests/browser_smoke.cjs
```

Browser tests use synthetic evaluations and temporary SQLite data. They do not measure real model performance.

`analysis.py` performs offline subset replay and statistical analysis from immutable archived records. `strict_json.py` validates input and model output. The CLI benchmark can retain the current model for up to 120 seconds between consecutive cases; the web engine's memory-conservative policy remains unchanged. No new third-party dependencies.
