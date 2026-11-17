# Implementation plans: cloud forecast service

These plans implement the [design](../specs/2026-11-13-cloud-forecast-design.md), approved by the owner on 2026-11-13. Run them in order; each one produces working, testable software on its own.

| # | Plan | Tasks | Needs the owner |
|---|---|---|---|
| 1 | [Engine](2026-11-13-1-engine.md): frozen M2, incremental inputs, forecasts, live archive, bundle, `update`, `rebuild` | 13 | The CDS key in the environment for Task 3, Step 5 |
| 2 | [Map and "a prop meu"](2026-11-13-2-map.md): the static Next.js site on the bundle | 8 | — |
| 3 | [Findings page and public docs](2026-11-13-3-findings.md) | 5 | Review the findings content (Task 2) and the docs review (Task 5) |
| 4 | [Cloud operation](2026-11-13-4-cloud.md): R2, GitHub Actions, Vercel, launch | 9 (Task 1b, engine fixes, added on 2026-11-17) | Account setup (Task 1); the launch gates of Task 8 |

**How to run them (owner, 2026-11-13):**
- **Method:** subagent-driven development (`.claude/skills/subagent-driven-development`), with Fable as the orchestrating session.
- **Models:** each task names its implementer model (opus, sonnet or haiku). Dispatch subagents with that model set explicitly, and never on Fable.
- **Workspace:** work on a branch or worktree, not on `main`. Merging and pushing follow `finishing-a-development-branch`, with the owner's choice.
- **Stops:** the orchestrator must stop and ask the owner at every step marked **stop** or **ask the owner**.
