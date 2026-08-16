"""End-to-end smoke test against a running environment.

Drives a real ticket through the whole process — raise, triage, assign, work,
resolve, close — then checks the access rules hold. Run after every deploy
(RULES.md T9); it is not a substitute for the unit suites.

    python scripts/smoke_test.py [base_url]

Requires the demo users to exist (`make seed`). Never point it at an
environment holding real customer data (T7).
"""

import os
import sys

import httpx

BASE = sys.argv[1] if len(sys.argv) > 1 else os.getenv("SMOKE_BASE_URL", "http://localhost:8000")
API = f"{BASE}/api/v1"
PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 32

c = httpx.Client(base_url=API, timeout=30)
failures = []


def check(label, actual, expected):
    ok = actual == expected
    print(f"  {'PASS' if ok else 'FAIL'}  {label}: {actual} (expected {expected})")
    if not ok:
        failures.append(label)


def login(email):
    r = c.post("/auth/login", data={"username": email, "password": "demo1234"})
    r.raise_for_status()
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


cust = login("customer@example.com")
agent = login("agent@example.com")
admin = login("admin@example.com")
print("logged in as customer, agent, admin")

cat = c.get("/categories", headers=cust).json()[0]
team = c.get("/teams", headers=admin).json()[0]

# 1. Customer raises a ticket with an image.
r = c.post(
    "/tickets",
    headers=cust,
    data={"subject": "Order #4471 never arrived", "body": "Tracking never updated.",
          "category_id": cat["id"]},
    files={"files": ("screenshot.png", PNG, "image/png")},
)
r.raise_for_status()
t = r.json()
tid = t["id"]
print(f"\n1. raised ticket #{tid}")
print(f"   status={t['status']}  attachments={len(t['messages'][0]['attachments'])}")

# 2. It shows in the untriaged queue.
queue = c.get("/tickets?untriaged=true", headers=admin).json()
print(f"\n2. admin untriaged queue: {len(queue)} ticket(s)")

# 3. Admin triages.
t = c.patch(
    f"/tickets/{tid}/triage",
    headers=admin,
    json={"category_id": cat["id"], "priority": "high", "team_id": team["id"]},
).json()
print(f"\n3. triaged -> status={t['status']} priority={t['priority']} team={t['team']['name']}")

# 4. Admin assigns an agent.
agent_user = [u for u in c.get("/agents", headers=admin).json() if u["role"] == "agent"][0]
t = c.patch(f"/tickets/{tid}/assign", headers=admin, json={"assignee_id": agent_user["id"]}).json()
print(f"\n4. assigned to {t['assignee']['name']}")

# 5. Agent works it, replies with a file, resolves.
c.patch(f"/tickets/{tid}/status", headers=agent, json={"status": "IN_PROGRESS"})
c.post(
    f"/tickets/{tid}/messages",
    headers=agent,
    data={"body": "Replacement shipped, label attached."},
    files={"files": ("label.pdf", b"%PDF-1.4 fake", "application/pdf")},
)
t = c.patch(
    f"/tickets/{tid}/status", headers=agent,
    json={"status": "RESOLVED", "note": "replacement shipped"},
).json()
print(f"\n5. agent resolved -> status={t['status']}, {len(t['messages'])} messages")

# 6. Customer downloads the agent's attachment.
agent_attachment = t["messages"][1]["attachments"][0]
r = c.get(f"/tickets/{tid}/attachments/{agent_attachment['id']}", headers=cust)
print(f"\n6. customer downloaded '{agent_attachment['filename']}' -> HTTP {r.status_code}, {len(r.content)} bytes")

# 7. Customer closes it.
t = c.patch(f"/tickets/{tid}/status", headers=cust, json={"status": "CLOSED"}).json()
print(f"\n7. customer closed -> status={t['status']}")
print("   audit trail: " + " -> ".join(h["to_status"] for h in t["history"]))

# --- security checks ---
print("\nSecurity checks:")
stranger_token = c.post(
    "/auth/register",
    json={"email": "stranger@example.com", "name": "Stranger", "password": "pw12345678"},
)
if stranger_token.status_code != 200:  # already exists from a previous run
    stranger_token = c.post(
        "/auth/login", data={"username": "stranger@example.com", "password": "pw12345678"}
    )
stranger = {"Authorization": f"Bearer {stranger_token.json()['access_token']}"}

check("stranger reads another's ticket",
      c.get(f"/tickets/{tid}", headers=stranger).status_code, 404)
check("stranger downloads another's attachment",
      c.get(f"/tickets/{tid}/attachments/{agent_attachment['id']}", headers=stranger).status_code, 404)
check("customer tries to triage",
      c.patch(f"/tickets/{tid}/triage", headers=cust,
              json={"category_id": cat["id"], "priority": "low", "team_id": team["id"]}).status_code, 403)
check("agent tries to triage (admin-only)",
      c.patch(f"/tickets/{tid}/triage", headers=agent,
              json={"category_id": cat["id"], "priority": "low", "team_id": team["id"]}).status_code, 403)
check("unauthenticated ticket list", c.get("/tickets").status_code, 401)
check("customer lists agents", c.get("/agents", headers=cust).status_code, 403)
check("illegal transition (closed -> resolved)",
      c.patch(f"/tickets/{tid}/status", headers=agent, json={"status": "RESOLVED"}).status_code, 409)

r = c.post("/tickets", headers=cust,
           data={"subject": "bad file", "body": "x", "category_id": cat["id"]},
           files={"files": ("evil.sh", b"#!/bin/sh\nrm -rf /", "application/x-sh")})
check("disallowed file type upload", r.status_code, 415)

print("\n" + ("ALL CHECKS PASSED" if not failures else f"FAILURES: {failures}"))
sys.exit(1 if failures else 0)
