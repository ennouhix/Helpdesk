#!/bin/sh
set -e

echo "Attente de la base de données..."
python - <<'PY'
import os, time, sys
import psycopg
for i in range(60):
    try:
        psycopg.connect(
            dbname=os.environ.get("POSTGRES_DB", "helpdesk"),
            user=os.environ.get("POSTGRES_USER", "helpdesk"),
            password=os.environ.get("POSTGRES_PASSWORD", "helpdesk"),
            host=os.environ.get("POSTGRES_HOST", "db"),
            port=os.environ.get("POSTGRES_PORT", "5432"),
        ).close()
        sys.exit(0)
    except Exception:
        time.sleep(1)
print("Base de données indisponible", file=sys.stderr)
sys.exit(1)
PY

python manage.py migrate --noinput
python manage.py collectstatic --noinput >/dev/null
exec "$@"
