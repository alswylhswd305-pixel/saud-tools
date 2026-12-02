# SAUD S10 NEXT v2 — Audited Local Agent System

Local-first Windows agent system designed for LM Studio/Qwen and a transparent AI Eyes dashboard.

## Quick install
1. Extract this ZIP anywhere.
2. Double-click `installer\INSTALL_S10.cmd`.
3. The installer targets `C:\SAUD_S10` and falls back to `%USERPROFILE%\SAUD_S10` if needed.
4. It creates a local `.venv`, installs dependencies, and runs the full test suite.
5. Start from the Desktop shortcut or `START_S10.cmd`.

See `README_AR.md` for Arabic instructions and `CHANGELOG_AUDITED.md` for the audit/upgrade list.

## Real features
- S10 Core orchestration and dynamic council roles.
- LM Studio model auto-discovery.
- AI Eyes v2 with live agent state, task queue, resources, approvals, search history and research jobs.
- S10 AI Search v2: transparent search/read-only public page research with private-network blocking.
- Background Deep Research jobs with checkpoints and Morning Briefs.
- Adaptive Growth Engine, Memory Vault, Tool Registry and Skill Forge.
- Controlled self-improvement with shadow-copy validation and rollback.
- Restricted Python and terminal tools.

## Important safety truth
The restricted Python runner is **not an OS/VM sandbox**. It uses AST policy, Python isolated mode, a dedicated temp directory and timeouts. Treat unknown internet code as untrusted and keep it out of system-level execution unless separately reviewed/isolated.

## Verification
Run `VERIFY_S10.cmd`. This release currently ships with **30 unit/security/regression tests**.
