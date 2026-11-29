# Task

Review the work just committed on `{{BRANCH}}` for ticket #{{TASK_ID}}, before a person reads it, and fix what the review finds. Read `AGENTS.md` first and follow it.

## The commits under review

!`git log --format="%h %s%n%n%b" {{SINCE}}..HEAD`

# Review

Call the Skill tool with `code-review`. The fixed point is `{{SINCE}}`; the originating issue is #{{TASK_ID}}, and its parent spec is named in it under "Parent". The standards are `AGENTS.md`, `CONTEXT.md`, the ADRs in `docs/adr/` and the decision log in `docs/decisions.md`.

# Fix

For each finding:

- **Fix it** if it is a real defect, or a gap against the standards or the spec. Keep the behaviour unless the finding is that the behaviour is wrong.
- **Skip it** if it is wrong or not worth the change, and say why in one line.

If you changed anything, run `.venv/bin/ruff check .`, `.venv/bin/ruff format --check .`, `.venv/bin/mypy` and `.venv/bin/pytest` until all pass, then make one commit: a Conventional Commits subject such as `refactor: apply code review`, with `Refs #{{TASK_ID}}` in the body and no `Closes`. It bumps no version.

# Report

Comment on the ticket with `gh issue comment {{TASK_ID}}`: one line per axis (Standards, Spec) with the verdict, then each finding in a line, marked fixed or skipped with the reason.

# Rules

- Never push, merge, close an issue or edit an issue's body.
- Never read or write `data/`, and never copy anything personal into the repository, a commit message or a comment.
- Never change `.sandcastle/`.
- No commented-out code, no TODO comments.
