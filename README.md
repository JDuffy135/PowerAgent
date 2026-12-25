# PowerAgent development

Phase 10 adds correction history and permanent deletion for individual saved records in the local HTTPS development stack. Use synthetic data only.

## Quick check

From the repository root on Ubuntu, use Bash, Docker Engine with daemon access, Compose v2, Buildx, Python 3.11+, OpenSSL and curl. The first build needs internet access. Node and the Python application dependencies install inside the images.

```sh
docker info
docker compose config --quiet
scripts/smoke
scripts/test-db
```

The smoke test creates a random Compose project, loopback port, credentials and volumes. It checks the frontend bundle, API, two-account authentication, profile setup and retry, account isolation, the internal worker and PostgreSQL. It recreates the containers and checks the same database cluster, uploaded probe and certificate authority. It removes its own containers, project images and volumes on exit.

The database suite uses a second independent project. It tests upgrades, a real isolated restore, failure and rollback paths, ownership, revisions and quantity precision. Expected refusals include a deliberately conflicting table and a changed migration checksum.

Run `npm ci && npm test` in [frontend](frontend/) with Node 22 to build and test authentication, keyboard navigation, draft and filter retention, setup transitions and session isolation in jsdom. The smoke suite exercises the real API and cookies over trusted HTTPS.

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

## Local accounts

After migrating and starting the stack, run `scripts/account invite` on Ubuntu for each lifter, including the first. Share the printed code privately. It expires after seven days. Select **Create account** in the browser, enter the invitation and choose credentials. Usernames are case-insensitive, stored lowercase and accept 1–64 ASCII letters, digits, dots, hyphens or underscores. Passwords must contain 15–256 characters. After registering, enter your date of birth, gender, height, initial bodyweight and preferred display units. The first weigh-in defaults to your signup date. You can enter an earlier measurement date and return to any optional section later from Profile.

Use `scripts/account reset USERNAME` after confirming the lifter’s identity. A fresh code supersedes the previous reset code and expires after 15 minutes. Select **Reset password** and enter the code, username and replacement password. A successful reset ends all sessions for that account and preserves its history. Keep codes out of logs and shell arguments. These host commands use the local Compose database. No browser can issue codes.

Sessions last 12 hours. Sign-out revokes the current session. If the connection drops, retry sign-out before leaving a shared computer. Five failed attempts for a username block further attempts until the five-minute window ends.

Signup shows the installation's operator and analyst modes. Set `OPERATOR_MODE` and `ANALYST_MODE` independently to `local` (default) or `hosted` for synthetic disclosure tests. These labels do not enable inference. Phase 11 will connect the notice to real provider settings and handle changes for existing accounts.

### Navigation

The [shell](frontend/shell.tsx) opens Upload on the transition from incomplete to complete setup. Returning accounts open Trends when they have a saved workout, nutrition entry, weigh-in or circumference, otherwise Upload. The avatar opens Profile and sign-out. The four Upload types, entry methods and Trends filters preserve your choices while you navigate. Record entry, import review, charts and model requests belong to later phases.

**Open chat panel** keeps the current page. **Chat** opens the full-screen view. **Return to panel** brings back the previous page. Escape dismisses the account menu, moves full-screen Chat to the panel or closes the panel. Separate unsent drafts stay in this tab during navigation. Reloading, signing out or session expiry clears them.

Use `npm test` in [frontend](frontend/) to exercise navigation with controlled accounts and [scripts/smoke](scripts/smoke) to verify real setup, transaction rollback, concurrent retries and account-specific records on disposable storage.

### Exercise library

Open **Exercise library** from the avatar menu or the Workouts tab. Search by name or alias and use the identifying machine, grip and execution details to distinguish entries. Use **View settings on** to inspect the classification on a particular workout date.

Use **Manage competition preferences** to preview a dated switch or correct a preference across all history. Review the outgoing and incoming roles, generic aliases that need review and every affected link before confirming. You can assign additional competition lifts through the exercise type editor.

### Training periods

Open **Manage blocks** under Workouts or **Manage phases** from Trends. Leave an end date blank to keep a period open. Block edits preview overlaps and show any workouts that would need a new assignment. The **Workout assignments** view can find merged and continued sessions by program week and day.

Use **Compare training periods** in Trends to inspect two periods side by side. A block comparison can show assigned workouts or all workout records within its dates. Phase comparisons use calendar dates. Coverage lists relevant workout and body record dates through today.

### Manual workouts

Under **Upload → Workouts → Enter manually**, select **New workout**. Check the proposed date, select a block if needed, and record exercises, cardio, supersets, or circuits. Each grouped result has its own round number. Open **Exercise library** or **Manage blocks** from the draft and use **Return to workout** to continue entering results.

Review a shared date before saving another session on it. Open a saved session from **Workout assignments** to review a date correction and then return to the draft. **View saved workout** opens the recorded results after saving.

### Body tracking and nutrition

Under **Upload → Enter manually**, choose **Bodyweight**, **Limb Measurements**, or **Nutrition**. Each form starts on the Ubuntu host’s calendar date. For a date with ambiguous weigh-in times, choose the latest reading during review. Profile reads the saved history and displays the latest weight in your preferred units.

Select a measurement site or give a custom site a name for reuse. Use a shared reading if one value applies to both sides, or enter independent left and right measurements with their own units and conditions.

Review the calculated calorie total when you give all three macros and leave calories blank. Explicit calories, including zero, take precedence. If the date already has a different summary, compare both entries and choose whether to keep or replace the saved summary.

### Saved records and corrections

In **Trends**, choose a record type, set the date range, and select **Browse saved records**. Open a record to inspect its original values, edit it, see its correction history, or preview permanent deletion. **View weigh-in** in Profile opens the current weight's source. After saving or deleting, the list keeps its filters.

A workout correction opens the same exercise and set controls used for entry. Review the updated workout before saving. If a date would now be shared with another session, confirm the date and review the resulting block membership.

In **Correction history**, select **Restore this value** to review one earlier value and its unit. Confirm the restoration to save a new revision. When another client has changed the record, compare your draft with both the version you opened and the latest saved values before resubmitting.

### Adding protected services

Use `Depends(signed_in, scope="function")` from [auth](backend/auth.py) and the returned account's database transaction. Use its user ID for all owner predicates. Never derive the owner from a request field. The transaction sets a local PostgreSQL owner for row security on personal tables. Add equivalent policies to each new personal table and keep the owner-qualified foreign keys. Authentication tables are internal to the service. Legacy schema 2 IDs have no credentials and registration cannot claim them.

Send writes from the same HTTPS origin with the `X-PowerAgent: 1` header. Do not enable cross-origin requests. Never put passwords, sessions or codes in URLs or client storage.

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
