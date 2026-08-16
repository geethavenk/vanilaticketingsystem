# Security

## Reporting

Report suspected vulnerabilities privately to the repository owner — not in a
public issue, and not in a PR description.

## What this system holds

Customer support tickets: names, email addresses, free-text messages that may
contain order details, and uploaded files. Attachments in particular can hold
anything a customer chooses to send — treat the bucket as sensitive.

## Controls in place

- Passwords hashed with bcrypt; never logged, never returned by any endpoint.
- JWT bearer auth; the signing key comes from the cloud's secret manager and
  is never committed.
- Every route declares its role, and ownership is re-checked server-side.
  Another customer's ticket returns `404`, not `403`, so IDs can't be
  enumerated by watching status codes.
- Attachments are validated for size and content type on the server, stored
  under generated UUID keys (never a client-supplied filename), and served
  **through the API** so each download re-runs the ownership check. Bucket
  objects are never publicly readable.
- Downloads are sent as `Content-Disposition: attachment` so a file with a
  wrong content type can't execute in the app's origin.
- Databases, secret stores and buckets are private to the cloud network.
- Deploy identities are least-privilege and scoped to this project's
  resources; CI authenticates via OIDC rather than long-lived keys.

## If a credential leaks

Stop, tell the owner, and rotate it. Deleting the commit or the message is not
rotation. See `S5` in [docs/RULES.md](docs/RULES.md).

## Known gaps

Deliberate, given the size of the system — worth revisiting before this
carries real customer traffic:

- No rate limiting on login or ticket creation.
- No account lockout or MFA.
- No malware scanning of uploaded files.
- No audit log of *reads* — only status changes are recorded.
- Access tokens are held in `localStorage`, which is XSS-readable. Acceptable
  only while the app ships no user-generated HTML; revisit if that changes.
