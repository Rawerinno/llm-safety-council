# Security policy

## Deployment boundary

Run the service on 127.0.0.1 only. Do not expose port 8765 or Ollama to the network, proxy publicly or use it as a multi-user service. Local processes and users with access to the machine are trusted by the current architecture; there is no authentication or encrypted storage.

## Controls

- Exact Host and Origin checks; cross-site Fetch Metadata rejection where supplied.
- Strict JSON size, shape, duplicate-key and non-finite value validation. Static asset allowlist, restrictive CSP, no external scripts or images.
- Model outputs treated as data; strict classification schema. No tool execution or arbitrary command dispatch. UI uses textContent and DOM construction. CSV formula-prefix protection.
- Explicit archive consent; bounded archive storage; parameterized SQLite queries; no raw prompts in HTML reports. Full JSON and stored rationales may contain sensitive content.
- Request socket timeout and local request-body limits. These are not comprehensive denial-of-service protection.

## Reporting

Use a private vulnerability report via the repository's Security tab if enabled; otherwise contact the repository owner privately to arrange disclosure. Do not post secrets, personal prompts or exploit details in public issues. Include the affected commit, safe reproduction, impact and environment. Do not test against systems you do not own or have permission to test.

## Limitations

Automated tests are not a penetration test or certification. Local filesystem permissions, OS security, model supply chain, Ollama configuration and user-controlled exports remain part of the trust boundary. Deletion does not guarantee removal from backups or synced folders.

### v0.9.4 regression scope

Strict model output parsing shares duplicate-key, finite-number, Unicode and depth checks with request parsing. Ollama HTTP responses are bounded to 2 MiB and redirects are refused. Exact single Host/Origin header checks and bounded query fields reduce parser ambiguity. These targeted controls and tests do not guarantee security against all local denial-of-service or malicious model supply-chain threats.
