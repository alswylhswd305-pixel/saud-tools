# AGENTS.md — read before working on this project

Project: native Windows PC edition of Dynasty Warriors: Strikeforce (BLUS30471) on the SAUD Universal Recomp Engine.

1. Read `SAUD_Universal_Recomp/docs/AGENT_HANDOFF.md` (generated: rules, builds, open problems, pitfalls).
2. Run `cd SAUD_Universal_Recomp && python -m saud kb selfcheck` before changing anything.
3. The project memory is `SAUD_Universal_Recomp/knowledge/` + the Fix DB (`python -m saud fixdb search TEXT`) + `sfauto/ENGINEERING_JOURNAL.md`. After work: `python -m saud kb harvest && python -m saud kb handoff`.
4. Stable build and personal saves are untouchable; tests run on sandbox copies.
