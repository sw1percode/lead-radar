---
name: pre-submit
description: Final submission checklist — secrets, tests, CI, README, demo data, .env.example, Loom script. Run before making the repo public or submitting.
disable-model-invocation: true
---

Go through every item, run what can be run, and report a table: item · status (✅/❌) · evidence.
Fix nothing silently: list what failed and propose the fix.

1. **Secrets.** `gitleaks git --no-banner --redact` over the full history and `gitleaks dir --no-banner --redact`
   on the tree. Zero findings in tracked files.
2. **Privacy.** Run the `security-privacy-reviewer` agent; verdict must be `safe to publish`.
3. **Quality.** `make lint` and `make test` green. No `skip`/`xfail`/`.only`, no TODO without an owner.
4. **CI.** Latest run on `master` is green (`gh run list --branch master --limit 1`).
5. **Stack.** `make down && make up` from a clean `.env` made by `make env`: all services healthy,
   `/health` returns 200, n8n opens, workflows import with `make n8n-import`.
6. **Demo.** The seed target added in stage 12 loads synthetic data; the dashboard shows it.
7. **Config.** Every setting read in code is in `.env.example` with a comment; no unused variables there.
8. **Docs.** README: what it is, how it works, quickstart, architecture link, data rules, cost.
   `docs/cost.md` has measured numbers. `STATUS.md` has every stage ✅ or an honest note.
9. **Loom.** `docs/loom-script.md` exists and matches what the demo actually shows.
10. **Visibility.** Only after all of the above, ask the user before changing the GitHub repo to public.
