# Security Policy

## Supported Versions

| Version | Supported | Notes |
| :--- | :---: | :--- |
| `1.0.x` | Yes | Active production release (`mcp.bethelmindanalytics.com/mcp`, `esg.bethelmindanalytics.com`) |

## Reporting a Vulnerability

If you discover a security issue, auth bypass, SSRF risk, prompt-injection vector, or data exposure in any Bethelmind AI, B2B & ESG Suite endpoint or tool, please report it responsibly:

- **Email:** `tosin@bethelmindanalytics.com` (Subject: `[SECURITY] <short summary>`)
- **Telegram:** `@BethelmindSuiteBot`

Please include:
1. Affected endpoint or MCP tool name.
2. Safe reproduction steps (do **not** run destructive or high-volume tests against production).
3. Impact assessment and suggested fix, if available.

We aim to acknowledge reports within **48 hours** and provide a remediation timeline within **5 business days**.

## Scope & Guardrails

- **In Scope:** `mcp.bethelmindanalytics.com`, `esg.bethelmindanalytics.com`, Hugging Face static UI (`tosinoye/bethelmind-ai-b2b-suite`), and official npm packages listed in `README.md`.
- **Anti-Sharing & Quota Controls:** Free MCP access is capped at `15 calls/day per IP` (`200/day` global safety cap). Paid API keys enforce a `>3` distinct IPs / 15-minute anti-sharing guard (`sharing_limit_exceeded`).
- **Out of Scope:** Denial-of-service / load flooding, automated scraping, or social engineering.

## Disclosure Policy

Please allow us a reasonable window to patch and verify any reported issue before public disclosure. We are happy to credit researchers in our release notes upon request.
