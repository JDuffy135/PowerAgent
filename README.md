# PowerAgent development

The development stack supports manual entry, local models, text previews, account-scoped import review and saving, Trends, persistent Chat and local search across training notes, conversations and saved memories. Use synthetic data for development checks.

## Quick check

From the repository root on Ubuntu, use Bash, Docker Engine with daemon access, Compose v2, Buildx, Python 3.11+, OpenSSL and curl. The first build needs internet access. Node and the Python application dependencies install inside the images.

```sh
docker info
docker compose config --quiet
scripts/smoke
scripts/test-db
```

The smoke test creates a random Compose project, loopback port, credentials and volumes. It checks the frontend bundle, API, accounts, manual workflows during a model outage, provider notices, the internal worker and PostgreSQL. It recreates the containers and checks the same database cluster, uploaded probe and certificate authority. It removes its own containers, project images and volumes on exit. Run `POWERAGENT_CHECK_MODELS=1 scripts/smoke` to also download disposable small models and exercise both chat roles and embeddings on networks without internet egress.

The Chat portion of smoke uses controlled replies by default. For five independent local trials per scenario, run `POWERAGENT_CHECK_MODELS=1 POWERAGENT_TEST_CHAT_MODEL=qwen3:4b scripts/smoke` with enough memory for Ollama, the embedding model and the stack. The synthetic cases and scoring checks are in [chat_checks.py](tests/chat_checks.py). Run `PYTHONPATH=backend python3 tests/chat_date_checks.py` for fixed calendar and block examples.

The database suite uses a second independent project. It tests upgrades, a real isolated restore, failure and rollback paths, ownership, revisions and quantity precision. Expected refusals include a deliberately conflicting table and a changed migration checksum.

Run `npm ci && npm test` in [frontend](frontend/) with Node 22 to build and test authentication, keyboard navigation, draft and filter retention, setup transitions and session isolation in jsdom. The smoke suite exercises the real API and cookies over trusted HTTPS.

## Where the code lives

| Folder | Contents |
| --- | --- |
| [backend/poweragent](backend/poweragent/) | The Python package. `api.py` and `worker.py` are the two entry points. |
| `core` | Database readiness, schema checks and unit conversion |
| `accounts` | Sign-in, sessions and Profile |
| `training` | Exercise library, blocks and phases |
| `records` | Manual workouts, body and nutrition entry, corrections and deletion |
| `imports` | Text reading, workout parsing, preview, review and saving |
| `models` | Model providers and account notices |
| `analytics` | Training calculations and the services behind Trends |
| `search` | Keyword and meaning search, setup recall and the background index |
| `chat` | Conversation history, memory controls and evidence revisions, selection, verified evidence and the operator/analyst graph |
| [backend/migrations](backend/migrations/) | Append-only SQL files |
| [frontend/src](frontend/src/) | `main.tsx` starts the app and `shell.tsx` holds navigation. The `account`, `training`, `records`, `imports`, `trends` and `chat` folders hold the screens. |
| [frontend/public](frontend/public/) | The HTML page and styles |
| [frontend/tests](frontend/tests/) | Browser component tests |
| [tests](tests/) | Python checks used by the scripts |
| [scripts](scripts/) | Installation, migration, account and test commands |

Import backend modules by their full path, such as `from poweragent.core.units import METRIC`. The container images copy the whole `poweragent` and `src` folders, so a new file needs no Dockerfile change.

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

Signup shows the configured providers and models. After signing in, open **Model status** from the avatar menu or from profile setup. Availability checks contact each configured provider with model metadata. A model outage leaves sign-in, manual entry and saved history available. When a change enables a hosted role or changes its model, existing accounts get a notice in their active session or the next time they sign in. Dismiss the notice after reading it. PowerAgent records delivery for that account and configuration before it can send their data to a hosted role.

## Model configuration on Ubuntu

Set `OPERATOR_PROVIDER` and `ANALYST_PROVIDER` independently in `.env` to `ollama` or `openai`. Set `OPERATOR_MODEL`, `ANALYST_MODEL` and `EMBEDDING_MODEL` to the exact model IDs. Embeddings always use Ollama. Both local chat roles can share one installed model. Availability means the configured model is reachable and advertised. Verify model quality and memory use for the target workload separately. The legacy `*_MODE` labels do not configure hosted inference. A service with an invalid selection reports it in **Model status**.

### Provision local Ollama models

Use the `models` Compose profile or a compatible host-managed Ollama server. The Compose profile runs Ollama on a network shared only with the API and worker. It publishes no port and disables cloud use and inference request-body logging. It stores models in a persistent volume. Provision that volume once while online using a temporary Ollama container. The commands below assume the default Compose project name.

```sh
docker compose --profile models create ollama
model_image=$(docker compose --profile models config --format json |
  python3 -c 'import json,sys; print(json.load(sys.stdin)["services"]["ollama"]["image"])')
docker run --rm -d --name poweragent-model-setup -e OLLAMA_NO_CLOUD=1 \
  -v poweragent_model_files:/root/.ollama "$model_image"
docker exec poweragent-model-setup ollama pull qwen3:4b
docker exec poweragent-model-setup ollama pull nomic-embed-text:latest
docker stop poweragent-model-setup
docker compose --profile models up -d --build --wait
```

Use the IDs from your `.env` and pull each distinct local model while the private Ollama service is stopped. With a custom project name, use its corresponding `_model_files` volume. For normal local use, retain the downloaded models and start and stop with `docker compose --profile models up -d --wait` and `docker compose --profile models down`.

To reuse a host runtime, omit the profile and set `OLLAMA_URL` to its private HTTP address reachable by the API and worker. Bind the runtime to an interface restricted to those services. Enable `OLLAMA_NO_CLOUD=1` and disable `OLLAMA_DEBUG_LOG_REQUESTS`. PowerAgent verifies local-only mode and the model's capability before sending content. The runtime must support the Ollama status API included in the pinned version.

### Optional OpenAI role

After selecting `openai` and its model ID for a role, save the provider key in `.private/openai_api_key`, within the owner-only `.private` directory. The mounted file needs to be readable by the application container's UID 10001. With Compose's file bind mount, use the same file permissions as the `app_password` created by `scripts/init-dev`. Keep the key out of `.env`, process arguments and shell history.

```sh
docker compose -f compose.yaml -f compose.override.yaml -f compose.hosted.yaml \
  --profile models up -d --build --wait
```

Use the same Compose files for subsequent restarts and omit the hosted override when returning to local operation. The override gives the API and worker outbound access to the configured OpenAI route. An inference failure always returns an error for the selected role. The operator and analyst remain independent and embeddings stay local.

Model status and provider notices are available in the browser. Text preview can request an operator suggestion for selected passages. Review and saving work when inference is unavailable.

### Navigation

The [shell](frontend/src/shell.tsx) opens Upload on the transition from incomplete to complete setup. Returning accounts open Trends when they have a saved workout, nutrition entry, weigh-in or circumference, otherwise Upload. The avatar opens Profile, model status and sign-out. The four Upload types, entry methods and Trends filters preserve your choices while you navigate.

**Open chat panel** keeps the current page. **Chat** opens the full-screen view. **Return to panel** brings back the previous page. Escape dismisses the account menu, moves full-screen Chat to the panel or closes the panel. Separate unsent drafts stay in this tab during navigation. Reloading, signing out or session expiry clears them.

**Send question** submits the text and any explicit Trends selection. Both Chat views use the same request. Open **New conversation** to start a separate thread. The **Conversation** list reopens earlier exchanges by date and opening question. Old messages keep their wording and displayed units. The most recently submitted conversation opens after a reload.

**Show evidence** lists the supporting calculations, filters, exclusions and records. Select a date to inspect or correct the source, then **Return to Chat**. Chat itself has no training or import write tools. It reads only saved history. A paused review remains in Upload.

The browser checks the original request on reconnect. **Retry** starts another generation after interruption or a model failure. **Run again** rechecks current evidence for the original question if something changed while it was being answered. Neither action runs automatically. If a model is offline, the app can still answer supported lookups and show verified calculations. Check **Model status** for the configured routes.

Use `npm test` in [frontend](frontend/) to exercise navigation with controlled accounts and [scripts/smoke](scripts/smoke) to verify real setup, transaction rollback, concurrent retries and account-specific records on disposable storage.

### Managing memories in Chat

**Saved memories** shows the source, discussion date, scope and evidence. Explicit first-person statements such as “I prefer a neutral grip” and “I’ll try rope pushdowns starting 2026-12-01” are remembered automatically. Check the acknowledgement and edit a memory if the wording or exercise is wrong. A suggestion alone is never a decision. **No longer current** keeps an earlier decision available as history.

- Ask whether an accessory change helped a named lift. Chat checks completed sets for the chosen exercise and compares equally long periods before and during the experiment. An explicit start date or “next block” helps specify its scope. Without either, the check starts the day after the decision. A missing log leaves follow-through unverified.
- **Remember** saves a labeled inference. If supporting records or the comparison group change, **Needs review** appears. Select **Revisit with current evidence** to rerun the saved selection. Only **Confirm replacement** adopts a new inference. Leaving the view keeps the earlier one flagged.
- In **Search**, open **Clarify this occurrence** on a note to explain the wording. After a reply citing one note, “That note meant …” also applies to that occurrence. To generalize, open its correction in **Saved memories** and choose **Remember this meaning**. Include the subject in the wording or context. Forgetting that meaning leaves individual corrections in place.
- **Pin a preferred setup** saves a cue for one exercise. Edit or unpin it independently of the last recorded setup.
- **Forget** keeps the messages readable and excludes the source exchange and replies that used the memory from search and assistant recall. **Delete conversation** previews removal and identifies memories with other support. **Cancel** leaves the conversation intact. **Delete permanently** removes the exchange and its exclusive memories. Training records survive both actions.

[scripts/smoke](scripts/smoke) includes the [synthetic A17, A18 and isolation scenarios](tests/memory_checks.py). The live option above runs five independent accessory trials. Indexing long replies and running both model roles together can slow a CPU-only installation.

### Exercise library

Open **Exercise library** from the avatar menu or the Workouts tab. Search by name or alias and use the identifying machine, grip and execution details to distinguish entries. Use **View settings on** to inspect the classification on a particular workout date.

Use **Manage competition preferences** to preview a dated switch or correct a preference across all history. Review the outgoing and incoming roles, generic aliases that need review and every affected link before confirming. You can assign additional competition lifts through the exercise type editor.

### Training periods

Open **Manage blocks** under Workouts or **Manage phases** from Trends. Leave an end date blank to keep a period open. Block edits preview overlaps and show any workouts that would need a new assignment. The **Workout assignments** view can find merged and continued sessions by program week and day.

Use **Training period coverage** in Trends to inspect two periods side by side. A block comparison can show assigned workouts or all workout records within its dates. Phase comparisons use calendar dates. Coverage lists relevant workout and body record dates through today.

### Text imports

In **Upload**, choose the record type and **Import text file**. Select UTF-8 text up to 2 MiB and 20,000 lines. Review the coverage report, including unfamiliar passages. Workout imports capture the unmarked weight fallback. To check the fallback as a group, choose **Review unmarked weights**.

Resolve shared dates before matching duplicates. A decision changes the staged review. Use **Pause import** to leave, then **Resume import** on the same tab to continue. **Cancel import** removes the review. **Bypass all reviews** opens the summary with unanswered questions still pending. A previously deleted match requires individual selection for a new record.

**Save import** applies the ready records, corrections and decisions together. After a connection interruption, reopen the existing import to see the receipt or retry from the summary. **Unresolved items** shows pending questions from saved imports. Preview decisions and select **Approve changes** to commit them. Closing the editor discards the unapproved edits.

Schema 011 stores staged passages and decisions in PostgreSQL. The browser sends the file contents without a filename. The app keeps no separate copy in the upload volume for this path. After completion only relevant evidence, decisions, pending items and a receipt remain. Follow the [schema upgrade instructions](#schema-upgrades) for an existing installation.

Run `PYTHONPATH=backend python3 tests/preview_checks.py` for synthetic parser checks. The disposable `scripts/smoke` suite also exercises authenticated previews, save retries, failure injection and resume after container recreation.

### Manual workouts

Under **Upload → Workouts → Enter manually**, select **New workout**. Check the proposed date, select a block if needed, and record exercises, cardio, supersets, or circuits. Each grouped result has its own round number. Open **Exercise library** or **Manage blocks** from the draft and use **Return to workout** to continue entering results.

Review a shared date before saving another session on it. Open a saved session from **Workout assignments** to review a date correction and then return to the draft. **View saved workout** opens the recorded results after saving.

### Body tracking and nutrition

Under **Upload → Enter manually**, choose **Bodyweight**, **Limb Measurements**, or **Nutrition**. Each form starts on the Ubuntu host’s calendar date. For a date with ambiguous weigh-in times, choose the latest reading during review. Profile reads the saved history and displays the latest weight in your preferred units.

Select a measurement site or give a custom site a name for reuse. Use a shared reading if one value applies to both sides, or enter independent left and right measurements with their own units and conditions.

Review the calculated calorie total when you give all three macros and leave calories blank. Explicit calories, including zero, take precedence. If the date already has a different summary, compare both entries and choose whether to keep or replace the saved summary.

### Saved records and corrections

In **Trends**, choose a record type, a measure and dates, then filter by exercise, body site, block, phase, equipment, set purpose or RPE. Select a chart point to open its record. An estimate or a date with several records shows its sources first. The chart is one Tab stop: use the arrow keys to move between points, Enter to open and Escape to close. **Source records for this chart** lists the same records without the chart. **Compare two periods** draws the same measure for both. **Ask about this** attaches a removable reference to the Chat draft.

To list everything of one type, select **Browse saved records**. Open a record to inspect its original values, edit it, see its correction history, or preview permanent deletion. **View weigh-in** in Profile opens the current weight's source. After saving or deleting, the list keeps its filters.

A workout correction opens the same exercise and set controls used for entry. Review the updated workout before saving. If a date would now be shared with another session, confirm the date and review the resulting block membership.

In **Correction history**, select **Restore this value** to review one earlier value and its unit. Confirm the restoration to save a new revision. When another client has changed the record, compare your draft with both the version you opened and the latest saved values before resubmitting.

### Analytics services

Signed-in GET requests under `/api/analytics` calculate from accepted history and write nothing. Trends draws its charts from them.

| Path | Returns |
| --- | --- |
| `options` | Exercises with saved sets, blocks and phases for the Trends filters |
| `training` | Volume, effort, frequency and timed work for a date range, block, phase, week or program day |
| `strength` | Heaviest singles, unadjusted and RPE-adjusted e1RM, attempts, rep records and dated records for each `exercise_id` |
| `annual` | Opening and closing 28-day windows, peak and latest result for each competition lift. Defaults to the year ending today |
| `support/{exercise_id}` | The lift beside work linked to it on each training date |
| `body` | Bodyweight, circumference and nutrition records in the same dates |
| `compare` | Repeated `period` values such as `block:ID`, `phase:ID` or `2026-01-01:2026-01-28`, with overlaps counted once in the combined total |

Filters include `straps`, `belt`, `elbow_wraps`, `role`, `muscle`, `purpose` and `min_rpe`. Results name the contributing set IDs, group every exclusion by reason, and link each workout to its editable source. Add `include_sets=true` to `training`, `support` or `compare` for the full set evidence.

Run `PYTHONPATH=backend python3 tests/training_math_checks.py` for the calculation checks. They need no database or containers. `scripts/smoke` exercises the services over HTTPS.

### Search services

Signed-in POST requests search saved sources without calling a chat model. The search text travels in the request body, not the URL. Open **Search** in Chat. Select **Training notes**, **Conversations** and **Saved memories** together or separately. Use **From**, **Through** and **Exercise** to narrow a long history before ranking. Open a result to see the source. **Return to Chat** restores the search, and **Back to conversation** restores the draft. A possible denial is a wording cue. Read the excerpt before interpreting it. A related passage alone cannot establish what the lifter felt. Reduced meaning coverage can hide relevant results.

| Path | Returns |
| --- | --- |
| `/api/search` | Matching passages by wording or meaning with source, speaker or field, date, excerpt, exercise and a direct link |
| `/api/search/recall` | The latest performance of one `exercise_id` and the latest note about its setup, which can come from different sessions |

Use `sources` with any combination of `training_notes`, `conversations` and `memories`. Omitting it searches training notes only. Put exact wording in quotation marks. Narrow a search with `first`, `last`, `exercise_id`, `block_id`, `phase_id`, `kinds`, `straps`, `belt` and `elbow_wraps`, and page with `limit` and `offset`. Each result says whether its words were `mentioned`, `denied` or `mixed`, or whether it is only `related` in meaning. `coverage` reports how many notes were searched and whether meaning search was complete.

The worker reads new and edited passages every few seconds and stores local embeddings from `EMBEDDING_MODEL`. Search reads the notes themselves, so corrections and deletions apply at once. When Ollama is unavailable, words, quotes, exercise names and recall keep working, and the worker catches up within about a minute of its return. Changing `EMBEDDING_MODEL` and restarting replaces the index automatically. Run `scripts/rebuild-search` to rebuild it by hand, including after pulling a new version of a model under the same name. Indexing one year of notes took about two and a half minutes on six VM cores.

Run `PYTHONPATH=backend python3 tests/search_text_checks.py` for the wording rules. `scripts/smoke` exercises the services with a synthetic embedding server, or with the real model when `POWERAGENT_CHECK_MODELS=1`.

### Adding protected services

Use `Depends(signed_in, scope="function")` from [auth](backend/poweragent/accounts/auth.py) and the returned account's database transaction. Use its user ID for all owner predicates. Never derive the owner from a request field. The transaction sets a local PostgreSQL owner for row security on personal tables. Add equivalent policies to each new personal table and keep the owner-qualified foreign keys. Authentication tables are internal to the service. Legacy schema 2 IDs have no credentials and registration cannot claim them.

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

Append the next consecutive `NNN_name.sql` under [backend/migrations](backend/migrations/). Use lowercase letters and underscores. Never edit applied files. Use transaction-safe PostgreSQL statements without transaction control. Grant the application role only the access it needs and update [schema readiness](backend/poweragent/core/schema.py) when adding required tables. Exercise a populated upgrade with `scripts/migrate --to N` for the starting version on a separate test installation.

Personal foreign keys include the owner. Application code must still scope all reads and writes to the signed-in account. Lock and compare the parent revision before structural edits. After changes read the final revision in the transaction, since each changed child can advance it. Supply original quantities and units, and let generated columns normalize them. Use UUID filenames matching `uploads.private_file` for retained pending uploads.
