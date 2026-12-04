---
name: quality-review
description: Senior-level review of code quality, structure, design and efficiency, focused on catching AI-generated slop. Use after implementing anything non-trivial and before asking to commit, or on any module the user wants checked.
argument-hint: "[paths, default: uncommitted changes]"
context: fork
agent: code-reviewer
---

Review scope: $ARGUMENTS. If empty, review everything uncommitted: `git status --short`, `git diff HEAD`
and untracked files, including `.claude/` and docs. Lockfiles are out of scope; grep them if needed, never
read them in full. This pass is about quality and design; do not edit files and do not run the checks.

1. Read [checklist.md](checklist.md) once.
2. Read every file in scope in full, not only the changed hunks, plus the modules they call or are called by.
   Slop and design problems show up across a whole module.
3. Walk the checklist section by section. For each candidate ask: would a careful senior engineer delete or
   rewrite this in review, and can I name the fix? If not, drop it.
4. Check that the result is consistent with the rest of the repo: the same names, error style, test style
   and layout as the existing code.

Report in this format, which replaces the agent's default one, ranked by how much each finding would hurt
a reader's impression of the code:

```
1. [blocker | should fix | nit] path:line — what is wrong — why it matters — concrete fix
```

Then a **Deletion candidates** line listing files or blocks that can go entirely, if any.
End with `verdict: clean` or `verdict: changes needed`. No praise, no restating the diff, under 400 words.
