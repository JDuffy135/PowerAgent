# PowerAgent development

Phase 01 provides a local HTTPS shell, API, worker readiness listener and PostgreSQL with pgvector available. Use synthetic data only. There are no accounts, application tables or model connections.

## Quick check

From the repository root on Ubuntu, use Bash, Docker Engine with daemon access, Compose v2, Buildx, Python 3, OpenSSL and curl. The first build needs internet access. Node and the Python application dependencies install inside the images.

```sh
docker info
docker compose config --quiet
scripts/smoke
```

The smoke test creates a random Compose project, loopback port, credentials and volumes. It checks the frontend bundle, API, internal worker and PostgreSQL, removes and recreates the containers, then checks the same database cluster, uploaded probe and certificate authority. It removes its own containers, project images and volumes on exit.

## Keep a development installation

```sh
# Once, in a fresh workspace
cp .env.example .env
scripts/init-dev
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
