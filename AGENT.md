# AGENT.md — one-prompt-art-post

- Runtime: Node.js 22.18+ stdlib only (no external packages, no network, no env secrets).
- `main.ts` validates singular `POST.json` (`{"url": "https://x.com/<handle>/status/<id>"}`, <= 16 KiB, no extra keys, excludes `@makefunai`) and writes byte-identical bytes to `MAKEFUN_OUTPUT_DIR/POST.json`.
- Never claim profit, returns, price increases, or current moment purchasing availability in promotional copy.
