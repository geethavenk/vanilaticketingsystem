# CLAUDE.md

Guidance for Claude Code working in this repo.

## What this is

A small, vanilla (no AI/LLM in the product) support-ticketing system for an
e-commerce app. Customer raises a ticket (optionally with a message + file)
→ an admin triages it (category, priority, team) → a team agent works it and
exchanges messages/files → status goes back to the customer through to
closed. Full flow: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

Stack: **React** frontend, **Python/FastAPI** backend, deployable
independently to **AWS**, **Azure**, or **GCP** via Terraform, from **GitHub
Actions**. Per-cloud service mapping is in ARCHITECTURE.md §5.

## Read before doing anything non-trivial

- [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) — ticket lifecycle, data
  model, API surface, per-cloud infra shape.
- [docs/RULES.md](docs/RULES.md) — coding rules, and the rules for cloud
  credentials, IAM, and what always needs confirmation before it happens
  regardless of "autonomous mode." Read this before touching `infra/` or any
  cloud CLI/console/Terraform action.
- [docs/SKILLS.md](docs/SKILLS.md) — the packaged operations (deploy,
  provision, migrate, smoke-test) planned for this repo, and their intended
  behavior once built.
- [docs/ACCESS.md](docs/ACCESS.md) — the single-point access setup (four CLI
  logins on the owner's machine) and what it does and doesn't pre-approve.
- [docs/GO-LIVE.md](docs/GO-LIVE.md) — production readiness: the hard blockers,
  the launch sequence, verification gates, and rollback. Read before doing
  anything deploy-shaped.

## The one rule that overrides "autonomous mode"

This repo's premise is standing GitHub + AWS + Azure + GCP access up once so
day-to-day work doesn't stall on re-asking for credentials. That is not the
same as pre-approving irreversible or billable actions. `terraform apply`/
`destroy`, IAM/RBAC changes, secret/database/bucket deletion, and prod
deploys always get a shown plan and explicit go-ahead first — see
the stop-and-confirm list in [docs/RULES.md](docs/RULES.md). Routine implementation
work (writing code, writing Terraform, `plan`, tests, reading logs) does not
need to pause.

## Where things live

- `backend/app/api/v1/` — routers. `backend/app/api/deps.py` — auth
  dependencies. All routes served under `/api/v1`; `/health` is unversioned.
- `backend/app/core/` — config (env only) and password/JWT helpers.
- `backend/app/services/` — business logic, including the state machine.
- `backend/app/storage/` — the only cloud-specific code in the backend.
- `frontend/src/pages/` — one screen per file, `.test.jsx` beside it.
- `frontend/src/components/` — shared UI, barrel-exported from `index.js`,
  so pages import from `"../components"` regardless of internal layout.
- `frontend/src/lib/api.js` — the single fetch wrapper.

`make help` lists every task. `make check` is what CI runs.

## Project conventions, short version

- No ticket-routing AI. Categorize/prioritize/assign/resolve are human admin
  actions, always. See RULES.md "writing code" if a feature request seems to
  want the opposite of this.
- Ticket state transitions go through one place in
  `backend/app/services/`, and always write a `status_history` row. Never
  update `tickets.status` directly from a route handler.
- Object storage is behind one adapter interface; cloud-specific code lives
  only in the adapter implementations, not scattered through the app.
- No hardcoded credentials/connection strings anywhere — env vars, sourced
  from the target cloud's secret manager at deploy time.
- State transitions, role/ownership checks, and upload validation always ship
  with tests, covering the rejected case as well as the allowed one. Tests run
  against real Postgres and need no cloud credentials. Never skip, weaken, or
  delete a test to get CI green.
- Keep it small. This is a "vanilla" app by design — resist adding
  abstractions, roles, or environments (staging/prod) before `dev` actually
  works end-to-end on at least one cloud.

## Current status

Application built and working locally: FastAPI backend (129 tests against real
Postgres) and React frontend (51 tests, `npm test`). Full lifecycle verified
end-to-end both over the API and by hand in the browser — raise → triage →
assign → work → resolve → close, with attachments in both directions.

CI exists (`.github/workflows/ci.yml`: lint, both suites, migrations from
scratch, both images). Not built yet: `infra/` (Terraform) and the per-cloud
deploy pipelines — both need cloud access first, see docs/ACCESS.md.

Staffing a production install: `python -m app.bootstrap_admin` creates the
first admin (env vars only, refuses once an admin exists), then
`PATCH /api/v1/users/{id}/role` grants further staff. Nobody can change their
own role and the last admin cannot be demoted — a fresh install with zero
admins can never triage anything, which is why those guards exist.

List endpoints are paginated: `limit`/`offset`, capped server-side, total in
`X-Total-Count`. Use `usePagedTickets` on the frontend rather than calling
`api.tickets` directly.

Still missing before production: notification to the customer on resolution
(portal status only), and a verified database restore. See docs/GO-LIVE.md.

When writing frontend tests, resolve reference-data mocks *late* (see `slow()`
in `AdminTicket.test.jsx`). Instantly-resolved mocks hid a real bug where an
uncontrolled `<select>` silently recategorised tickets — the test only bites
when options arrive after the first render, as they do over a network.
