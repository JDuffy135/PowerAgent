# PowerAgent implementation status

[Agent instructions](AGENTS.md) · [Design index](Table-of-Contents.md) · [Latest handoff](#7-agent-handoff)

## 1. Current project state

| Item | Status |
| --- | --- |
| Stage | Database foundation verified on a disposable Ubuntu VM. Awaiting the next implementation request. |
| Completed implementation phases | 2 of 20 |
| Active phase | None |
| Last completed work | [02 · Database schema and migrations](#phase-02) |
| Next phase | [03 · Authentication and account isolation](#phase-03), pending owner request |
| First action | Once requested, read the Phase 03 references and run the database and stack tests in a Docker-enabled environment. |
| Known blockers | None for Phase 02. Direct desktop Docker runs still need daemon access and Buildx. |

## 2. Implementation roadmap

Follow the numbered order by default. **Depends on** lists the immediate prerequisite. Earlier dependencies carry forward. The owner can change the sequence. When resuming a partially completed phase, start with the handoff.

| Phase | Deliverable | Depends on | Status | Verification evidence |
| --- | --- | --- | --- | --- |
| [01](#phase-01) | Project scaffolding and Docker environment | — | Complete | [Smoke test](scripts/smoke) passed twice on Ubuntu, including HTTPS and restart persistence. See [handoff](#7-agent-handoff). |
| [02](#phase-02) | Database schema and migrations | 01 | Complete | [Database tests](scripts/test-db) and [smoke test](scripts/smoke) passed on PostgreSQL 17.12. See [handoff](#7-agent-handoff). |
| [03](#phase-03) | Authentication and account isolation | 02 | Not started | — |
| [04](#phase-04) | Application shell and navigation | 03 | Not started | — |
| [05](#phase-05) | Profile, onboarding and units | 04 | Not started | — |
| [06](#phase-06) | Exercise library and historical roles | 05 | Not started | — |
| [07](#phase-07) | Training blocks and phases | 06 | Not started | — |
| [08](#phase-08) | Manual workouts and sets | 07 | Not started | — |
| [09](#phase-09) | Body tracking and nutrition entry | 08 | Not started | — |
| [10](#phase-10) | Corrections, history and deletion | 09 | Not started | — |
| [11](#phase-11) | Local models and provider configuration | 10 | Not started | — |
| [12](#phase-12) | Text parsing and import coverage | 11 | Not started | — |
| [13](#phase-13) | Import review, recovery and saving | 12 | Not started | — |
| [14](#phase-14) | Training analytics services | 13 | Not started | — |
| [15](#phase-15) | Trends and interactive corrections | 14 | Not started | — |
| [16](#phase-16) | Semantic search and retrieval | 15 | Not started | — |
| [17](#phase-17) | Chat and assistant workflows | 16 | Not started | — |
| [18](#phase-18) | Persistent memory and conversations | 17 | Not started | — |
| [19](#phase-19) | Deployment, privacy and operations | 18 | Not started | — |
| [20](#phase-20) | End-to-end evaluation and release readiness | 01–19 | Not started | — |

Use **Not started**, **In progress**, **Blocked**, or **Complete**. Update the row in place. Give a short result and a test or report location in the evidence column. Record the reason for a block in section 5. A phase is complete when its deliverables exist, its applicable checks pass, and the handoff is current. Keep remaining cross-feature checks assigned to their later phases.

## 3. Phase specifications

Read [MVP scope](docs/01-product-and-user-experience/MVP-Scope.md) and [Testing and evaluation](docs/05-running-and-validating-the-application/Testing-and-Evaluation.md) alongside each phase’s references. A01–A22 refer to the [release checks](docs/05-running-and-validating-the-application/Testing-and-Evaluation.md#release-checks). These summaries identify what to deliver in one phase. The linked specifications give the full behavior and edge cases.

### Phase 01

**Project scaffolding and Docker environment** · [Deployment and privacy](docs/05-running-and-validating-the-application/Deployment-and-Privacy.md) · [Testing and evaluation](docs/05-running-and-validating-the-application/Testing-and-Evaluation.md)

Set up the development workspace, frontend and API shells, worker entry point, proxy, and Docker Compose services. Provide safe example settings, dependency manifests, persistent storage locations, and a minimal automated smoke test.

**Verify** — From a clean development setup, build and start the stack, reach the frontend and API through the proxy, and verify that the worker and database are reachable internally. Stop and restart without losing a disposable storage probe. Record exact commands and versions. Leave application tables, signup, and model integration to later phases.

### Phase 02

**Database schema and migrations** · [Data model and units](docs/03-data-entry-and-integrity/Data-Model-and-Units.md) · [Application services](docs/03-data-entry-and-integrity/Application-Services.md) · [Deployment and privacy](docs/05-running-and-validating-the-application/Deployment-and-Privacy.md)

Establish migrations, stable ownership and record identities, relationships, revisions, and precision rules. Support incremental migrations as later features arrive.

**Verify** — Create a fresh database and upgrade a populated disposable one. Test cross-account references, valid shared dates, open blocks, multiple program days, and exact quantity round trips. Verify the migration safeguard for existing user data.

### Phase 03

**Authentication and account isolation** · [User experience](docs/01-product-and-user-experience/User-Experience.md) · [Data model and units](docs/03-data-entry-and-integrity/Data-Model-and-Units.md) · [Application services](docs/03-data-entry-and-integrity/Application-Services.md) · [Deployment and privacy](docs/05-running-and-validating-the-application/Deployment-and-Privacy.md)

Build host-issued invitations, local registration, sign-in, sessions, sign-out, password reset, signup disclosure, and shared account checks.

**Verify** — Register two accounts. Reject reused codes and cross-account access. Verify reset invalidates old sessions, sign-out clears private state, and a new account reaches incomplete profile setup. Extend A21 in later features.

### Phase 04

**Application shell and navigation** · [User experience](docs/01-product-and-user-experience/User-Experience.md) · [Application services](docs/03-data-entry-and-integrity/Application-Services.md)

Implement Upload, Trends, Chat and avatar navigation, shared page state, and accessible loading, empty, and error views.

**Verify** — Exercise first-time and returning routes with controlled data. Navigate by keyboard, preserve drafts and filters, and verify a late response cannot populate another account’s screen.

### Phase 05

**Profile, onboarding and units** · [User experience](docs/01-product-and-user-experience/User-Experience.md) · [Profile and body tracking](docs/02-training-records-and-their-meaning/Profile-and-Body-Tracking.md) · [Data model and units](docs/03-data-entry-and-integrity/Data-Model-and-Units.md) · [Application services](docs/03-data-entry-and-integrity/Application-Services.md)

Implement the five required inputs, optional sections, initial weigh-in, proportion settings, display and import preferences, and shared conversions. Establish stable references for signup lift choices with Phase 06 in mind.

**Verify** — Run A02 for setup, age, and initial choices. Retry signup without duplicating weight. Check skipped answers, threshold endpoints, and repeated unit switches. Retest competition identities in Phase 06.

### Phase 06

**Exercise library and historical roles** · [Exercise library](docs/02-training-records-and-their-meaning/Exercise-Library.md) · [Profile and body tracking](docs/02-training-records-and-their-meaning/Profile-and-Body-Tracking.md) · [Data model and units](docs/03-data-entry-and-integrity/Data-Model-and-Units.md)

Populate editable starter libraries. Support personal aliases, machine and grip identity, resistance conventions, exercise units, muscle assignments, and dated competition roles and links.

**Verify** — Check two or three starters per group, the four signup combinations and skipped choices, separate grips, and role changes across a backfill. Complete the library portion of A02.

### Phase 07

**Training blocks and phases** · [Workouts and sets](docs/02-training-records-and-their-meaning/Workouts-and-Sets.md) · [Training blocks and phases](docs/02-training-records-and-their-meaning/Training-Blocks-and-Phases.md) · [Data model and units](docs/03-data-entry-and-integrity/Data-Model-and-Units.md) · [Application services](docs/03-data-entry-and-integrity/Application-Services.md)

Implement open and closed periods, membership, program labels, boundary previews, and overlapping phase comparisons using controlled records.

**Verify** — Verify explicit unassignment, conflicts, merged and continued days, and cancellation. Confirm a later session can extend observed coverage without closing a block. Exercise import-specific behavior in Phase 13.

### Phase 08

**Manual workouts and sets** · [User experience](docs/01-product-and-user-experience/User-Experience.md) · [Exercise library](docs/02-training-records-and-their-meaning/Exercise-Library.md) · [Workouts and sets](docs/02-training-records-and-their-meaning/Workouts-and-Sets.md) · [Training blocks and phases](docs/02-training-records-and-their-meaning/Training-Blocks-and-Phases.md) · [Entry, import, and review](docs/03-data-entry-and-integrity/Entry-Import-and-Review.md) · [Application services](docs/03-data-entry-and-integrity/Application-Services.md)

Build model-free entry for sessions, exercises, ordered groups and rounds, cardio, effort, equipment, attempts, and notes.

**Verify** — Run A08–A09 on manual examples. Check the 4 AM default, explicit dates, shared-date review, fixed resistance, partial attempts, and changing one member of a circuit without shifting other results.

### Phase 09

**Body tracking and nutrition entry** · [User experience](docs/01-product-and-user-experience/User-Experience.md) · [Profile and body tracking](docs/02-training-records-and-their-meaning/Profile-and-Body-Tracking.md) · [Entry, import, and review](docs/03-data-entry-and-integrity/Entry-Import-and-Review.md) · [Data model and units](docs/03-data-entry-and-integrity/Data-Model-and-Units.md)

Add the three remaining manual entry forms, measurement sites and conditions, current weight selection, and daily nutrition calculations.

**Verify** — Check multiple readings, ambiguous order, and shared versus independent sides. Run the manual portion of A10, including estimated calories, supplied calories, and zero versus missing values.

### Phase 10

**Corrections, history and deletion** · [User experience](docs/01-product-and-user-experience/User-Experience.md) · [Data model and units](docs/03-data-entry-and-integrity/Data-Model-and-Units.md) · [Application services](docs/03-data-entry-and-integrity/Application-Services.md)

Build the source editor, structural workout changes, revision checks, field restoration, permanent deletion, and minimal reimport markers.

**Verify** — Exercise A19–A20 at the record level. Submit conflicting edits from two clients, restore one value without losing a note, and verify deletion makes old links unavailable. Repeat through charts and Chat later.

### Phase 11

**Local models and provider configuration** · [Assistant workflows](docs/04-analysis-and-conversation/Assistant-Workflows.md) · [Deployment and privacy](docs/05-running-and-validating-the-application/Deployment-and-Privacy.md) · [Testing and evaluation](docs/05-running-and-validating-the-application/Testing-and-Evaluation.md)

Connect the local runtime and embeddings. Configure operator and analyst independently, show provider status, and handle outages and configuration notices.

**Verify** — Verify the local path without internet access, a model outage with usable manual features, no silent hosted fallback, and secret-free diagnostics. Use synthetic inputs for any optional hosted checks.

### Phase 12

**Text parsing and import coverage** · [Workouts and sets](docs/02-training-records-and-their-meaning/Workouts-and-Sets.md) · [Entry, import, and review](docs/03-data-entry-and-integrity/Entry-Import-and-Review.md) · [Data model and units](docs/03-data-entry-and-integrity/Data-Model-and-Units.md) · [Assistant workflows](docs/04-analysis-and-conversation/Assistant-Workflows.md) · [Testing and evaluation](docs/05-running-and-validating-the-application/Testing-and-Evaluation.md)

Produce type-specific staged results and a coverage report. Resolve clear values deterministically and isolate uncertain interpretations. Leave live history untouched.

**Verify** — Run the parsing portions of A01, A03, A04, A08–A10. Compare with the reference counts. Test mixed units, contradictory notes, unclear pairings, and previously unrecognized lines. Verify unrelated tabs stay quiet.

### Phase 13

**Import review, recovery and saving** · [User experience](docs/01-product-and-user-experience/User-Experience.md) · [Entry, import, and review](docs/03-data-entry-and-integrity/Entry-Import-and-Review.md) · [Data model and units](docs/03-data-entry-and-integrity/Data-Model-and-Units.md) · [Application services](docs/03-data-entry-and-integrity/Application-Services.md) · [Assistant workflows](docs/04-analysis-and-conversation/Assistant-Workflows.md) · [Deployment and privacy](docs/05-running-and-validating-the-application/Deployment-and-Privacy.md)

Complete date review, duplicate matching, staged decisions, durable pause and resume, atomic save, unresolved items, and cleanup.

**Verify** — Run A01 and A03–A10 end to end for imports. Inject a late failure and a lost acknowledgement. Check cumulative open-block uploads, corrections, unselected deleted matches, host restarts, and isolation under A21.

### Phase 14

**Training analytics services** · [Exercise library](docs/02-training-records-and-their-meaning/Exercise-Library.md) · [Workouts and sets](docs/02-training-records-and-their-meaning/Workouts-and-Sets.md) · [Training blocks and phases](docs/02-training-records-and-their-meaning/Training-Blocks-and-Phases.md) · [Profile and body tracking](docs/02-training-records-and-their-meaning/Profile-and-Body-Tracking.md) · [Data model and units](docs/03-data-entry-and-integrity/Data-Model-and-Units.md) · [Training analytics](docs/04-analysis-and-conversation/Training-Analytics.md) · [Testing and evaluation](docs/05-running-and-validating-the-application/Testing-and-Evaluation.md)

Compute strength, volume, effort, frequency, body context, and period comparisons from eligible history. Return contributors, qualifications and exclusions.

**Verify** — Run A11–A12 against independent calculations. Verify separate strength series, the 390 lb closing squat, equipment filters, overlapping ranges, and recomputation after a correction or deferred approval.

### Phase 15

**Trends and interactive corrections** · [User experience](docs/01-product-and-user-experience/User-Experience.md) · [Application services](docs/03-data-entry-and-integrity/Application-Services.md) · [Training analytics](docs/04-analysis-and-conversation/Training-Analytics.md) · [Testing and evaluation](docs/05-running-and-validating-the-application/Testing-and-Evaluation.md)

Build charts, source lists, filters, period comparisons, drill-down, and the reference passed to Chat.

**Verify** — Check keyboard access, multi-record points and gaps. Run chart portions of A10–A12 and A19–A20. Confirm a correction updates the chart and Profile while preserving applicable filters.

### Phase 16

**Semantic search and retrieval** · [Data model and units](docs/03-data-entry-and-integrity/Data-Model-and-Units.md) · [Application services](docs/03-data-entry-and-integrity/Application-Services.md) · [Search and memory](docs/04-analysis-and-conversation/Search-and-Memory.md) · [Deployment and privacy](docs/05-running-and-validating-the-application/Deployment-and-Privacy.md) · [Testing and evaluation](docs/05-running-and-validating-the-application/Testing-and-Evaluation.md)

Combine keyword and local semantic search over eligible sources. Keep account, source, revision and passage references. Support rebuilding and reduced coverage when embeddings fail.

**Verify** — Check A15–A16 retrieval and A21 isolation. Test negation, ambiguous fatigue, machine identity, corrections, deletion, and rebuilding. Extend retrieval to conversations and memories as they become available.

### Phase 17

**Chat and assistant workflows** · [User experience](docs/01-product-and-user-experience/User-Experience.md) · [Application services](docs/03-data-entry-and-integrity/Application-Services.md) · [Training analytics](docs/04-analysis-and-conversation/Training-Analytics.md) · [Search and memory](docs/04-analysis-and-conversation/Search-and-Memory.md) · [Assistant workflows](docs/04-analysis-and-conversation/Assistant-Workflows.md) · [Testing and evaluation](docs/05-running-and-validating-the-application/Testing-and-Evaluation.md)

Connect panel and full-screen Chat, conversation persistence, operator and analyst routing, chart references, follow-ups, search, evidence, and interrupted requests.

**Verify** — Run Chat portions of A10–A16 and A19. Check citations, unsupported premises, active request recovery, stale evidence, and a paused upload alongside Chat. Apply the five-trial rule where relevant.

### Phase 18

**Persistent memory and conversations** · [Application services](docs/03-data-entry-and-integrity/Application-Services.md) · [Search and memory](docs/04-analysis-and-conversation/Search-and-Memory.md) · [Assistant workflows](docs/04-analysis-and-conversation/Assistant-Workflows.md) · [Testing and evaluation](docs/05-running-and-validating-the-application/Testing-and-Evaluation.md)

Add long-term decisions, saved interpretations, personal meanings, setup pins, evidence revisions, forgetting, and conversation deletion.

**Verify** — Run A17–A18 and repeat A21. Verify forgotten content stays excluded in the same chat, across restarts and after rebuilding search. Preserve independently supported memories and training history.

### Phase 19

**Deployment, privacy and operations** · [Application services](docs/03-data-entry-and-integrity/Application-Services.md) · [Assistant workflows](docs/04-analysis-and-conversation/Assistant-Workflows.md) · [Deployment and privacy](docs/05-running-and-validating-the-application/Deployment-and-Privacy.md) · [Testing and evaluation](docs/05-running-and-validating-the-application/Testing-and-Evaluation.md)

Validate the complete Ubuntu installation, Mac access, trusted HTTPS, private service exposure, storage, model notices, migration procedures, and on-demand operation.

**Verify** — Run A21–A22 from the Mac. Disconnect the internet, restart during review, check private logs and temporary file cleanup, and test separate database availability and failure behavior.

### Phase 20

**End-to-end evaluation and release readiness** · [MVP scope](docs/01-product-and-user-experience/MVP-Scope.md) · [User experience](docs/01-product-and-user-experience/User-Experience.md) · [Deployment and privacy](docs/05-running-and-validating-the-application/Deployment-and-Privacy.md) · [Testing and evaluation](docs/05-running-and-validating-the-application/Testing-and-Evaluation.md)

Run the complete local release suite on a recorded build and model configuration. Reproduce the main user journeys and consolidate results, exclusions and outstanding defects.

**Verify** — Record A01–A22 individually and apply the release rules below. Repeat affected checks after fixes. Report readiness only when all required checks pass together. Keep missing verification visible.

## 4. Established implementation decisions

- **Phase 01 development stack.** [Compose](compose.yaml) runs the API and internal worker from one Python image definition. [Caddy](frontend/Caddyfile) serves the compiled React bundle and forwards API traffic on one loopback HTTPS origin. No application routes beyond readiness. The [default override](compose.override.yaml) adds PostgreSQL with pgvector available. The application login is separate from the database administrator. Both Python services check the same database and private upload path.
- **First install and restart.** [Initialization](scripts/init-dev) creates project-specific external volumes and random credentials under an owner-only directory. Reuse the same project name and private directory. Keep the CA key inside the certificates volume. Normal startup must fail if a volume is missing. Use only disposable development data until deployment safeguards are verified.
- **Phase 02 migrations.** [Offline runner](scripts/migrate) applies consecutive, checksummed [SQL files](backend/migrations/) in a single transaction with a migration lock. Only the operator uses the local database administrator. The API and worker [check readiness](backend/schema.py) without applying DDL. PostgreSQL inherits the installation host’s calendar zone at initial migration. Use a new file starting with `003_` for the next change.
- **Storage protection.** The [manual copy procedure](README.md#schema-upgrades) restores a trusted custom dump in a network-isolated temporary container, compares [table contents](scripts/snapshot.sql), verifies pending UUID file references and private file hashes and records the verified source version. Keep writers paused. Only new empty test installations can opt into permanent disposable mode. Never use it with real records.
- **Identity and precision.** `accounts.user_id` is the stable owner UUID. Other editable rows use UUIDs and database-managed revision counters. Parent workout revisions advance on child mutations. Use owner and revision predicates and lock the workout before structural edits. Owner-qualified foreign keys enforce relationships. Session authorization and read filtering remain Phase 03 responsibilities. Store original decimal inputs and units. PostgreSQL generated columns use `canonical` and `elapsed_seconds`. Keep display rounding out of storage.
- **Later phases.** Extend these foundations incrementally for feature-specific data, correction history and import decisions. The worker only provides an internal readiness endpoint. LangGraph, Ollama and model sizing remain open.

- **Feature boundaries.** Hosted inference and a confirmed single-value Chat correction are [optional](docs/01-product-and-user-experience/MVP-Scope.md#6-optional-mvp-capabilities). The required workflow must run locally.
- **Across phases.** Add account isolation, source traceability, privacy protections, and regression tests as each feature appears. Phases 19 and 20 verify the integrated system.

## 5. Known issues and technical debt

- **Reference data.** The [log evaluation](docs/05-running-and-validating-the-application/Testing-and-Evaluation.md#reference-counts-for-the-original-log) established structural counts and examples for Phases 12–13. It did not verify an application importer. The original dates of the April 19 and July 19 ride pairs need lifter review during import.
- **Local environment.** Git metadata is present as of Phase 02 (baseline `a2c69e5`). The design files now live in [docs](docs/). On the desktop, Docker 29.1.3 denied socket access to the current account and the Buildx plugin was absent. Use a Docker-enabled environment with Buildx. Host permissions were left unchanged.

## 6. Development and testing instructions

Run from the repository root unless noted. See the [setup guide](README.md). The verified environment was a disposable Ubuntu 24.04.5 LTS amd64 VM with Docker Engine and CLI 29.1.3, Compose 2.40.3, Buildx 0.30.1, Bash, Python 3.12.3, curl 8.5.0 and OpenSSL 3.0.13. The first build requires internet access.

The development build uses digest-pinned images. Verified versions were Node 22.24.0, npm 10.9.9, React 19.3.1, TypeScript 7.1.2, esbuild 0.28.2, Caddy 2.11.9, Python 3.12.16, FastAPI 0.168.4, Uvicorn 0.58.0, Psycopg 3.3.11, PostgreSQL 17.12 and pgvector 1.0.0 enabled. See [npm lock](frontend/package-lock.json) and [Python pins](backend/requirements.txt).

| Operation | Verified commands and expected result |
| --- | --- |
| Check configuration | `docker compose config --quiet` and `docker compose -f compose.yaml config --quiet` validate the local stack and base definition respectively. |
| Install once | `cp .env.example .env` then `scripts/init-dev` on fresh storage. A second initialization refuses existing volumes. Apply migrations below before starting the whole stack. |
| Build and start | `docker compose up -d --build --wait` then `docker compose ps`. Four healthy services, only 127.0.0.1 port 8443 published by default. |
| Check HTTPS | `docker compose exec -T proxy cat /data/caddy/pki/authorities/local/root.crt > .private/root.crt` then `curl --cacert .private/root.crt https://localhost:8443/api/health` returns status ok. |
| Stop and restart | `docker compose down` then `docker compose up -d --wait`. Reuse the same volumes and CA. |
| Automated checks | `scripts/test-db` checks the schema, ownership, revisions, decimal precision and migration safeguards. `scripts/smoke` builds and recreates a separate disposable installation. For frontend checks alone run `npm ci && npm run build` in [frontend](frontend/) (also passed locally with Node 22.22.2 and npm 10.9.7). |
| Initialize or migrate storage | For empty storage run `docker compose build api`, `docker compose up -d --wait db`, then `scripts/migrate`. For populated installations follow the [upgrade steps](README.md#schema-upgrades) with writers stopped and `scripts/migrate --verified-copy "$copy"`. Follow the [manual copy requirement](docs/05-running-and-validating-the-application/Deployment-and-Privacy.md#moving-the-database-or-upgrading-the-application) for existing user data. |
| Run the local release suite | Follow the [repeatable setup](docs/05-running-and-validating-the-application/Testing-and-Evaluation.md#prepare-a-repeatable-run). Add the verified commands and results location as the suite develops. |

**Release rules.** All 22 checks are untested against an application. Exact requirements must pass every time. Each applicable model-dependent quality scenario needs at least four successful trials out of five. A fabricated personal fact or citation, unauthorized change, or disclosure fails the evaluation. See [recording results and deciding readiness](docs/05-running-and-validating-the-application/Testing-and-Evaluation.md#record-results-and-decide-readiness).

## 7. Agent handoff

| Handoff item | Latest update |
| --- | --- |
| Session | Phase 02 complete · 2026-12-24 · baseline `a2c69e5` |
| Work completed | Added transactional, append-only migrations, activated pgvector and established personal record relationships, immutable IDs, revision checks and decimal storage. No auth implementation or real data migration. |
| Files and decisions | [Records](backend/migrations/001_records.sql), [quantities](backend/migrations/002_quantities.sql), [runner](scripts/migrate), [restore comparison](scripts/snapshot.sql), [schema](backend/schema.py), [readiness](backend/readiness.py), [Dockerfile](backend/Dockerfile), [build context](backend/.dockerignore), [smoke](scripts/smoke), [database suite](scripts/test-db), [assertions](tests/database.py), [README](README.md) and this tracker. Product specifications unchanged. |
| Verification | In a disposable Ubuntu 24.04.5 VM, `scripts/smoke` passed before and after the changes. The final run created schema 2 from empty storage and verified HTTPS, API, worker, PostgreSQL 17.12, active vector 1.0.0 and restart continuity. `scripts/test-db` passed a populated 1 → 2 upgrade, verified isolated restore, pending file checks, repeat run, intentional DDL rollback, history drift, foreign ownership, shared dates, open ranges, merged and continued days, rounds, revisions, precision and validation. Fixed a nullable week constraint that initially blocked unassigned workouts. |
| Safeguards | Missing, corrupt and stale dumps or private files blocked migration. Tested `scripts/migrate --disposable --to 1` followed by synthetic data and `scripts/migrate` in a separate project. Also ran the README setup and manual copy commands on a VM with America/New_York time, then tested a temporary third SQL file against populated schema 2. Verified a 92.5000 kg reading survived unchanged. The probe file existed only in the VM, which was removed. |
| Other checks | Both Compose configuration checks in section 6, `bash -n scripts/test-db`, `bash -n scripts/smoke`, `python3 -m py_compile scripts/migrate backend/*.py tests/database.py` and `git diff --check` passed. Desktop socket access remains unavailable. No live data, remote database, browser authentication or release checks were exercised. Those require later phases. |
| Next action | On explicit request, read [Phase 03](#phase-03) references and rerun both suites. Append migration 003 for authentication using `accounts.user_id`. Scope access by session, test two accounts, invitation reuse, reset invalidation, sign-out and incomplete setup. |
| Stop point | Phase 03 has not started. |
