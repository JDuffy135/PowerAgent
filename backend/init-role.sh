#!/bin/sh
set -eu
export APP_PASSWORD="$(cat /run/secrets/app_password)"
psql -v ON_ERROR_STOP=1 --username postgres --dbname "$POSTGRES_DB" <<'SQL'
\getenv password APP_PASSWORD
CREATE ROLE poweragent LOGIN PASSWORD :'password';
GRANT CONNECT ON DATABASE poweragent TO poweragent;
SQL
