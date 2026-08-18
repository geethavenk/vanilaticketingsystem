# Access setup — the single point

You asked for one place to grant access to GitHub + AWS + Azure + GCP, after
which work proceeds without re-asking for credentials. This is that setup.

**The single point is your local machine's CLI sessions.** You authenticate
four CLIs once, on your laptop. From then on I use those already-authenticated
sessions for every cloud operation. You never paste a key, token, or password
into chat, into a file, or into this repo — and there's nothing to leak,
because no credential is ever copied anywhere.

This is deliberately better than handing over keys: the sessions live in your
OS keychain / CLI config under your control, you can revoke any of them
instantly (`gh auth logout`, `aws sso logout`, `az logout`,
`gcloud auth revoke`), and they expire on their own.

## One-time setup

Run these yourself — they're interactive browser logins, so I can't run them
for you. In this session you can prefix any of them with `!` to run it right
here and have the output land in our conversation.

```bash
# 1. GitHub
gh auth login              # choose: GitHub.com → HTTPS → login with browser

# 2. AWS   (SSO/Identity Center preferred; falls back to access keys if that's what you have)
aws configure sso          # or: aws configure
aws sts get-caller-identity        # verify

# 3. Azure
az login
az account show                    # verify; `az account set -s <sub>` if multiple

# 4. GCP
gcloud auth login
gcloud auth application-default login    # needed for Terraform
gcloud config set project <your-project-id>
```

Tell me when those are done and I'll verify all four from my side with the
read-only identity checks (`gh auth status`, `aws sts get-caller-identity`,
`az account show`, `gcloud auth list`) and report exactly which account,
subscription, and project I'm seeing. If any of them points somewhere you
didn't expect, that's the moment to catch it — before any infrastructure
exists.

## Telling me which account to use

The CLI logins say *who* you are. `.env.access` says *where* to build —
account, region, project — so a deploy lands where you intended:

```bash
cp .env.access.example .env.access   # fill in the blanks
make access-check                    # read-only, changes nothing
```

`.env.access` is gitignored and must never be committed; the `.example` is the
only version-controlled copy. **It holds identifiers, never credentials** —
no passwords, access keys, service-account JSON or connection strings. Those
stay in each cloud's secret manager (`S1`, `S2`). `make access-check` refuses
to run if it spots a credential-shaped value, and compares what you typed
against the account you are actually logged into — catching the "deployed to
the wrong account" mistake before anything is created (`S8`).

## What I can then do without asking again

Everything routine, per [RULES.md](RULES.md): write app code and
Terraform, run `terraform plan`, run tests and migrations locally, read logs
and metrics from all three clouds, create and iterate on GitHub Actions
workflows, open branches and PRs.

## What still stops for your confirmation

Unchanged from the stop-and-confirm list in [RULES.md](RULES.md), and this is
the part that access
setup does *not* pre-approve: `terraform apply`/`destroy`, any IAM/RBAC
change, deleting or rotating secrets, deleting a database/bucket/its
contents, merging to `main`, deploying to anything production-labeled, and
anything that starts costing money in a new way. Each of those gets a plan
shown to you first, every time.

I've made that split deliberately rather than treating "autonomous" as
"unattended" — the failure mode of the alternative is a `terraform destroy`
or an IAM change nobody saw coming, and unlike a bad line of code, those
aren't cheap to undo.

## CI/CD credentials (later, not now)

GitHub Actions can't use your laptop's sessions, so the pipelines need their
own identity. When we get to building them, the plan is **OIDC federation**,
bootstrapped from the access above — an AWS IAM role with a GitHub trust
policy, an Azure federated credential on an app registration, and a GCP
Workload Identity Federation pool. That means **no long-lived cloud keys
stored in GitHub at all**; each workflow run mints a short-lived token scoped
to this project's resources.

Creating those three identities is an IAM change, so it follows the
confirmation rule above — I'll show you exactly what each one grants before
anything is created.

## Cost note

Nothing in this setup costs anything. Cost starts at the first
`terraform apply`, which needs your explicit go-ahead. Worth knowing up
front: the managed databases (RDS / Azure Database for PostgreSQL / Cloud
SQL) are the meaningful line item on all three clouds — the compute
(App Runner / Container Apps / Cloud Run) scales toward zero when idle, but a
database instance bills continuously once it exists. Running all three clouds
simultaneously means paying for three databases. See
[ARCHITECTURE.md](ARCHITECTURE.md) §5 — one cloud at a time is enough for
this to be a working system, and I'd suggest starting with exactly one.
