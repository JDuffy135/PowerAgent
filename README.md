# PowerAgent development

Phase 02 adds a versioned PostgreSQL schema with pgvector to the local HTTPS development stack. Use synthetic data only. Authentication, user-facing record operations and models are still pending.

## Quick check

From the repository root on Ubuntu, use Bash, Docker Engine with daemon access, Compose v2, Buildx, Python 3.11+, OpenSSL and curl. The first build needs internet access. Node and the Python application dependencies install inside the images.

```sh
docker info
docker compose config --quiet
scripts/smoke
scripts/test-db
```

The smoke test creates a random Compose project, loopback port, credentials and volumes. It checks the frontend bundle, API, internal worker and PostgreSQL, removes and recreates the containers, then checks the same database cluster, uploaded probe and certificate authority. It removes its own containers, project images and volumes on exit.

The database suite uses a second independent project. It tests upgrades, a real isolated restore, failure and rollback paths, ownership, revisions and quantity precision. Expected refusals include a deliberately conflicting table and a changed migration checksum.

## Keep a development installation

```sh
# Once, in a fresh workspace
cp .env.example .env
scripts/init-dev
docker compose build api
docker compose up -d --wait db
scripts/migrate
docker compose up -d --build --wait
docker compose exec -T proxy cat /data/caddy/pki/authorities/local/root.crt > .private/root.crt
curl --cacert .private/root.crt https://localhost:8443/api/health
```

The API returns `{"status":"ok"}`. For browser testing trust only the exported public root in a dedicated development browser profile, then open [PowerAgent](https://localhost:8443). Adjust the port if you changed HTTPS_PORT. Keep the CA private key in the certificates volume. Never bypass certificate verification.

```sh
docker compose ps
docker compose down
docker compose up -d --wait
```

Use `--build` again after code changes. Stop with `docker compose down`. Keep the same project name, owner-only `.private` directory and external volumes. The default volumes are `poweragent_database`, `poweragent_uploads` and `poweragent_certificates`. Normal startup requires all three. If any are missing, check the Docker context and storage before continuing. Never initialize a replacement to recover existing data.

Caddy serves local assets and proxies only the API. Only loopback HTTPS is published. The local database comes from the default Compose override. The backend network is internal. Remote database connectivity, encrypted deployment storage and trusted home-network access remain for later deployment work. See the [design index](Table-of-Contents.md) and [phase tracker](STATUS.md).

## Schema upgrades

Run commands from the repository root on the Ubuntu host. The migration tool supports the local Compose database. Normal startup checks the migration history, required tables and extension. It never applies schema changes.

For a Phase 01 installation with an empty database, keep its credentials and volumes. Start with the following commands. When upgrading a later installation, first let any active work reach a saved point. Keep all writers stopped until the upgrade finishes.

```sh
docker compose stop proxy api worker
docker compose build api
docker compose up -d --wait db
```

For **empty storage**, run `scripts/migrate`. To create a permanently disposable test installation, use `scripts/migrate --disposable` only on its very first initialization. Never put user data there. Existing installations cannot be reclassified.

For **existing user data**, follow the [manual copy rule](docs/05-running-and-validating-the-application/Deployment-and-Privacy.md#moving-the-database-or-upgrading-the-application). Keep a separate protected copy outside the project. Record the source build, schema version, PostgreSQL and vector versions. With `COPY_ROOT` set to an existing, protected directory on separate storage, the owner can manually run this in Bash.

```sh
set -euo pipefail
umask 077
copy=$(mktemp -d "${COPY_ROOT:?}/poweragent.XXXXXXXX")
mkdir "$copy/uploads"
docker compose exec -T db psql -U postgres -d poweragent -c \
  "SELECT version(), extversion, (SELECT max(name) FROM schema_migrations) FROM pg_extension WHERE extname='vector'" > "$copy/source.txt"
docker compose exec -T db pg_dump -U postgres -Fc poweragent > "$copy/database.dump"
docker compose run --rm --no-deps -T api tar -C /private/uploads -cf - . | tar -C "$copy/uploads" -xf -
printf 'Manual copy saved in %s\n' "$copy"
```

With the same shell variable, run `scripts/migrate --verified-copy "$copy"` only for a trusted dump you made. Before applying SQL the command restores the dump in a temporary PostgreSQL container with no network or host mounts. It compares the contents of every public table, including the source migration ledger, against the paused source. It checks pending upload references and compares private file contents. A missing, unusable or stale copy blocks the upgrade. Correct the problem and retry with a fresh copy. Keep the original installation intact.

The runner records the verified source version in the migration ledger. All pending SQL and ledger entries commit together. On success, run `docker compose up -d --build --wait` and recheck health before resuming work. A normal restart or a build with no new migrations requires no copy.

### Adding a migration

Append the next consecutive `NNN_name.sql` under [backend/migrations](backend/migrations/). Use lowercase letters and underscores. Never edit applied files. Use transaction-safe PostgreSQL statements without transaction control. Grant the application role only the access it needs and update [schema readiness](backend/schema.py) when adding required tables. Exercise a populated upgrade with `scripts/migrate --to N` for the starting version on a separate test installation.

Personal foreign keys include the owner. Application code must still scope all reads and writes to the signed-in account. Lock and compare the parent revision before structural edits. After changes read the final revision in the transaction, since each changed child can advance it. Supply original quantities and units, and let generated columns normalize them. Use UUID filenames matching `uploads.private_file` for retained pending uploads.
