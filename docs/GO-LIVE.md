# Go-live

What has to be true before this system takes real customer traffic, in what
order, and how to undo it. Written to be read top to bottom once, then used as
a checklist on the day.

**Current verdict: the application-side blockers are cleared.** B1, B2 and B4
are fixed and verified — B1 against a production-shaped database, B4 against a
real container. What remains is infrastructure: no Terraform, no deploy
pipeline, and no backup that has ever been restored (B3).

---

## 1. Status at a glance

| Area | State |
|---|---|
| Ticket lifecycle (raise → triage → assign → work → resolve → close) | ✅ Built, tested, verified in a browser |
| Attachments both directions, access-controlled | ✅ Built and tested |
| Backend tests | ✅ 141, against real PostgreSQL |
| Frontend tests | ✅ 51, on the critical screens |
| CI (lint, tests, migrations, image builds) | ✅ `.github/workflows/ci.yml` |
| Local + containerised run | ✅ `make setup` / `make up` |
| Post-deploy smoke test | ✅ `make smoke` |
| Admin account in production | ✅ `python -m app.bootstrap_admin` + role-grant endpoint |
| List pagination | ✅ `limit`/`offset`, server-capped, `X-Total-Count` |
| Terraform (AWS / Azure / GCP) | ❌ Not written — needs cloud access |
| Deploy pipelines per cloud | ❌ Not written — needs cloud access |
| Customer notification on resolution | ❌ Portal only — see D4 |
| Backup + verified restore | ❌ Not configured, never drilled |
| Rate limiting / account lockout | ❌ None — see §9 |

---

## 2. Hard blockers

These are not "nice before launch". Each one breaks something real.

### B1. Admin creation — FIXED

**Was:** `POST /auth/register` always assigns `role=customer` — deliberately,
so a stranger can't self-promote (`C5`) — and `app/seed.py` refuses to run
unless `ENVIRONMENT=local`. With no promotion endpoint and no CLI, a fresh
production deploy had zero admins: nobody could triage, so every ticket would
sit at `NEW` forever and the whole process was dead on arrival.

**Fixed by** `python -m app.bootstrap_admin`, which creates the first admin
from `ADMIN_EMAIL`/`ADMIN_NAME`/`ADMIN_PASSWORD` (injected from the secret
manager for that one command — never passed as arguments, which would land in
shell history and process listings). It refuses to run once any admin exists,
so a re-run of a deploy job cannot mint extra privileged accounts, and it
promotes an existing customer rather than failing if that person already
signed up.

From then on, `PATCH /api/v1/users/{id}/role` lets an admin staff the team.
Two lockout guards: nobody can change their own role, and the last remaining
admin cannot be demoted — otherwise you can reach zero admins with no way back
short of a database edit.

Verified end-to-end against a fresh database with migrations but no seed:
zero admins → bootstrap → admin logs in → customer self-registers → raises a
ticket → **admin triages it** → admin promotes the customer to agent → agent
resolves it. 28 tests cover the command and the endpoint.

### B2. Pagination — FIXED

**Was:** `GET /tickets` returned every matching row with no `limit`/`offset`.
Fine at demo volume; at a few thousand tickets the admin queue would become a
slow query and a multi-megabyte JSON response.

**Fixed by** `limit`/`offset` on `GET /tickets` and `GET /users`, default 50,
hard maximum 200 enforced server-side — an oversized limit is rejected with a
422 rather than silently clamped, so a caller knows their request was not
honoured. The full match count comes back in `X-Total-Count`, so the response
body stays a plain list. Ordering falls back to `id` after `updated_at`, so
rows cannot shuffle between pages and be dropped or duplicated.

The queue and "my tickets" tables page 25 at a time with "Showing 25 of 312"
and a Load more button.

### B3. No backup, and no restore ever tested

Managed Postgres gives automated backups, but a backup nobody has restored is
a hope, not a plan.

**Fix:** enable automated backups and point-in-time recovery in Terraform, set
a retention period, then **actually restore into a scratch instance once** and
confirm the ticket data comes back. Rule `D9` — know the rollback before you
need it.

### B4. Development defaults in a deployment — FIXED

**Was:** `JWT_SECRET` had a development default that a deployment would
silently inherit. That fails *open* — the instance looks perfectly healthy
while anyone who has read this public repo can mint a valid token for any
user, including an admin.

**Fixed by** `Settings.check_deployable()`, run at import. With
`ENVIRONMENT` set to anything but `local`, the app refuses to start if the
JWT secret is still the development default or shorter than 32 characters, or
if storage is still `local` (attachments would go to the container filesystem
and vanish on restart). All problems are reported at once, so one restart
tells you everything.

Deliberately not a pydantic validator: a `ValidationError` echoes the whole
input dict into the traceback, which put `DATABASE_URL` — password included —
into the container logs on every failed boot. Verified with a real-looking
password that it no longer appears anywhere in the output (`S3`).

---

## 3. Decisions I need from you

I can't infer these, and guessing wrong means rebuilding infrastructure.

| # | Decision | Why it matters | My recommendation |
|---|---|---|---|
| D1 | **Which cloud first?** | Building one properly beats three half-built | **GCP / Cloud Run** — simplest of the three, scales to zero |
| D2 | **Region** | Cannot be changed later without a rebuild; also a data-residency question | Nearest your customers |
| D3 | **Real customer traffic, or demo?** | Changes backups, deletion protection, whether §9 gaps are acceptable | — |
| D4 | **Email the customer on resolution?** | Today they only find out by visiting the portal. For e-commerce support that is a real product gap. Adds a service (SES / Communication Services / SendGrid) and a domain to verify | Yes if D3 is "real" |
| D5 | **Custom domain?** | Needed for HTTPS on your own hostname; without one you get the cloud's default URL | Fine to skip for a demo |
| ~~D6~~ | ~~GitHub repo~~ | **Resolved** — public repo at `geethavenk/vanilaticketingsystem`, CI green | — |
| D7 | **Data retention** | Tickets contain customer messages and uploaded files. How long do you keep them, and who may delete them? | Decide before storing real data |

---

## 4. What I need you to provide

The four CLI logins from [ACCESS.md](ACCESS.md) — run these yourself, they're
interactive:

```bash
gh auth login         # ✅ done — geethavenk
aws configure sso     # or: aws configure
az login
gcloud auth login && gcloud auth application-default login
```

Then fill in `.env.access` (copy it from `.env.access.example`) with the
account, region and project to target, and run:

```bash
make access-check
```

That is read-only. It tells you exactly which account, subscription and
project is live, flags any mismatch against what you typed, and refuses to
run if the file contains anything credential-shaped. Nothing is created
until you approve a plan (`S8`).

Nothing here costs money. Cost starts at the first `terraform apply`, which
needs your explicit go-ahead (`D1` in RULES).

---

## 5. Go-live sequence

Phases 0–1 are done. Phases 2 onward are the plan.

### Phase 0 — application ready ✅

- [x] Lifecycle works end-to-end, verified in a browser
- [x] 141 backend + 51 frontend tests green
- [x] CI runs lint, both suites, migrations from scratch, both images
- [x] Images build and run; `/health` responds

### Phase 1 — close the blockers

- [x] B1 admin bootstrap + role-grant endpoint, with tests
- [x] B2 pagination, server-enforced maximum
- [x] B4 refuse to start with development defaults outside local
- [ ] Decide D1–D7

### Phase 2 — repository and CI

- [x] Pushed to GitHub — `geethavenk/vanilaticketingsystem` (public)
- [x] CI green on the remote: lint, both suites, migrations, both images
- [ ] Protect `main` — require PR and passing CI before merge

### Phase 3 — cloud identity (needs approval: IAM change, `S6`)

- [ ] Create the deploy identity for the chosen cloud: AWS IAM role with a
      GitHub trust policy / Azure federated credential / GCP Workload Identity
      Federation — **no long-lived keys** (`S4`)
- [ ] Scope it to this project's resources only, never account-wide (`I5`)
- [ ] I show you exactly what it grants before creating it

### Phase 4 — infrastructure (needs approval: `terraform apply`, costs money)

- [ ] Write `infra/<cloud>/envs/dev`: VPC/VNet, managed Postgres (private
      only), object storage, secret manager, container service, monitoring
- [ ] Remote state with locking (`I8`)
- [ ] `terraform plan` — I show you the plan and the expected monthly cost
- [ ] You approve, then apply
- [ ] B3 backups enabled, and a restore actually performed into a scratch
      instance

### Phase 5 — first deploy

- [ ] Generate `JWT_SECRET` into the secret manager (you or the pipeline —
      never pasted into chat, `S1`)
- [ ] Deploy pipeline: build image → push → migrate → roll out
- [ ] `alembic upgrade head` against the real database
- [ ] Bootstrap the first admin:
      `ADMIN_EMAIL=… ADMIN_NAME=… ADMIN_PASSWORD=… python -m app.bootstrap_admin`
      with the password injected from the secret manager, never typed
- [ ] `make smoke BASE="https://<env> --confirm"` — must pass (`T9`)
- [ ] Check logs are clean and the health check is green

### Phase 6 — before real customers

- [ ] Verify from a fresh browser: register → raise a ticket with an image →
      admin triages → agent resolves → customer closes
- [ ] Confirm the database and bucket are **not** reachable from the internet
- [ ] Confirm no secret appears in any log line (`S3`)
- [ ] Confirm CORS allows only your real frontend origin
- [ ] Alerting on: health-check failure, 5xx rate, database CPU/connections,
      disk approaching full
- [ ] Someone other than me has run through §5 Phase 6 successfully

---

## 6. Verification gates

Nothing advances past a red gate.

| Gate | Command | Pass condition |
|---|---|---|
| Code | `make check` | lint clean, 141 + 51 tests pass |
| Image | `docker build` both | both succeed, `/health` responds |
| Schema | `alembic upgrade head` | applies from empty, no error |
| Deployed | `make smoke BASE="<url> --confirm"` | every step and every access check passes |
| Network | manual | database/bucket/secret store unreachable from the internet |
| Logs | cloud log view | no stack traces, no secrets |

A deploy that exits zero is not a deploy that works. Report the smoke result
as it actually came out (`D8`).

---

## 7. Rollback

Know this before applying, not after something breaks (`D9`).

| What broke | Undo |
|---|---|
| Bad application version | Roll the container service back to the previous image revision — App Runner / Container Apps / Cloud Run all keep them. Fastest path, seconds. |
| Bad migration | Only safe because migrations are forward-only and non-destructive in one step (`D5`). Deploy the previous image; the extra column is harmless. If data was lost, restore from backup — hence B3. |
| Bad infrastructure change | `terraform apply` the previous commit. Needs approval like any other apply. |
| Leaked credential | Rotate immediately, tell the owner, don't quietly delete the commit (`S5`). |
| Total loss of the environment | Terraform re-apply from a clean state, restore the database from backup, re-bootstrap the admin. This path is only real once B3 has been drilled. |

---

## 8. Day-2 operations

- **Watch:** health-check status, 5xx rate, p95 latency, database connections
  and CPU, storage growth, container restarts.
- **Alert on:** health check failing, sustained 5xx, database near connection
  or disk limits.
- **Routine:** review the untriaged queue (a ticket stuck at `NEW` means
  nobody is triaging — the most likely operational failure of this system),
  check backup success, apply dependency updates through CI.
- **Cost:** the managed database bills continuously; compute scales toward
  zero when idle. Three clouds live at once means three databases. Expect
  roughly $15–30/month per cloud at the smallest sizes — confirm against real
  pricing before you commit, since I have not seen your account's rates.

---

## 9. Gaps I recommend accepting at launch — with eyes open

Reasonable for a small system, but you should choose them rather than discover
them. Revisit each before this carries significant traffic. Full list in
[../SECURITY.md](../SECURITY.md).

- **No rate limiting** on login or ticket creation — brute-force and spam are
  both open. Cheapest mitigation is the cloud's WAF/edge rate limiting rather
  than app code.
- **No account lockout, no MFA**, including for admins. An admin can read
  every customer's tickets, so admin credentials are the crown jewels here.
- **No malware scanning** of uploads. Files are stored and served back to
  staff. Content type and size are validated; contents are not.
- **Tokens in `localStorage`** — XSS-readable. Acceptable only while the app
  renders no user-generated HTML. Ticket messages are rendered as text today;
  if that ever changes, this becomes urgent.
- **No audit log of reads.** Status changes are recorded; who *viewed* a
  ticket is not.
- **`/docs` is publicly reachable** — it exposes the API shape. Endpoints
  still require auth, but consider disabling it outside development.
- **Single environment.** No staging: `dev` is what you get until you ask for
  more (`D7` in RULES).

---

## 10. Sign-off

Go-live needs an explicit yes from you at three points, per the
stop-and-confirm list in [RULES.md](RULES.md). None of them are implied by
having given me access:

1. **IAM creation** — I show what the deploy identity grants; you approve.
2. **`terraform apply`** — I show the plan and the cost; you approve. Every
   time, including the fifth.
3. **Production deploy** — you approve the first rollout to anything carrying
   real customer traffic.

I will not do any of these on inference, and access being available is not
approval (`S6`, `D1`, `D6`).
