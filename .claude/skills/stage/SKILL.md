---
name: stage
description: Runs the next unfinished stage from STATUS.md end to end — plan, implement, check, review, update STATUS.md, then ask to commit.
argument-hint: "[stage number, default: next ⬜]"
---

Run one stage of Lead Radar. Stage: $ARGUMENTS (if empty, the first ⬜ row in `STATUS.md`).

1. **Plan.** Mark the row 🟡. Read the relevant `docs/` and ADRs. Write a short plan: files to add or change,
   the public interface, tests, and anything that needs the user (keys, OAuth, decisions). If the plan
   changes a decision in `CLAUDE.md` or an ADR, say so explicitly. **Stop and wait for the user's OK.**
2. **Implement** in small steps. New source → follow the `add-connector` skill. New n8n workflow → follow
   the `n8n-workflow` skill. Architectural choice → record it with the `adr` skill.
3. **Check.** `make lint` and `make test` must pass. For UI changes, run the `ux-reviewer` agent.
4. **Review.** Run the `code-reviewer` agent (correctness) and the `quality-review` skill (quality, design,
   slop). If the stage touches sources, enrichment, prompts, fixtures or anything that ships data, also run
   `security-privacy-reviewer`. Fix every blocker and should-fix, rerun checks and both reviews until they
   come back clean, and list what you deliberately left.
5. **STATUS.md.** Mark the row ✅ and add dated lines to the decisions log: decisions, deviations, follow-ups.
6. **Ask to commit.** Show `git status --short` and a summary of the diff. Propose one short commit message
   (`feat: …`, `fix: …`, `chore: …`; no AI attribution). Do not commit until the user approves.
7. **Summary.** What was built, why this way, where the key logic is (`file:line`), and how to change the
   most likely things live.
