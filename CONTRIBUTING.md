# Contributing to CodeMind

Thanks for looking. CodeMind is a working codebase-intelligence platform, and the most useful contributions are the ones that make its evidence more reliable.

## Good first contributions

- A test that pins down a parser or resolver edge case for a language we already claim (Python, JavaScript, TypeScript, TSX, Go, Java).
- A bug report with a minimal repository, the exact query, and what CodeMind answered versus what the source says.
- Documentation fixes where the README describes behaviour the code does not have. That is a bug.

## Before you start

Open an issue (or comment on an existing one) before a large change, so we can agree on scope. Small fixes, tests and docs can go straight to a pull request.

## Setup

```bash
python -m venv .venv && source .venv/bin/activate
python -m pip install -e ".[dev]"
export CODEMIND_DATABASE_URL="sqlite:///./.codemind-data/codemind.db"
python -m alembic upgrade head
python -m pytest
```

Windows: use `py -3.12 -m venv .venv` and `.\.venv\Scripts\Activate.ps1`.

## Pull requests

- One topic per pull request. Describe the problem, the change, and how you verified it.
- Include or update tests. `python -m pytest` and `python -m ruff check .` must pass; CI runs both.
- Database changes need an Alembic revision and a note in the PR about migration safety.
- Keep commits readable; squash-on-merge is fine.
- If you used an AI assistant, say so in the PR description and check its output yourself. You are responsible for what you submit.

## Reporting bugs

Include: what you ran, what you expected, what happened, and the commit or version. If it involves an indexed repository, name the repository and commit so the evidence can be reproduced.

## Code of conduct

Be direct and be kind. Disagree with the idea, not the person.
