# S10 NEXT v2 — Audit / Upgrade

- Fixed installer backup/test-path bugs.
- Added one-click PowerShell installer with local venv and pre-install backup.
- Added psutil dependency and real CPU/RAM monitoring; best-effort NVIDIA GPU/VRAM via nvidia-smi.
- Replaced hard-coded Qwen name with LM Studio model discovery.
- Added persistent local task queue and background worker in AI Eyes.
- Added AI Eyes v2: task submission, queue, search history, resource metrics, research jobs, approvals.
- Added S10 AI Search v2 with transparent JSONL history, public-page reader, and private-network/localhost blocking.
- Added background Deep Research manager and expanded branching/checkpoints.
- Added Adaptive Growth Engine.
- Added sequential Majlis Council deliberation without loading many full models.
- Replaced weak string blocklist Python runner with AST policy + Python isolated mode; documentation now explicitly says it is not an OS sandbox.
- Added restricted terminal allowlist.
- Upgraded self-improvement to validate candidate patches in a shadow project before stable install.
- Added additional regression/security tests.
