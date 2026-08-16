# Contributing

## Setup

```bash
make setup      # venv + npm install + Postgres + migrations + demo data
make run-api    # :8000
make run-web    # :5173  (separate terminal)
```

`make help` lists everything.

## Before you push

```bash
make check      # lint + all tests — the same thing CI runs
```

## Ground rules

The binding rules are in [docs/RULES.md](docs/RULES.md), with IDs (`C3`, `T6`,
`D1`…) you can cite in review. The ones that catch people out:

- **No AI in the ticket flow** (`C1`). Triage, priority, assignment and
  resolution are human actions. That's the point of the project.
- **Status changes go through one function** (`C3`) —
  `app/services/tickets.transition()` — which writes the audit row in the same
  transaction. Never set `Ticket.status` anywhere else.
- **Authorization is server-side** (`C5`). Hiding a button is not a permission
  check. A customer must never reach another customer's ticket.
- **Bug fixes need a regression test that you watched fail first** (`T6`). A
  test that never failed proves nothing — this repo has already shipped one
  such test, and it caught nothing until it was rewritten.
- **Never weaken a test to get green** (`T5`). Fix the code, or change the
  expectation deliberately and say why in the commit.
- **Nothing that costs money or changes IAM happens without sign-off**
  (see the stop-and-confirm list in RULES.md).

## Layout

- `backend/app/api/v1/` — routers. `deps.py` holds the auth dependencies.
- `backend/app/services/` — business logic, including the state machine.
- `backend/app/storage/` — the only place cloud-specific code lives.
- `frontend/src/pages/` — one file per screen, with its `.test.jsx` beside it.
- `frontend/src/components/` — shared UI, re-exported from `index.js`.

## Commits and PRs

Small, conventional commits (`feat:`, `fix:`, `docs:`, `test:`, `chore:`).
Open a PR rather than pushing to `main`; the template lists the rule checks.
