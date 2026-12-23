#!/bin/sh
set -e
alembic upgrade head
python -m app.rbac.cli sync-permissions
exec "$@"
