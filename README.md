# Vanilla Ticketing System

A small, cloud-agnostic support-ticketing system for an e-commerce app. A customer
raises a ticket (with an optional file/image), it gets triaged, prioritized, and
assigned to a team, worked on, and closed out with the status communicated back
to the requester.

This is intentionally a **small, vanilla application** — no AI/LLM features, no
ticket-routing intelligence. Every step (triage, priority, assignment, resolution)
is a manual action taken by a human through the admin UI.

## Flow

```
 ┌──────────┐   raises ticket    ┌──────────┐   categorize     ┌──────────┐
 │ CUSTOMER │  (msg + file/img)  │  TRIAGE  │  set priority    │   TEAM   │
 │          ├───────────────────►│  ADMIN   ├─────────────────►│  AGENT   │
 └────▲─────┘                    └──────────┘  assign to team  └────┬─────┘
      │                                                             │
      │              status + reply (msg + file/img)                │
      └─────────────────────────────────────────────────────────────┘

   NEW  ──►  TRIAGED  ──►  ASSIGNED  ──►  IN_PROGRESS  ──►  RESOLVED  ──►  CLOSED
                              ▲                                              │
                              └──────────────  REOPENED  ◄───────────────────┘
                                          (customer not satisfied)
```

1. **Customer raises a ticket** through the portal — picks a category, writes a
   message, optionally attaches a file or image. Ticket starts at `NEW`.
2. **A triage admin segregates it** — confirms/corrects the category, sets a
   priority label (`low`/`medium`/`high`/`urgent`), and routes it to the right
   team or department. Ticket moves to `TRIAGED` → `ASSIGNED`.
3. **The team works it** — an agent picks it up (`IN_PROGRESS`) and exchanges
   messages and files with the customer on the ticket thread.
4. **The agent resolves it** (`RESOLVED`) and the outcome is communicated back
   to the customer, who either confirms (`CLOSED`) or reopens it (`REOPENED`,
   back to the team).

Every transition is recorded with who changed it and when, which is what the
customer's status view reads from. Full detail in
[docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

## What you get

**Customer portal**
- Sign up / log in
- Raise a ticket under a category, with a message and file/image attachments
- See all your tickets and their current status
- Reply on a ticket thread with more messages/files
- See resolution and confirm it, or reopen if it's not actually fixed

**Admin & agent interface**
- Triage queue of untriaged tickets
- Set category, priority label, and owning team/department on a ticket
- Assign to a specific agent
- Agent workspace: full message thread, reply with messages/files, drive status
  through to resolved/closed
- Per-ticket audit trail of every status change

**Platform**
- One FastAPI backend and one React frontend, deployable unchanged to any of
  the three clouds — only the storage adapter and Terraform differ
- Terraform for AWS, Azure, and GCP, each independently deployable
- GitHub Actions pipelines, one per cloud
- Attachments uploaded and served through the API, so every download re-checks
  ticket ownership — bucket objects are never publicly readable
- Secrets from each cloud's secret manager; nothing hardcoded

## Stack

| Layer     | Choice |
|-----------|--------|
| Frontend  | React |
| Backend   | Python (FastAPI) |
| Database  | Managed PostgreSQL per cloud (RDS / Azure Database for PostgreSQL / Cloud SQL) |
| Storage   | Object storage per cloud (S3 / Azure Blob / Cloud Storage) |
| Secrets   | Secrets Manager / Key Vault / Secret Manager |
| Monitoring| CloudWatch / Azure Monitor / Cloud Monitoring |
| Infra     | Terraform, one root module per cloud |
| CI/CD     | GitHub Actions |

Deployable, independently, to **AWS**, **Azure**, and **GCP** — full per-cloud
service mapping in [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) §5.

## Quick start

**Prerequisites:** Python 3.11+, Node 20+, Docker (for local Postgres). No
cloud account is needed to run locally.

```bash
make setup      # venv, npm install, Postgres, migrations, demo data
make run-api    # → http://localhost:8000   (API docs at /docs)
make run-web    # → http://localhost:5173   (separate terminal)
```

Or run the whole thing in containers, using the same images CI builds:

```bash
make up         # → web http://localhost:8080, api http://localhost:8000
make smoke      # drive a ticket through the whole process
make down
```

`make help` lists every target. The by-hand equivalent of `make setup`:

```bash
docker compose up -d
cd backend && python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
cp .env.example .env              # local defaults; no cloud credentials needed
alembic upgrade head
python -m app.seed
uvicorn app.main:app --reload

cd ../frontend && npm install && npm run dev
```

Seeded logins, local seed data only — password `demo1234` for all three:

| Role     | Email                  | What they can do |
|----------|------------------------|------------------|
| Customer | `customer@example.com` | Raise tickets, reply, close/reopen |
| Agent    | `agent@example.com`    | Work assigned tickets, resolve |
| Admin    | `admin@example.com`    | Triage, assign, plus everything above |

### Running the tests

```bash
make check      # lint + all tests — exactly what CI runs
make test       # 129 backend + 51 frontend
make coverage   # backend coverage report
make lint       # ruff + eslint + prettier
make format     # auto-fix

# Individual suites
cd backend && pytest tests/test_api.py -v         # endpoint contract
cd backend && pytest tests/test_lifecycle.py -v   # ticket state machine
cd frontend && npm test -- AdminTicket            # one frontend file
```

After a deploy, drive a real ticket through the whole process — raise, triage,
assign, work, resolve, close — then assert the access rules hold:

```bash
make smoke                                    # localhost
make smoke BASE="https://dev.example.com --confirm"
```

It **writes data** (registers a user, creates tickets), so any non-localhost
target requires `--confirm`. Never point it at an environment holding real
customer data (`T7`).

Backend suites:

| File | Covers |
|---|---|
| `test_api.py` | Endpoint contract — auth/token handling, reference data, create + reply, list filters (`untriaged`/`mine`/`status`/`raised_by_me`), ordering, and every 400/404/409/422 a client must handle |
| `test_lifecycle.py` | The state machine: every allowed transition, every rejected one, and history rows written on each |
| `test_authz.py` | Role and ownership — a customer must never reach another customer's ticket |
| `test_attachments.py` | Size/type validation, generated storage keys, download access control |
| `test_storage.py` | Local adapter, factory selection, path-traversal rejection, lazy cloud-SDK imports |
| `test_users.py` | Who may grant staff roles, and the guards that stop you locking yourself out |
| `test_bootstrap_admin.py` | Creating the very first admin, and refusing to mint extras |
| `test_pagination.py` | Page walking, the server-side cap, and counts that respect each caller's filter |

Coverage of the production modules is effectively complete — routers, auth
dependencies, services, and the local storage adapter. The uncovered remainder
is `seed.py` (local-only) and the three cloud adapters, which are
thin SDK wrappers that can't be exercised without real cloud calls (`T3`);
they're covered by the post-deploy smoke test instead.

Frontend coverage follows rule `T11` — the three screens where a silent break
costs a real user: `NewTicket` (raising a ticket), `AdminTicket` (the triage
form and agent workspace), and `TicketDetail` (the status view and the
close/reopen handoff), plus `MyTickets`.

The backend suite needs **no cloud credentials** — object storage is faked
through the adapter interface, so `pytest` passes offline. Anything that
genuinely needs a cloud lives in the post-deploy smoke test instead. Testing
rules are in [docs/RULES.md](docs/RULES.md) under "Hard rules — testing".

**Deploying to a cloud:** fill in `.env.access` (from `.env.access.example`)
and run `make access-check` — read-only, it confirms which accounts are live.
See [docs/ACCESS.md](docs/ACCESS.md) for the one-time access setup, then [docs/SKILLS.md](docs/SKILLS.md) for the `provision-<cloud>`
and `deploy-<cloud>` operations. Note that `terraform apply` always requires
explicit confirmation — see the stop-and-confirm list in
[docs/RULES.md](docs/RULES.md).

## Repo layout

```
.
├── Makefile                   # make help — setup, run, test, lint
├── docker-compose.yml         # local Postgres
├── scripts/smoke_test.py      # post-deploy end-to-end check
│
├── backend/                   # FastAPI service
│   ├── pyproject.toml         # deps + ruff/pytest/coverage config
│   ├── Dockerfile             # CLOUD build-arg picks the one storage SDK
│   ├── alembic/               # migrations
│   ├── app/
│   │   ├── main.py            # app factory, CORS, /health
│   │   ├── core/              # config (env only) + password/JWT helpers
│   │   ├── db/                # declarative base + session
│   │   ├── api/
│   │   │   ├── deps.py        # auth + ownership dependencies
│   │   │   └── v1/            # versioned routers + router.py aggregator
│   │   ├── models.py          # SQLAlchemy tables
│   │   ├── schemas.py         # pydantic request/response models
│   │   ├── services/          # ticket state machine, attachment validation
│   │   ├── storage/           # the ONLY cloud-specific code (local/S3/Blob/GCS)
│   │   └── seed.py            # local demo data
│   └── tests/                 # 129 tests — api, lifecycle, authz, attachments,
│                              #   storage, users, bootstrap, pagination
│
├── frontend/                  # React SPA
│   ├── eslint.config.js
│   ├── Dockerfile             # vite build → nginx
│   └── src/
│       ├── pages/             # one screen per file, .test.jsx beside it
│       ├── components/        # shared UI, barrel-exported from index.js
│       ├── context/auth.jsx   # auth provider + route guards
│       ├── lib/api.js         # single fetch wrapper
│       ├── styles/index.css
│       └── test/              # setup + fixtures
│
├── infra/                     # NOT YET BUILT — needs cloud access first
│   ├── aws/  azure/  gcp/     # one Terraform root module per cloud
│
├── .github/
│   ├── workflows/ci.yml       # lint + tests + image builds
│   ├── CODEOWNERS
│   ├── pull_request_template.md
│   └── ISSUE_TEMPLATE/
│
└── docs/
    ├── ARCHITECTURE.md        # lifecycle, data model, API, per-cloud infra
    ├── RULES.md               # the hard rules, with citable IDs
    ├── SKILLS.md              # packaged operations (provision/deploy/migrate)
    ├── ACCESS.md              # single-point cloud + GitHub access setup
    └── GO-LIVE.md             # production readiness, blockers, launch sequence
```

Root-level governance files: `CLAUDE.md`, `CONTRIBUTING.md`, `SECURITY.md`,
`.editorconfig`, `.pre-commit-config.yaml`, `.gitattributes`.

## Status

**Application: built and verified locally, backend and frontend.** The full
lifecycle was driven end-to-end twice — once over the API, once by hand
through the React UI in a browser: ticket raised with an image attachment,
triaged with a priority and routed to a team, assigned to an agent, worked,
resolved with a file reply, and closed by the customer, audit trail intact.
**129 backend tests** pass against real PostgreSQL and **51 frontend tests**; the frontend builds clean and runs with
no console errors.

CI runs on every push and PR: lint (ruff + eslint + prettier), both test
suites against real PostgreSQL, migrations applied from scratch, and both
Docker images built.

**Not yet built:** Terraform for the three clouds, and the per-cloud deploy
pipelines. Those need cloud access first — see [docs/ACCESS.md](docs/ACCESS.md).

**Known gap:** no notification when a ticket is resolved — the customer only
sees status by visiting the portal. Worth deciding before deploy, since email
would add a service (SES / Communication Services / SendGrid) to the infra.

**Before real traffic:** [docs/GO-LIVE.md](docs/GO-LIVE.md) lists the hard
blockers (two of them break the support process on a fresh install), the
decisions needed from you, the launch sequence, and the rollback plan.

Governing docs: [CLAUDE.md](CLAUDE.md),
[docs/ARCHITECTURE.md](docs/ARCHITECTURE.md), [docs/RULES.md](docs/RULES.md),
[docs/SKILLS.md](docs/SKILLS.md), [docs/ACCESS.md](docs/ACCESS.md),
[docs/GO-LIVE.md](docs/GO-LIVE.md).
