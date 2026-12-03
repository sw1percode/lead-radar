---
name: adr
description: Records an Architecture Decision Record in docs/adr/NNNN-<slug>.md. Use when a choice between real alternatives is made or reversed (storage, provider, library, data flow, trade-off).
argument-hint: "<decision title>"
---

Write an ADR for: $ARGUMENTS

1. Next number = highest `docs/adr/NNNN-*.md` + 1, zero-padded to 4. Slug = short kebab-case title.
2. Use exactly this structure, a few sentences per section, no filler:

```markdown
# N. Title

Date: YYYY-MM-DD · Status: accepted

## Context
The problem and the forces: constraints, costs, who is affected.

## Decision
What we do, stated so it can be checked in the code.

## Alternatives
- **Option.** Why it lost, in one or two sentences.

## Consequences
What gets easier, what gets harder, what we must now keep true.
```

3. If it replaces an older ADR, set the old one to `Status: superseded by N` and link both ways.
4. Add a dated line to the `STATUS.md` decisions log linking the ADR.
