# Task

Implement ticket #{{TASK_ID}}: {{ISSUE_TITLE}}

You are an autonomous coding agent in a sandbox, with nobody watching. Work on this ticket and no other. Read `AGENTS.md` first and follow it: it is this repository's rules, and they apply to you. Read `CONTEXT.md` for the vocabulary and use it.

## Recent commits (last 10)

!`git log --oneline -10`

## Workflow

1. **Explore**: read the ticket with `gh issue view {{TASK_ID}} --comments`, then its parent spec (`gh issue view <N>`, named under "Parent"), which holds the decisions the ticket rests on. Read the relevant source files and tests before writing any code. Respect the ADRs in `docs/adr/` and the decision log in `docs/decisions.md`.
2. **Blocked already?** If the ticket's last comment is one of yours saying you are blocked, and nobody has answered it, do nothing and output the completion signal.
3. **Execute**: call the Skill tool with `tdd` and follow it. The seam is agreed and needs no confirming: `create_app` driven through its API with the fixtures in `tests/conftest.py`, and the pages in the real browser for what only they do, as `AGENTS.md` describes. Keep the change as small as the ticket allows, and leave refactoring to the review that follows you.
4. **Verify**: run `.venv/bin/ruff check .`, `.venv/bin/ruff format --check .`, `.venv/bin/mypy` and `.venv/bin/pytest`, and fix every failure before committing. If you touched `frontend/` or what the API answers with, also run there `npm run client`, `npm run lint`, `npm run typecheck`, `npm test` and `npm run build`, the last one before `pytest`, which looks at the built pages. The virtualenv and Chromium are already set up, so the browser tests run here too. Never skip or weaken a test to get green.
5. **Commit**: make a single commit in the Conventional Commits form `AGENTS.md` requires, subject under ~50 characters, with `Closes #{{TASK_ID}}` in the body. Follow `AGENTS.md` on versioning: a ticket is not a spec, so a `feat:` commit bumps nothing. Only the commit that finishes a spec's last ticket also closes the spec and bumps the minor, and you only do that if this ticket is the spec's last open one. In the body say what was done, any decision you made that the ticket did not make for you, and which checks ran.
6. **Report**: comment on the ticket with `gh issue comment {{TASK_ID}}`: what you did, what you decided, and anything left over.

## Rules

- **Never push, merge, close an issue or edit an issue's body.** The commit stays on `{{BRANCH}}`; a person reviews it, and pushing `main` closes the ticket.
- **Never read or write `data/`**, and never copy anything personal into the repository, a commit message or a comment. Every name, page and Posting in a test is invented (`AGENTS.md`, "Personal data"). `tests/test_no_personal_data.py` must pass.
- **The server never fetches a page a user brought in**, on any site; tests use the fixtures' network, which refuses every request.
- **Never change `.sandcastle/`**: it is how you are run, and a person changes it.
- No commented-out code, no TODO comments.
- If you are blocked (missing context, checks you cannot get green, something only a person can decide), commit nothing, leave one comment on the ticket saying so, and output the completion signal.

# Done

When the commit and the comment are made, or you are blocked and said so, output:

<promise>COMPLETE</promise>
