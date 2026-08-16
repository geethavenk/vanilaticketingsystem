# Architecture

## 1. Ticket lifecycle

```
   customer                triage admin           team/agent            customer
      │                         │                      │                    │
      │ create ticket           │                      │                    │
      ├────────────────────────►│                      │                    │
      │                      NEW│                      │                    │
      │                         │ categorize + set      │                    │
      │                         │ priority + assign team│                    │
      │                         ├─────────────────────►│                    │
      │                      TRIAGED ──► ASSIGNED       │                    │
      │                         │                       │ pick up work       │
      │                         │                    IN_PROGRESS             │
      │                         │                       │ resolve            │
      │                         │                    RESOLVED                │
      │                         │                       │ notify requester   │
      │                         │                       ├───────────────────►│
      │                         │                       │                    │ confirm / reopen
      │                         │                       │◄───────────────────┤
      │                         │                    CLOSED  (or REOPENED)   │
```

States: `NEW → TRIAGED → ASSIGNED → IN_PROGRESS → RESOLVED → CLOSED`, with a
`REOPENED` transition back to `ASSIGNED` if the customer isn't satisfied.
Every transition is written to an audit trail (`status_history`) with actor,
timestamp, and from/to status.

Roles:
- **Requester** — any customer of the e-commerce app. Creates tickets, adds
  messages/attachments, views status, gets notified on resolution.
- **Triage admin** — categorizes a new ticket, sets priority, assigns it to a
  team (and optionally a specific agent).
- **Team/department agent** — works assigned tickets, exchanges messages and
  files with the requester, updates status.
- **Admin** — superset of the above; manages categories, teams, and users.

For v1, "triage admin" and "team/department agent" can be the same generic
`admin`/`agent` role wearing different hats — the UI just needs an unassigned
queue (for triage) and a "my team's tickets" queue (for resolution). Splitting
into distinct roles is a config change, not an architecture change.

## 2. Data model

```
users            id, email, name, password_hash, role[customer|agent|admin], team_id?, created_at
teams            id, name                                   (e.g. "Payments", "Shipping", "Returns")
categories       id, name                                   (e.g. "Order issue", "Payment", "Account")
tickets          id, requester_id, category_id, team_id?, assignee_id?,
                 priority[low|medium|high|urgent]?, status, subject, created_at, updated_at
messages         id, ticket_id, sender_id, body, created_at
attachments      id, message_id, file_key, filename, content_type, size_bytes
status_history   id, ticket_id, from_status, to_status, changed_by, changed_at
```

- `priority` and `team_id`/`assignee_id` are null until triage happens.
- Attachments are stored in object storage (S3 / Blob / GCS); the DB only
  holds the key/metadata.
- **Uploads and downloads both go through the API**, not through presigned
  URLs. This was planned as presigned but built the simpler way, deliberately:
  routing through the API means one code path for local and all three clouds,
  server-side validation of size and content type is unavoidable rather than
  best-effort, and — the deciding reason — a download can enforce the same
  ownership check as the rest of the ticket, so a bucket object is never
  readable by anyone holding a URL. Storage keys are server-generated UUIDs;
  a client filename is kept only as a display label. Revisit presigned uploads
  if large files ever become a requirement.
- `status_history` is the source of truth for "what happened when" and is
  what powers the customer-facing status view.

## 3. API surface (FastAPI, indicative)

As built. All routes are served under `/api/v1`; `/health` is unversioned
because the container platform calls it, not clients.

```
POST   /auth/register                    # customer signup (always role=customer)
POST   /auth/login                       # JWT issuance (OAuth2 password form)
GET    /auth/me                          # current user

POST   /tickets                          # create ticket — multipart: subject, body, category_id, files[]
GET    /tickets                          # list — customer sees own; staff see queue
                                         #   ?untriaged=true  ?mine=true  ?status=...
GET    /tickets/{id}                     # detail incl. messages, attachments, history
POST   /tickets/{id}/messages            # reply — multipart: body, files[]  (either side)
PATCH  /tickets/{id}/triage              # ADMIN: category + priority + team (NEW -> TRIAGED -> ASSIGNED)
PATCH  /tickets/{id}/assign              # ADMIN: set assignee (no status change)
PATCH  /tickets/{id}/status              # staff: IN_PROGRESS / RESOLVED
                                         # requester: CLOSED / REOPENED
GET    /tickets/{id}/attachments/{aid}   # download, gated by the same ownership check

GET    /categories                       # any signed-in user
GET    /teams                            # any signed-in user
GET    /agents                           # staff only — customers never see the agent list
GET    /health                           # liveness probe for the container platform
```

Auth: JWT bearer tokens, role checks per route (`customer`, `agent`, `admin`).
No AI/automation anywhere in this path — every categorize/assign/resolve
action is a human clicking a button in the admin UI.

## 4. Frontend

Single React app, role-aware routing:
- `/` `/tickets/new` `/tickets/:id` — customer portal (create, view, reply).
- `/admin/queue` — unassigned tickets → triage form (category, priority, team).
- `/admin/tickets/:id` — agent workspace (message thread, status control).

Kept as one app for a system this size; split into two deployables later only
if the admin surface grows enough to warrant it.

## 5. Cloud infrastructure (per the target matrix)

One Terraform root module per cloud under `infra/<cloud>/`, same logical
architecture, different services:

| Concern     | AWS                          | Azure                        | GCP                     |
|-------------|-------------------------------|-------------------------------|--------------------------|
| Compute     | ECS Fargate / App Runner      | Azure Container Apps          | Cloud Run                |
| Storage     | S3                             | Azure Blob Storage             | Cloud Storage             |
| Database    | RDS (Postgres)                | Azure Database for PostgreSQL | Cloud SQL (Postgres)      |
| Secrets     | Secrets Manager                | Key Vault                      | Secret Manager             |
| Monitoring  | CloudWatch                     | Azure Monitor                  | Cloud Monitoring           |
| Network     | VPC                             | VNet                            | VPC Network                 |
| IAM         | IAM (least-privilege roles)    | Entra ID + Azure RBAC           | Cloud IAM                    |
| IaC         | Terraform                       | Terraform                        | Terraform                     |
| CI/CD       | GitHub Actions                  | GitHub Actions                   | GitHub Actions                 |

Shape per cloud, same for all three:

```
Internet ──► (App Runner / Container Apps / Cloud Run: frontend static + FastAPI backend)
                        │
                        ├──► managed Postgres (private subnet/VNet/VPC only)
                        ├──► object storage bucket (attachments, presigned URLs)
                        └──► secrets manager (DB creds, JWT signing key)
             all three behind the cloud's native network boundary (VPC/VNet/VPC-Network);
             DB and secrets are never publicly reachable.
```

Each cloud gets its own Terraform state, its own GitHub Actions workflow
(`deploy-aws.yml`, `deploy-azure.yml`, `deploy-gcp.yml`), and its own set of
GitHub Environment secrets for cloud credentials — see
[RULES.md](RULES.md) for how access and deploys are gated.

Standing up all three simultaneously is not required for v1 to work — the
app only needs one cloud running at a time to be useful. Multi-cloud is about
the pipelines being able to target any of the three, not about paying for
three live environments unless that's explicitly wanted.
