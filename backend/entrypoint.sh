#!/bin/sh
# Container entrypoint: migrate, ensure an admin exists, then serve.
#
# The first admin has to be created from inside the VPC — the database is not
# reachable from anywhere else, deliberately — and App Runner gives no shell.
# So it happens here, on boot.
#
# This is safe to run every time: bootstrap_admin refuses once any admin
# exists (exit 1), so only the very first boot of a fresh database creates
# one. A genuine configuration error (exit 2) still stops the container,
# rather than being swallowed and leaving a system nobody can triage in.
set -e

echo "==> Applying migrations"
alembic upgrade head

if [ -n "${ADMIN_EMAIL:-}" ]; then
  echo "==> Ensuring an admin exists"
  set +e
  python -m app.bootstrap_admin
  rc=$?
  set -e
  case "$rc" in
    0) : ;;                                    # created
    1) echo "    admin already exists — nothing to do" ;;
    *) echo "    admin bootstrap misconfigured"; exit "$rc" ;;
  esac
else
  echo "==> ADMIN_EMAIL not set; skipping admin bootstrap"
fi

echo "==> Starting"
exec uvicorn app.main:app --host 0.0.0.0 --port "${PORT:-8000}"
