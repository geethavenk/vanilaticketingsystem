# Skills plan

Claude Code skills to build once the codebase exists, so repeated operations
(deploy, provision, run locally) are packaged and consistent instead of
reinvented in conversation each time. Each entry below becomes a real
`.claude/skills/<name>/SKILL.md` — this file is the spec for that, not the
implementation.

None of these exist yet. They get built after CLAUDE.md / ARCHITECTURE.md /
RULES.md are approved and there's actual app + Terraform code for them to
operate on.

## `run-local`
Start backend (FastAPI + local Postgres via Docker Compose) and frontend
(Vite dev server) together, seed a couple of demo tickets/categories/teams,
print the URLs. Used to sanity-check a change before it goes anywhere near a
cloud.

## `provision-<cloud>` (aws / azure / gcp)
Run `terraform plan` for `infra/<cloud>/envs/dev`, show the plan, and only on
explicit confirmation run `apply`. Never auto-applies — this wraps RULES.md
stop-and-confirm requirement so it's structural, not something to remember
each time.

## `deploy-<cloud>` (aws / azure / gcp)
Build + push the backend/frontend images (or app bundle, for App
Runner/Container Apps/Cloud Run's source-deploy paths), run DB migrations
against the target environment, then update the compute service to the new
version. Assumes infra already provisioned via `provision-<cloud>`. Reads
target environment (`dev` only, initially) as an argument.

## `db-migrate`
Wraps Alembic: generate a migration from model changes, or apply pending
migrations to a target environment's database. Cloud-agnostic — takes a
connection string sourced from the environment's secret manager, doesn't
care which cloud it's talking to.

## `cloud-status`
Read-only: for a given cloud + environment, report compute service health,
recent deploy, DB status, and last N error-level log lines (CloudWatch /
Azure Monitor / Cloud Monitoring). No mutating actions — this is the "what's
actually running right now" check.

## `ticket-smoke-test`
End-to-end check against a running environment (local or deployed): create a
ticket via the API, triage it, assign it, transition it to resolved, confirm
the customer-facing status reflects it. Used after every deploy as a fast
"did this actually work" gate — not a substitute for the real test suite.

---

Naming convention: cloud-specific skills are suffixed with the provider
(`-aws`/`-azure`/`-gcp`) rather than taking a `--cloud` argument, since the
underlying commands (Terraform working dir, CLI tool, credential source)
differ enough per cloud that three small skills are clearer than one skill
branching internally three ways.
