# Privacy policy & data transparency

**LLM Safety Council — v0.9.22**  
Effective 15 December 2026

## About the project

LLM Safety Council is an independent personal research project created and maintained by **Diogo Barros**, focused on AI safety, red teaming, prompt classification, model agreement and multi-model evaluation. It is an experimental research tool, not a certified moderation service or a guarantee of safe or correct decisions.

The project is independent of the model providers. Model names and logos identify the models used, not sponsorship or endorsement. The project does not claim ownership of the underlying models.

| Model | Developer | Ollama tag |
|---|---|---|
| Llama 3.2 | Meta | `llama3.2:3b` |
| Qwen3 | Alibaba | `qwen3:4b` |
| Gemma 3 | Google | `gemma3:4b` |
| Ministral 3 | Mistral AI | `ministral-3:3b` |
| Phi-4 Mini | Microsoft | `phi4-mini:3.8b` |
| Granite 3.3 | IBM | `granite3.3:2b` |

Models and associated assets remain subject to their respective licenses and terms.

## Local processing

Under the supplied local configuration, prompts, shared instructions and responses are processed on the same computer by the Python server and Ollama over loopback. The application does not send evaluation prompts to model providers or a remote inference API. The maintainer does not receive evaluations through the application.

## Data storage and control

Current jobs and results are held in memory. Optional history stores reports, metrics, model identifiers and timestamps. Saving original prompts requires a separate option. Explicitly archived experiments include full reference prompts, results, rationales and recorded configuration. The local database at `data/history.sqlite3` is not encrypted.

Saved records remain until the user deletes them. History and Experiments allow individual deletion; deleting an archive does not delete separate history entries, exports, backups or synchronized copies. Unsaved results may be lost when another job starts or the server restarts.

CSV and JSON exports may contain sensitive model rationales. Full research JSON includes reference prompts. HTML research reports omit raw prompts and individual rationales. Review files before sharing and avoid entering unnecessary personal or confidential data.

## External services and security

The application has no built-in analytics, advertising or remote telemetry. Installing models, updating the repository or opening external links may contact third-party services such as Ollama and GitHub, governed by their own privacy terms. Operating system settings, third-party software and synchronization services remain outside the project's control.

The server is designed for local loopback use only. It has no user authentication or encrypted storage. Local users or processes with sufficient access may read the data. Do not expose the service to the internet or use it as a shared production service. See [SECURITY.md](SECURITY.md) for additional limitations.

## Questions and updates

For project or privacy questions, contact Diogo Barros through the [project repository](https://github.com/Rawerinno/llm-safety-council). Do not include private prompts or personal data in public issues. Report sensitive security issues privately where possible. This notice may change with future releases.


Public benchmark preparation and inference are local CLI operations. Manually obtained dataset files contain prompts; prepared inputs and explicit result checkpoints are saved to user-chosen local paths. Result JSON includes predictions, source metadata, model information and local model directory paths; check before sharing. The dashboard previews imported results in browser memory without uploading or saving them. Guard models load from local directories only; installation and manual acquisition may contact third-party services. Delete checkpoints manually when no longer needed.
