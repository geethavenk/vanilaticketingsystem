# Rules

Binding rules for anyone — human or Claude — writing code, building
infrastructure, deploying, or touching credentials for this project.
`CLAUDE.md` points here; this file is the detail behind the summary.

**These are hard rules.** They are not defaults to weigh against convenience.
A rule is only set aside when the project owner explicitly says so for a
specific case, in that moment — not inferred from a general "go ahead," not
carried over from a previous approval, not assumed because it would be faster.
If a rule seems wrong, say so and get it changed here first; don't route
around it silently.

Each rule has an ID (`C1`, `I2`, …) so it can be cited in review and in
commit messages.

---

## 1. Hard rules — writing code

**C1. No AI/LLM anywhere in the product.** Categorization, priority,
assignment, and resolution are human actions through the admin UI. Never add
auto-classification, auto-routing, suggested replies, or similar. This is the
defining constraint of the project; a request that implies it ("make triage
smarter") gets clarified, not interpreted.

**C2. Keep it vanilla.** Backend is FastAPI + SQLAlchemy + Pydantic +
Alembic. Frontend is React + a router + plain `fetch`. Adding any other
runtime dependency — a state library, an ORM layer, a component framework, a
task queue — requires explicit approval first. Standard dev tooling (linter,
formatter, test runner) does not.

**C3. All ticket state transitions go through one function.** That function
lives in `backend/app/services/` and writes a `status_history` row in the
same database transaction as the status change. No route handler, script,
migration, or test helper ever writes `tickets.status` directly.

**C4. Illegal transitions are rejected in code, not just in the UI.** The
allowed transition map is defined once, server-side, and enforced there. The
frontend hiding a button is not enforcement.

**C5. Authorization is checked server-side on every route.** Every endpoint
declares which roles may call it and, where relevant, that the caller owns
the ticket. A customer must never be able to read or act on another
customer's ticket by guessing an ID.

**C6. Cloud-specific code lives only in the storage adapter.** One interface
in `backend/app/storage/base.py`; `S3Storage` / `BlobStorage` / `GCSStorage`
implement it. No `if cloud == "aws"` branching anywhere else in the backend.

**C7. No secrets, connection strings, endpoints, bucket names, or account
IDs in source.** All of it comes from environment variables. Committing any
of these — even to a branch, even temporarily — is a credential incident and
triggers rule `S5`.

**C8. Uploads are validated server-side.** Content-type allowlist, maximum
size, and a generated storage key. Never trust a client-supplied filename as
a storage path, and never serve an attachment back to a user who wouldn't
pass `C5` for its ticket.

**C9. Code ships with its tests.** State-machine transitions, role checks,
and upload validation are non-negotiable (see §5); other code is tested by
judgment. "I'll add tests later" is not an accepted state for a merge.

**C10. Never commit credentials or Terraform state.** `.gitignore` covers
`*.tfstate*`, `*.tfvars` (except `*.tfvars.example`), `.env*` (except
`.env.example`), and any key/credential file — and it does so *before* the
first commit that touches `infra/`.

**C11. Don't rewrite shared history.** No force-push, no history rewriting,
no branch or tag deletion without being asked. Small conventional commits;
PRs for anything non-trivial once `main` is protected.

---

## 2. Hard rules — building infrastructure

**I1. Terraform is the only way infrastructure is created.** No console
click-ops, no imperative `aws`/`az`/`gcloud` create commands to stand
something up. If it exists in a cloud account for this project, it exists in
Terraform. Read-only CLI calls (describe, list, logs) are always fine.

**I2. If drift is found, reconcile it — don't paper over it.** Something that
exists but isn't in state gets imported or destroyed deliberately, with the
owner told which. Never edit `.tfstate` by hand.

**I3. Same architecture across the three clouds; only the provider layer
differs.** A resource that exists on one cloud and has no counterpart on the
others needs a reason recorded in `ARCHITECTURE.md`. The clouds are meant to
stay comparable, not drift into three different systems.

**I4. Databases, secret stores, and storage buckets are never publicly
reachable.** Private subnet / VNet / VPC-network only, reached through the
cloud's private connectivity. A publicly-accessible database is never an
acceptable shortcut, including in `dev`.

**I5. Least privilege, scoped to this project.** Every role, service account,
and managed identity gets only the permissions this app needs on its own
resources. Never attach account-wide admin, `*` actions, or an
owner/`roles/editor`-tier role, even temporarily to unblock something.

**I6. Encryption on by default.** At rest for the database and buckets, TLS
in transit. Don't disable either to make something work.

**I7. Everything is tagged/labeled** with project, environment, and
`managed-by=terraform`, so resources are attributable and cleanly
destroyable.

**I8. Remote state with locking, per cloud per environment.** Local state is
acceptable only for throwaway experimentation that is destroyed the same
session. State backends are versioned so a bad apply is recoverable.

**I9. Prefer the cheapest thing that works.** Smallest instance sizes,
scale-to-zero compute, no multi-AZ/geo-redundancy, no provisioned capacity
in `dev`. Cost increases are a decision for the owner, not an implementation
detail (see `D6`).

---

## 3. Hard rules — deploying

**D1. `terraform apply` and `terraform destroy` always require explicit
confirmation, every time.** The full `plan` output is shown first, with
creates/changes/**destroys** called out and cost implications stated. There is
no "already approved" for a later apply — approval is per-apply. Standing
access never implies standing approval.

**D2. Never run `terraform destroy` — or delete a database, bucket, or its
contents — on inference.** Only on an unambiguous, current instruction naming
what is being destroyed. "Clean this up" is not that instruction; ask.

**D3. Nothing is deployed from a working tree that isn't committed and
pushed.** What ran in a cloud must be identifiable by commit SHA. No
deploying local uncommitted changes.

**D4. Deploys are manually triggered** (`workflow_dispatch`) per cloud, and
CI (lint + tests) must be green first. Auto-deploy-on-merge stays off until
the owner turns it on for a specific cloud.

**D5. Migrations run before the new app version is live, and are
forward-only.** Never destructive in a single step — a column drop is a
separate, later migration after the code that used it is gone. Verify a
restore path exists before any migration that can lose data.

**D6. Anything that newly costs money needs approval before it happens.** A
new managed service, a resized instance, a second cloud stood up alongside
the first, anything leaving a free tier. State the expected monthly cost when
asking.

**D7. `dev` first, and only `dev`.** No `staging` or `prod` environment
exists until `dev` works end-to-end on at least one cloud and the owner asks
for the next one. Deploying to anything production-labeled is always
confirmed, never routine.

**D8. Verify after deploying, and report honestly.** Run the smoke test,
check the service is actually serving and the logs are clean. If it failed or
was only partly applied, say exactly that with the output — never report a
deploy as successful because the command exited zero.

**D9. Know the rollback before applying.** For any deploy or apply, be able
to state how it gets reverted. If there isn't a rollback path, that fact goes
to the owner before proceeding, not after something breaks.

---

## 4. Hard rules — touching credentials

The access mechanism itself — four CLI logins on the owner's machine, nothing
copied anywhere — is in [ACCESS.md](ACCESS.md). These are the rules that
govern it.

**S1. Never ask for, accept, or repeat a credential in conversation.** No
access keys, passwords, connection strings, tokens, or service-account JSON
pasted into chat — in either direction. Authentication happens through the
CLI logins in ACCESS.md, which the owner runs. If a credential appears in
chat anyway, `S5` applies.

**S2. Never write a credential to a file in this repo,** including `.env`,
test fixtures, comments, and example files. `.env.example` contains keys with
empty or obviously-fake values only.

**S3. Never print a secret's value.** Reading a secret to inject it into a
deploy is fine; echoing it to the terminal, into logs, into an error message,
or into a commit is not. Redact when showing config. Assume terminal output
is recorded.

**S4. Prefer short-lived, federated identity over static keys.** OIDC —
GitHub↔AWS IAM role, Azure federated credential, GCP Workload Identity
Federation. Creating a long-lived access key or service-account key requires
explicit approval and a stated reason why federation won't work.

**S5. Treat any exposed credential as compromised.** If a secret is committed,
logged, pasted into chat, or otherwise leaked: stop, tell the owner
immediately and plainly, and rotate. Never quietly delete the commit or the
message and move on — removal is not rotation, and the owner needs to know it
happened.

**S6. Every IAM/RBAC change requires approval before it is made.** New roles,
new bindings, widened permissions, new service accounts or app registrations
— show exactly what it grants and why that scope, then wait. This holds even
mid-deploy with something blocked on a missing permission: the correct move
is to stop and ask, never to widen a role to get unstuck.

**S7. Credentials are used only for this project.** Access granted here is
scoped to this system's resources. Never use it to read, modify, or enumerate
unrelated resources in the owner's accounts, and never act on another
project's infrastructure because the credentials happen to allow it.

**S8. Confirm which account before acting.** Before any operation with side
effects, verify the active AWS account, Azure subscription, and GCP project
are the intended ones, and say which. Credentials pointing at an unexpected
account is a stop-and-ask, not something to work around.

**S9. Never weaken security to unblock work.** Opening a security group to
`0.0.0.0/0`, making a bucket public, disabling TLS verification, committing a
key "just to test," granting a broader role temporarily — none of these are
acceptable stopgaps, even with intent to revert. Stop and ask instead.

---

## 5. Hard rules — testing

Coverage percentage is not a goal and is never the reason to write a test.
The goal is that the ticket lifecycle and its permission checks cannot break
silently — those are the parts where a regression is invisible until a real
customer sees another customer's ticket.

**T1. Three things always have tests, both the allowed and the rejected
case:** state transitions (`C3`, `C4`), role/ownership authorization on every
route (`C5`), and attachment validation (`C8`). A change touching any of
these without tests is incomplete, not "to be tested later."

**T2. Tests run against real PostgreSQL,** the same engine and major version
as the deployed environments — via Docker locally and a service container in
CI. Never SQLite as a stand-in; the behavior differences (constraints, types,
transactional DDL) are exactly where lifecycle bugs hide.

**T3. No network or cloud calls in the test suite.** The storage adapter is
faked through its interface (`C6` exists partly to make this possible). Tests
must pass with no cloud credentials present at all — if a test needs real AWS
to run, it belongs in the smoke test (`T9`), not the suite.

**T4. Tests are deterministic.** No `sleep`, no dependence on wall-clock time
or ordering, no shared mutable state between tests, no reliance on another
test having run first. Each test creates the data it needs and cleans up.
A test that fails intermittently is treated as a failing test, not noise.

**T5. Never weaken a test to get green.** Deleting an assertion, adding
`skip`/`xfail`, loosening a matcher, or lowering a threshold to make CI pass
is prohibited. Either fix the code, or change the test deliberately and say
in the commit message why the old expectation was wrong.

**T6. Every bug fix ships with a regression test** that fails before the fix
and passes after. Verify it fails first — a regression test that never failed
proves nothing.

**T7. Tests never touch real or production data.** Fixtures and seed data
only, in a disposable database. Never point a test run at a deployed
environment's database, and never copy real customer data into fixtures.

**T8. CI is the gate, and it must be genuinely green.** Lint, type checks,
backend tests, frontend tests, and `terraform fmt -check` + `validate` all
pass before merge and before any deploy (`D4`). Never merge or deploy with a
red or skipped-because-broken CI, and never disable a check to unblock.

**T9. Every deploy is followed by the smoke test** against the deployed
environment — create a ticket, triage it, assign it, resolve it, confirm the
customer-facing status reflects it. This is the check that the thing actually
works in that cloud, and it's separate from the unit suite. Report the real
result (`D8`).

**T10. Terraform is code and gets checked like code.** `fmt -check`,
`validate`, and a `plan` that runs clean in CI. A plan that errors or shows
unexpected destroys is a failure to investigate, not a warning to scroll past.

**T11. Frontend testing stays proportionate.** Component tests for the
ticket-creation form, the triage form, and the status view — the three places
where a silent break costs a real user. Not every component needs a test;
these three do.

---

## 6. The stop-and-confirm list

Regardless of any general "go ahead," "autonomous mode," or prior approval,
these always stop and get explicit confirmation, with a plan shown first:

| Action | Rule |
|---|---|
| `terraform apply` / `destroy`, or any equivalent CLI/console mutation | `D1`, `I1` |
| Deleting or rotating a secret; deleting a database, bucket, or contents | `D2` |
| Any IAM / RBAC / service-account / permission change | `S6` |
| Creating a long-lived cloud key | `S4` |
| Anything that newly costs money, or increases cost | `D6`, `I9` |
| Deploying to anything production-labeled; merging to `main` | `D4`, `D7` |
| Adding a runtime dependency | `C2` |
| Standing up a second or third cloud alongside the first | `D6`, `I3` |
| Disabling, skipping, or weakening a test or a CI check | `T5`, `T8` |

**What "autonomous mode" actually means here:** implementation work does not
stop to ask permission — writing app code and Terraform, running
`terraform plan`, running tests and migrations locally, reading logs and
metrics, iterating on CI config, opening branches and PRs. It does *not* mean
irreversible or billable changes happen unattended. The distinction is
whether an action is cheap to undo, not whether the credentials permit it.

**When a rule and an instruction conflict,** surface the conflict rather than
silently picking one. The owner may well want the rule overridden — that's
their call to make knowingly, and it should end with this file being updated.
