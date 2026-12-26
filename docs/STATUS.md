# PowerAgent implementation status

[Agent instructions](../AGENTS.md) · [Design index](Table-of-Contents.md) · [Latest handoff](#7-agent-handoff)

## 1. Current project state

| Item | Status |
| --- | --- |
| Stage | Phases 01–19 implemented. The Phase 20 evaluation ran on the owner's Ubuntu desktop on 2026-12-26. PowerAgent is not release ready while the Mac checks are open. |
| Completed implementation phases | 17 of 20 signed off (01–12 and 14–18). Phases 13, 19 and 20 wait for checks on the owner's Mac. |
| Active phase | Phase 20, waiting for the Mac checks. The owner committed the phase on 2026-12-26. The [final review](#final-review) and the [owner's answers](#owner-answers) followed in `10976fa`. The [import year](#import-year) is uncommitted. |
| Last completed work | [Import year](#import-year) for dates written without one, at the owner's request |
| Next phase | None. Phase 20 is the last one. |
| First action | Install on the desktop, follow [Open PowerAgent from the Mac](../README.md#open-poweragent-from-the-mac) and repeat the [open checks](#open-before-release). |
| Known blockers | No agent can operate the Mac. The Mac's address is needed for `LAN_CLIENTS`. |

## 2. Implementation roadmap

Follow the numbered order by default. **Depends on** lists the immediate prerequisite. Earlier dependencies carry forward. The owner can change the sequence. When resuming a partially completed phase, start with the handoff.

| Phase | Deliverable | Depends on | Status | Verification evidence |
| --- | --- | --- | --- | --- |
| [01](#phase-01) | Project scaffolding and Docker environment | — | Complete | [Smoke test](../scripts/smoke) passed twice on Ubuntu, including HTTPS and restart persistence. See [handoff](#7-agent-handoff). |
| [02](#phase-02) | Database schema and migrations | 01 | Complete | [Database tests](../scripts/test-db) and [smoke test](../scripts/smoke) passed on PostgreSQL 17.12. See [handoff](#7-agent-handoff). |
| [03](#phase-03) | Authentication and account isolation | 02 | Complete | [HTTPS tests](../tests/auth.py), [row isolation](../tests/database.py) and [React tests](../frontend/tests/auth.test.mjs) passed. See [handoff](#7-agent-handoff). |
| [04](#phase-04) | Application shell and navigation | 03 | Complete | [Navigation tests](../frontend/tests/shell.test.mjs), responsive browser walkthrough and [HTTPS regressions](../tests/auth.py) passed. See [handoff](#7-agent-handoff). |
| [05](#phase-05) | Profile, onboarding and units | 04 | Complete | [HTTPS profile checks](../tests/profile_checks.py), [setup navigation](../frontend/tests/shell.test.mjs) and [schema 004 upgrade checks](../scripts/test-db) passed. |
| [06](#phase-06) | Exercise library and historical roles | 05 | Complete | [HTTPS library checks](../tests/exercise_checks.py), [library navigation](../frontend/tests/shell.test.mjs) and the [schema 005 upgrade](../scripts/test-db) passed. |
| [07](#phase-07) | Training blocks and phases | 06 | Complete | [HTTPS period checks](../tests/period_checks.py), [training period navigation](../frontend/tests/shell.test.mjs) and the [schema 006 upgrade](../scripts/test-db) passed. |
| [08](#phase-08) | Manual workouts and sets | 07 | Complete | [Manual A08–A09 HTTPS checks](../tests/workout_checks.py), [entry UI tests](../frontend/tests/shell.test.mjs) and the [schema 007 upgrade](../scripts/test-db) passed. |
| [09](#phase-09) | Body tracking and nutrition entry | 08 | Complete | [Manual A10 HTTPS checks](../tests/body_checks.py), [form checks](../frontend/tests/shell.test.mjs) and the [schema 008 upgrade](../scripts/test-db) passed. |
| [10](#phase-10) | Corrections, history and deletion | 09 | Complete | [Record-level A19–A20 HTTPS checks](../tests/source_checks.py), [editor checks](../frontend/tests/shell.test.mjs) and the [schema 009 upgrade](../scripts/test-db) passed. |
| [11](#phase-11) | Local models and provider configuration | 10 | Complete | [Five synthetic transport checks](../tests/model_checks.py), outage, disclosure and restart notices passed. A live offline Ollama run passed with small test models. The operational log audit passed in [Phase 19](#phase-19-operating-checks). |
| [12](#phase-12) | Text parsing and import coverage | 11 | Complete | [Parser and HTTPS previews](../tests/preview_checks.py), [importer challenges](../tests/import_challenge_checks.py) and [browser component tests](../frontend/tests/shell.test.mjs) passed on synthetic text. Private reference counts matched in an earlier phase. |
| [13](#phase-13) | Import review, recovery and saving | 12 | In progress | [Synthetic import checks](../tests/import_checks.py) and [importer challenges](../tests/import_challenge_checks.py) passed, including a 500-workout rollback, replay and restart. Ubuntu VM reboot passed. The private log saved and repeated cleanly in a disposable copy before Phase 20. Mac walkthrough open. |
| [14](#phase-14) | Training analytics services | 13 | Complete | [Independent calculation checks](../tests/training_math_checks.py) and [A11–A12 HTTPS checks](../tests/analytics_checks.py) passed on synthetic data. Chart and Chat evidence is tracked in Phases 15 and 17. |
| [15](#phase-15) | Trends and interactive corrections | 14 | Complete | [Chart, keyboard, correction and reference tests](../frontend/tests/shell.test.mjs), [HTTPS chart data checks](../tests/analytics_checks.py) and a Chromium walkthrough passed on synthetic data. Chat evidence is tracked in Phase 17. |
| [16](#phase-16) | Semantic search and retrieval | 15 | Complete | [A15–A16 and A21 search checks](../tests/search_checks.py) passed over HTTPS with a synthetic and a live local embedding model. [Wording checks](../tests/search_text_checks.py) and the [schema 012 upgrade](../scripts/test-db) passed. The search screen is in Phase 17. Conversation and memory search belong to Phase 18. |
| [17](#phase-17) | Chat and assistant workflows | 16 | Complete | [Chat and evidence checks](../tests/chat_checks.py), [calendar checks](../tests/chat_date_checks.py), [interface tests](../frontend/tests/shell.test.mjs), schema 013 upgrade, interruption and [local trials](#phase-17-local-model-trials) passed. |
| [18](#phase-18) | Persistent memory and conversations | 17 | Complete | [A17–A18 and repeated A21](../tests/memory_checks.py), [interface checks](../frontend/tests/shell.test.mjs), populated schema 014 upgrade, [local trials](#phase-18-local-trials), full VM reboot and search rebuild passed. |
| [19](#phase-19) | Deployment, privacy and operations | 18 | In progress | [Deployment checks](../scripts/test-deployment) and the [operating checks](#phase-19-operating-checks) passed on Ubuntu, with a second computer's role played by the VM host. A21–A22 from the real Mac open. |
| [20](#phase-20) | End-to-end evaluation and release readiness | 01–19 | In progress | Local suites, model trials and browser journeys passed on the desktop. See [release results](#phase-20-release-results). The Mac portions are open. |

Use **Not started**, **In progress**, **Blocked**, or **Complete**. Update the row in place. Give a short result and a test or report location in the evidence column. Record the reason for a block in section 5. A phase is complete when its deliverables exist, its applicable checks pass, and the handoff is current. Keep remaining cross-feature checks assigned to their later phases.

## 3. Phase specifications

Read [MVP scope](01-product-and-user-experience/MVP-Scope.md) and [Testing and evaluation](05-running-and-validating-the-application/Testing-and-Evaluation.md) alongside each phase’s references. A01–A22 refer to the [release checks](05-running-and-validating-the-application/Testing-and-Evaluation.md#release-checks). These summaries identify what to deliver in one phase. The linked specifications give the full behavior and edge cases.

### Phase 01

**Project scaffolding and Docker environment** · [Deployment and privacy](05-running-and-validating-the-application/Deployment-and-Privacy.md) · [Testing and evaluation](05-running-and-validating-the-application/Testing-and-Evaluation.md)

Set up the development workspace, frontend and API shells, worker entry point, proxy, and Docker Compose services. Provide safe example settings, dependency manifests, persistent storage locations, and a minimal automated smoke test.

**Verify** — From a clean development setup, build and start the stack, reach the frontend and API through the proxy, and verify that the worker and database are reachable internally. Stop and restart without losing a disposable storage probe. Record exact commands and versions. Leave application tables, signup, and model integration to later phases.

### Phase 02

**Database schema and migrations** · [Data model and units](03-data-entry-and-integrity/Data-Model-and-Units.md) · [Application services](03-data-entry-and-integrity/Application-Services.md) · [Deployment and privacy](05-running-and-validating-the-application/Deployment-and-Privacy.md)

Establish migrations, stable ownership and record identities, relationships, revisions, and precision rules. Support incremental migrations as later features arrive.

**Verify** — Create a fresh database and upgrade a populated disposable one. Test cross-account references, valid shared dates, open blocks, multiple program days, and exact quantity round trips. Verify the migration safeguard for existing user data.

### Phase 03

**Authentication and account isolation** · [User experience](01-product-and-user-experience/User-Experience.md) · [Data model and units](03-data-entry-and-integrity/Data-Model-and-Units.md) · [Application services](03-data-entry-and-integrity/Application-Services.md) · [Deployment and privacy](05-running-and-validating-the-application/Deployment-and-Privacy.md)

Build host-issued invitations, local registration, sign-in, sessions, sign-out, password reset, signup disclosure, and shared account checks.

**Verify** — Register two accounts. Reject reused codes and cross-account access. Verify reset invalidates old sessions, sign-out clears private state, and a new account reaches incomplete profile setup. Extend A21 in later features.

### Phase 04

**Application shell and navigation** · [User experience](01-product-and-user-experience/User-Experience.md) · [Application services](03-data-entry-and-integrity/Application-Services.md)

Implement Upload, Trends, Chat and avatar navigation, shared page state, and accessible loading, empty, and error views.

**Verify** — Exercise first-time and returning routes with controlled data. Navigate by keyboard, preserve drafts and filters, and verify a late response cannot populate another account’s screen.

### Phase 05

**Profile, onboarding and units** · [User experience](01-product-and-user-experience/User-Experience.md) · [Profile and body tracking](02-training-records-and-their-meaning/Profile-and-Body-Tracking.md) · [Data model and units](03-data-entry-and-integrity/Data-Model-and-Units.md) · [Application services](03-data-entry-and-integrity/Application-Services.md)

Implement the five required inputs, optional sections, initial weigh-in, proportion settings, display and import preferences, and shared conversions. Establish stable references for signup lift choices with Phase 06 in mind.

**Verify** — Run A02 for setup, age, and initial choices. Retry signup without duplicating weight. Check skipped answers, threshold endpoints, and repeated unit switches. Retest competition identities in Phase 06.

### Phase 06

**Exercise library and historical roles** · [Exercise library](02-training-records-and-their-meaning/Exercise-Library.md) · [Profile and body tracking](02-training-records-and-their-meaning/Profile-and-Body-Tracking.md) · [Data model and units](03-data-entry-and-integrity/Data-Model-and-Units.md)

Populate editable starter libraries. Support personal aliases, machine and grip identity, resistance conventions, exercise units, muscle assignments, and dated competition roles and links.

**Verify** — Check two or three starters per group, the four signup combinations and skipped choices, separate grips, and role changes across a backfill. Complete the library portion of A02.

### Phase 07

**Training blocks and phases** · [Workouts and sets](02-training-records-and-their-meaning/Workouts-and-Sets.md) · [Training blocks and phases](02-training-records-and-their-meaning/Training-Blocks-and-Phases.md) · [Data model and units](03-data-entry-and-integrity/Data-Model-and-Units.md) · [Application services](03-data-entry-and-integrity/Application-Services.md)

Implement open and closed periods, membership, program labels, boundary previews, and overlapping phase comparisons using controlled records.

**Verify** — Verify explicit unassignment, conflicts, merged and continued days, and cancellation. Confirm a later session can extend observed coverage without closing a block. Exercise import-specific behavior in Phase 13.

### Phase 08

**Manual workouts and sets** · [User experience](01-product-and-user-experience/User-Experience.md) · [Exercise library](02-training-records-and-their-meaning/Exercise-Library.md) · [Workouts and sets](02-training-records-and-their-meaning/Workouts-and-Sets.md) · [Training blocks and phases](02-training-records-and-their-meaning/Training-Blocks-and-Phases.md) · [Entry, import, and review](03-data-entry-and-integrity/Entry-Import-and-Review.md) · [Application services](03-data-entry-and-integrity/Application-Services.md)

Build model-free entry for sessions, exercises, ordered groups and rounds, cardio, effort, equipment, attempts, and notes.

**Verify** — Run A08–A09 on manual examples. Check the 4 AM default, explicit dates, shared-date review, fixed resistance, partial attempts, and changing one member of a circuit without shifting other results.

### Phase 09

**Body tracking and nutrition entry** · [User experience](01-product-and-user-experience/User-Experience.md) · [Profile and body tracking](02-training-records-and-their-meaning/Profile-and-Body-Tracking.md) · [Entry, import, and review](03-data-entry-and-integrity/Entry-Import-and-Review.md) · [Data model and units](03-data-entry-and-integrity/Data-Model-and-Units.md)

Add the three remaining manual entry forms, measurement sites and conditions, current weight selection, and daily nutrition calculations.

**Verify** — Check multiple readings, ambiguous order, and shared versus independent sides. Run the manual portion of A10, including estimated calories, supplied calories, and zero versus missing values.

### Phase 10

**Corrections, history and deletion** · [User experience](01-product-and-user-experience/User-Experience.md) · [Data model and units](03-data-entry-and-integrity/Data-Model-and-Units.md) · [Application services](03-data-entry-and-integrity/Application-Services.md)

Build the source editor, structural workout changes, revision checks, field restoration, permanent deletion, and minimal reimport markers.

**Verify** — Exercise A19–A20 at the record level. Submit conflicting edits from two clients, restore one value without losing a note, and verify deletion makes old links unavailable. Repeat through charts and Chat later.

### Phase 11

**Local models and provider configuration** · [Assistant workflows](04-analysis-and-conversation/Assistant-Workflows.md) · [Deployment and privacy](05-running-and-validating-the-application/Deployment-and-Privacy.md) · [Testing and evaluation](05-running-and-validating-the-application/Testing-and-Evaluation.md)

Connect the local runtime and embeddings. Configure operator and analyst independently, show provider status, and handle outages and configuration notices.

**Verify** — Verify the local path without internet access, a model outage with usable manual features, no silent hosted fallback, and secret-free diagnostics. Use synthetic inputs for any optional hosted checks.

### Phase 12

**Text parsing and import coverage** · [Workouts and sets](02-training-records-and-their-meaning/Workouts-and-Sets.md) · [Entry, import, and review](03-data-entry-and-integrity/Entry-Import-and-Review.md) · [Data model and units](03-data-entry-and-integrity/Data-Model-and-Units.md) · [Assistant workflows](04-analysis-and-conversation/Assistant-Workflows.md) · [Testing and evaluation](05-running-and-validating-the-application/Testing-and-Evaluation.md)

Produce type-specific staged results and a coverage report. Resolve clear values deterministically and isolate uncertain interpretations. Leave live history untouched.

**Verify** — Run the parsing portions of A01, A03, A04, A08–A10. Compare with the reference counts. Test mixed units, contradictory notes, unclear pairings, and previously unrecognized lines. Verify unrelated tabs stay quiet.

### Phase 13

**Import review, recovery and saving** · [User experience](01-product-and-user-experience/User-Experience.md) · [Entry, import, and review](03-data-entry-and-integrity/Entry-Import-and-Review.md) · [Data model and units](03-data-entry-and-integrity/Data-Model-and-Units.md) · [Application services](03-data-entry-and-integrity/Application-Services.md) · [Assistant workflows](04-analysis-and-conversation/Assistant-Workflows.md) · [Deployment and privacy](05-running-and-validating-the-application/Deployment-and-Privacy.md)

Complete date review, duplicate matching, staged decisions, durable pause and resume, atomic save, unresolved items, and cleanup.

**Verify** — Run A01 and A03–A10 end to end for imports. Inject a late failure and a lost acknowledgement. Check cumulative open-block uploads, corrections, unselected deleted matches, host restarts, and isolation under A21.

### Phase 14

**Training analytics services** · [Exercise library](02-training-records-and-their-meaning/Exercise-Library.md) · [Workouts and sets](02-training-records-and-their-meaning/Workouts-and-Sets.md) · [Training blocks and phases](02-training-records-and-their-meaning/Training-Blocks-and-Phases.md) · [Profile and body tracking](02-training-records-and-their-meaning/Profile-and-Body-Tracking.md) · [Data model and units](03-data-entry-and-integrity/Data-Model-and-Units.md) · [Training analytics](04-analysis-and-conversation/Training-Analytics.md) · [Testing and evaluation](05-running-and-validating-the-application/Testing-and-Evaluation.md)

Compute strength, volume, effort, frequency, body context, and period comparisons from eligible history. Return contributors, qualifications and exclusions.

**Verify** — Run A11–A12 against independent calculations. Verify separate strength series, the 390 lb closing squat, equipment filters, overlapping ranges, and recomputation after a correction or deferred approval.

### Phase 15

**Trends and interactive corrections** · [User experience](01-product-and-user-experience/User-Experience.md) · [Application services](03-data-entry-and-integrity/Application-Services.md) · [Training analytics](04-analysis-and-conversation/Training-Analytics.md) · [Testing and evaluation](05-running-and-validating-the-application/Testing-and-Evaluation.md)

Build charts, source lists, filters, period comparisons, drill-down, and the reference passed to Chat.

**Verify** — Check keyboard access, multi-record points and gaps. Run chart portions of A10–A12 and A19–A20. Confirm a correction updates the chart and Profile while preserving applicable filters.

### Phase 16

**Semantic search and retrieval** · [Data model and units](03-data-entry-and-integrity/Data-Model-and-Units.md) · [Application services](03-data-entry-and-integrity/Application-Services.md) · [Search and memory](04-analysis-and-conversation/Search-and-Memory.md) · [Deployment and privacy](05-running-and-validating-the-application/Deployment-and-Privacy.md) · [Testing and evaluation](05-running-and-validating-the-application/Testing-and-Evaluation.md)

Combine keyword and local semantic search over eligible sources. Keep account, source, revision and passage references. Support rebuilding and reduced coverage when embeddings fail.

**Verify** — Check A15–A16 retrieval and A21 isolation. Test negation, ambiguous fatigue, machine identity, corrections, deletion, and rebuilding. Extend retrieval to conversations and memories as they become available.

### Phase 17

**Chat and assistant workflows** · [User experience](01-product-and-user-experience/User-Experience.md) · [Application services](03-data-entry-and-integrity/Application-Services.md) · [Training analytics](04-analysis-and-conversation/Training-Analytics.md) · [Search and memory](04-analysis-and-conversation/Search-and-Memory.md) · [Assistant workflows](04-analysis-and-conversation/Assistant-Workflows.md) · [Testing and evaluation](05-running-and-validating-the-application/Testing-and-Evaluation.md)

Connect panel and full-screen Chat, conversation persistence, operator and analyst routing, chart references, follow-ups, search, evidence, and interrupted requests.

**Verify** — Run Chat portions of A10–A16 and A19. Check citations, unsupported premises, active request recovery, stale evidence, and a paused upload alongside Chat. Apply the five-trial rule where relevant.

### Phase 18

**Persistent memory and conversations** · [Application services](03-data-entry-and-integrity/Application-Services.md) · [Search and memory](04-analysis-and-conversation/Search-and-Memory.md) · [Assistant workflows](04-analysis-and-conversation/Assistant-Workflows.md) · [Testing and evaluation](05-running-and-validating-the-application/Testing-and-Evaluation.md)

Add long-term decisions, saved interpretations, personal meanings, setup pins, evidence revisions, forgetting, and conversation deletion.

**Verify** — Run A17–A18 and repeat A21. Verify forgotten content stays excluded in the same chat, across restarts and after rebuilding search. Preserve independently supported memories and training history.

### Phase 19

**Deployment, privacy and operations** · [Application services](03-data-entry-and-integrity/Application-Services.md) · [Assistant workflows](04-analysis-and-conversation/Assistant-Workflows.md) · [Deployment and privacy](05-running-and-validating-the-application/Deployment-and-Privacy.md) · [Testing and evaluation](05-running-and-validating-the-application/Testing-and-Evaluation.md)

Validate the complete Ubuntu installation, Mac access, trusted HTTPS, private service exposure, storage, model notices, migration procedures, and on-demand operation.

**Verify** — Run A21–A22 from the Mac. Disconnect the internet, restart during review, check private logs and temporary file cleanup, and test separate database availability and failure behavior.

### Phase 20

**End-to-end evaluation and release readiness** · [MVP scope](01-product-and-user-experience/MVP-Scope.md) · [User experience](01-product-and-user-experience/User-Experience.md) · [Deployment and privacy](05-running-and-validating-the-application/Deployment-and-Privacy.md) · [Testing and evaluation](05-running-and-validating-the-application/Testing-and-Evaluation.md)

Run the complete local release suite on a recorded build and model configuration. Reproduce the main user journeys and consolidate results, exclusions and outstanding defects.

**Verify** — Record A01–A22 individually and apply the release rules below. Repeat affected checks after fixes. Report readiness only when all required checks pass together. Keep missing verification visible.

## 4. Established implementation decisions

- **Phase 01 development stack.** [Compose](../compose.yaml) runs the API and internal worker from one Python image definition. [Caddy](../frontend/Caddyfile) serves the compiled React bundle and forwards API traffic on one loopback HTTPS origin. The [default override](../compose.override.yaml) adds PostgreSQL with pgvector available. The application login is separate from the database administrator. Both Python services check the same database and private upload path.
- **Source layout.** The backend is one Python package, [backend/poweragent](../backend/poweragent/), grouped into `core`, `accounts`, `training`, `records`, `imports`, `models`, `analytics`, `search` and `chat`. Use full imports such as `poweragent.core.units`. Migrations stay in [backend/migrations](../backend/migrations/) because [the schema check](../backend/poweragent/core/schema.py) and the host migration command both read them there. The frontend uses [src](../frontend/src/), [public](../frontend/public/) and [tests](../frontend/tests/). Docker copies whole folders, so new files need no Dockerfile entry. This file and the [design index](Table-of-Contents.md) live in `docs/` beside the numbered specification folders. See the [folder guide](../README.md#where-the-code-lives).
- **First install and restart.** [Initialization](../scripts/init-dev) creates project-specific external volumes and random credentials under an owner-only directory. Reuse the same project name and private directory. Keep the CA key inside the certificates volume. Normal startup must fail if a volume is missing. Use only disposable development data until deployment safeguards are verified.
- **Phase 02 migrations.** [Offline runner](../scripts/migrate) applies consecutive, checksummed [SQL files](../backend/migrations/) in a single transaction with a migration lock. Only the operator uses the local database administrator. The API and worker [check readiness](../backend/poweragent/core/schema.py) without applying DDL. PostgreSQL inherits the installation host’s calendar zone at initial migration. Use a new file starting with `015_` for the next migration.
- **Storage protection.** The [manual copy procedure](../README.md#schema-upgrades) restores a trusted custom dump in a network-isolated temporary container, compares [table contents](../scripts/snapshot.sql), verifies pending UUID file references and private file hashes and records the verified source version. Keep writers paused. Only new empty test installations can opt into permanent disposable mode. Never use it with real records.
- **Identity and precision.** `accounts.user_id` is the stable owner UUID. Other editable rows use UUIDs and database-managed revision counters. Parent workout revisions advance on child mutations. Use owner and revision predicates and lock the workout before structural edits. Owner-qualified foreign keys enforce relationships. Use the session transaction described below for every personal query. Store original decimal inputs and units. PostgreSQL generated columns use `canonical` and `elapsed_seconds`. Keep display rounding out of storage.
- **Phase 03 accounts.** [Host CLI](../scripts/account) issues single-use codes. The [API](../backend/poweragent/accounts/auth.py) stores salted Argon2id hashes and only digests of random codes and session tokens. Defaults are seven days for invitations, 15 minutes for resets, 12 hours for sessions and five failed attempts per normalized username per five minutes. Use lowercase ASCII usernames and 15–256 character passwords. See [account operations](../README.md#local-accounts). Existing schema 2 accounts remain unclaimed. Registration creates a new UUID with setup incomplete.
- **Account isolation.** Use `signed_in` with function scope and the returned transaction. [Migration 003](../backend/migrations/003_auth.sql) uses a transaction-local owner for row security on all current personal tables. Retain explicit owner predicates, add policies for new personal tables and keep credential access inside authentication. The [browser](../frontend/src/main.tsx) sends same-origin writes with a custom header. It checks sessions on focus and every 15 seconds, broadcasts account changes and discards superseded responses. Keep private components keyed by account.
- **Phase 04 navigation.** The [account-keyed shell](../frontend/src/shell.tsx) keeps destinations and drafts in React memory. The authenticated session returns present record types for completed accounts using owner-scoped existence checks. A setup transition in the mounted shell opens Upload even with an initial weight. A new session with completed setup opens Trends if any of the four record types exist. Incomplete accounts remain at setup. Keep the shell mounted across navigation. A failed session check hides private content while retrying. Expiry, account switching and sign-out clear it.
- **Phase 05 setup.** [Migration 004](../backend/migrations/004_profile.sql) extends the existing profile and exercise tables. [Profile setup](../backend/poweragent/accounts/profiles.py) updates the account completion flag, writes the profile and competition references, and inserts the initial weigh-in in one signed-in transaction. The account-row update serializes setup requests and doubles as the durable retry gate. Profile edits check the saved revision. Existing weigh-ins remain the only source of current weight.
- **Phase 05 units and exercise identities.** Keep entered decimals and units alongside database-generated canonical amounts. [Display conversion](../backend/poweragent/core/units.py) rounds summaries, and proportion classification compares exact values before rounding. Import weight and display preferences remain independent. Signup assigns bench and any selected squat or deadlift to account-owned exercise IDs with stable starter keys. First answers to pending choices reuse those identities. Phase 06 reused those identities for the starter library and dated switches.
- **Phase 06 exercise library.** [Migration 005](../backend/migrations/005_exercises.sql) seeds 36 editable exercises using the proposed starter list and reuses Phase 05 competition IDs on upgrade. Initial preferences are baselines that apply before signup. [The exercise service](../backend/poweragent/training/exercises.py) resolves type, muscle assignments and individual links by workout date. Dated changes preserve later changes, and corrections to all history replace the selected timeline. Owner-qualified references, a library revision, and one account transaction protect previews and confirmed writes. New exercise requests from the browser carry a creation key for retries.
- **Phase 06 competition switches.** Profile reads the active preference from its slot timeline. The library previews outgoing and incoming roles, affected workout dates, generic alias conflicts, and a separate keep, end, or redirect decision for every affected link. Saved aliases continue to reference the original exercise. The date-aware matching and settings lookups are available to later workout and import services.
- **Phase 07 training periods.** [Migration 006](../backend/migrations/006_training_periods.sql) records explicit unassignment separately from missing membership. Existing membership and program-day rows survive upgrades. [The period service](../backend/poweragent/training/periods.py) creates and edits blocks and phases, previews overlaps and displaced sessions, and saves approved boundary and assignment changes in the same account transaction. The account lock and recomputed preview protect concurrent edits. An account-scoped submission preserves the confirmed result for retry. Phase 10 clears deleted-source results and keeps only invalidated submission identities to reject delayed retries.
- **Phase 07 coverage and program labels.** Block membership and calendar coverage are separate queries. Observed workout coverage never closes an open block. Date corrections review existing sessions before proposing changes. Use the membership helper for new workouts, honor explicit unassignment, and retain a saved choice. Program-day filters use existence tests so merged workouts appear once. Phase comparisons use elapsed calendar dates for workouts and body records without editing membership.
- **Phase 08 manual workouts.** [Migration 007](../backend/migrations/007_manual_workouts.sql) adds the originally logged date, exercise or cardio kind, explicit skips and outcomes, qualified duration and distance, and original result and RPE text. It retains the existing set identities, quantities, and generated conversions. [Workout entry](../backend/poweragent/records/workout_entry.py) uses the database's installation calendar for the 4 AM default. It reviews dates before membership, validates on the server, and commits groups, sets, optional block expansion, and the retry result together.
- **Phase 08 review and draft state.** Draft activity and result keys keep each set with its member when reorganizing a group. Round numbers stay explicit when one member has an omitted or skipped result. The form retains the draft when the library or block manager is open. Shared-date review can open the existing revision-checked date correction when the saved workout needs a change. That correction has its own confirmation, after which the draft can preview the new date situation.
- **Phase 09 body tracking.** [Manual entry](../backend/poweragent/records/body_entry.py) reads the application host's ordinary calendar date through the read-only local-time mount in [Compose](../compose.yaml). It reuses original quantities and generated canonical values. Custom measurement sites are reusable names from the account's saved history. A shared bilateral reading is one observation. Independent sides are separate records committed together.
- **Phase 09 review and revisions.** [Migration 008](../backend/migrations/008_body_entry.sql) stores an explicit latest weigh-in alongside the set of candidates it covers. [Profile](../backend/poweragent/accounts/profiles.py) reads the latest saved date and uses the choice while those candidates still apply. Nutrition replacement keeps the daily ID and stores the preceding values and revision. Preview and confirmation share the account lock and recompute the plan. A confirmed result and its submission ID commit together.
- **Phase 10 source revisions.** [Migration 009](../backend/migrations/009_source_editor.sql) adds owner-qualified snapshots linked to the saved record and preserves existing nutrition history. First corrections snapshot the current record. Later corrections identify their origin and keep previous values and units. Preexisting edits without stored snapshots have no recoverable revision. The [source service](../backend/poweragent/records/source_editor.py) checks the root revision under the same account lock as the entry and period services. Workout corrections reuse entry validation and date and membership reviews. Surviving child IDs remain stable when sets or exercises move.
- **Phase 10 deletion.** Preview and confirm against the same revision, then remove the record, dependent rows, revisions, and exclusive finalized source evidence in a transaction. Preserve shared evidence. Clear stored outcomes for affected submissions so a retry cannot recreate deleted data. Keep an account- and type-scoped keyed fingerprint for matching later imports. The installation key is part of the protected database copy. Weigh-in deletion reviews the latest surviving reading if the remaining time order is ambiguous.
- **Phase 11 providers.** [Runtime](../backend/poweragent/models/runtime.py) and [notices](../backend/poweragent/models/notices.py) use installation-level operator and analyst choices, local embeddings, and per-account disclosure state in [migration 010](../backend/migrations/010_model_configuration.sql). [Model status](../frontend/src/account/model-status.tsx) remains independent of form entry. Hosted routing requires the explicit configuration described in [README](../README.md).
- **Phase 12 previews.** [Inventory](../backend/poweragent/imports/text.py) and [workout parsing](../backend/poweragent/imports/workouts.py) return selected-type evidence, record proposals, questions and reconciled counts. [Preview requests](../backend/poweragent/imports/preview.py) are read-only by default. The browser checks the file byte count before decoding. An optional operator suggestion is restricted to supported excerpts.
- **Importer follow-up.** [Workout parsing](../backend/poweragent/imports/workouts.py) reads each load with the exercise beside it and keeps separate load slots per superset member. A week and day label such as `w2d4-5` sets the program fields, and the text before it is the block. The saved description drops the block name and clock times, as the block specification requires. `infer_years` in [the inventory](../backend/poweragent/imports/text.py) takes missing years from neighboring dates and marks the record `year_inferred`. [The writer](../backend/poweragent/imports/write.py) drops empty positions before saving with the same rule as manual entry, so saved and staged sets stay aligned. Week and day confirmations are grouped by block.
- **Importer agent choices.** On 2026-12-26 the owner accepted these.
  - A year is taken from nearby dates only within 120 days and never into the future.
  - `paused`, `spoto` and `deficit` sets become separate exercises, following the existing rule for deficit and Spoto work.
  - A listed load on hangs and planks is added weight.
  - An exercise marked only `N/A` raises no set count question.
- **Import year.** On 2026-12-26 the owner asked for an optional year per upload that completes every date written without one. `classify` in [the inventory](../backend/poweragent/imports/text.py) applies it after a written year and a heading year, and ahead of nearby dates and the log title. The staged review, receipt and occurrence decisions store `import_year` in existing JSON columns, so no migration is needed. Records that used it carry `year_from_import`. **Correct entry** first keeps the year of an entry whose date is settled (`settled_year` in [the review](../backend/poweragent/imports/review.py)), then uses the import year.
- **Phase 13 checkpoints.** The browser requests staging with the preview. [Migration 011](../backend/migrations/011_import_review.sql) extends existing owner-scoped uploads and occurrences. [LangGraph](../backend/poweragent/imports/plan.py) runs synchronously in the API with explicit PostgreSQL checkpoints between decisions. The worker takes no part in imports. Staging keeps selected passages, captured fallback, decisions and position in the database, without a separate file or filename. Cancel deletes the draft. Save clears it and retains counts, decisions and relevant evidence. Independent deferred items retain the inputs needed to review them.
- **Phase 13 commits.** [Review service](../backend/poweragent/imports/review.py) locks the account and rebuilds the plan against current rows before accepting the displayed summary. The upload ID identifies the save. A repeat returns the persisted receipt. [Writer](../backend/poweragent/imports/write.py) shares validation and revision logic with manual entry. A pending field can reference stable activity and set IDs. The editor retains the original source separately from later corrections. A pending approval is previewed before it writes. The browser rechecks the upload after a lost acknowledgement.
- **Phase 14 analytics.** [Calculations](../backend/poweragent/analytics/training_math.py) are pure functions over entered quantities as exact fractions. [Analytics services](../backend/poweragent/analytics/services.py) read accepted rows, apply dated settings and round only for display. A shared lock on the account row keeps the separate reads consistent with concurrent saves. Nothing is cached, so a correction, deletion or deferred approval changes the next result. Phase 15 charts and Phase 17 Chat call these services instead of repeating the calculations. No migration was needed.
- **Phase 14 agent choices.** These interpret details the specifications leave open. On 2026-12-26 the owner accepted these.
  - A single means exactly one confirmed full rep. Warm-up sets can hold observed load records and are left out of e1RM and default volume.
  - e1RM requires the total load convention. Left and right sides are separate series.
  - Zero reported reps without a stated outcome count as an unsuccessful attempt.
  - An approximate RPE never satisfies or fails a threshold. An RPE or RIR mention in a set or exercise note withholds the assumed 8+ until reviewed, unless the note words it as a target.
  - Approximate dates within 14 days of an endpoint are flagged, and unlogged spans are listed from seven days.
  - A competition switch inside the annual range returns a separate result for each exercise and no combined change. Annual equipment filters apply belt to squat, elbow wraps to bench, and straps and belt to deadlift.
  - Block comparisons use assigned workouts by default. Body context always uses calendar dates.
- **Phase 15 Trends.** [Trends](../frontend/src/trends/trends.tsx) selects and filters, [trend data](../frontend/src/trends/trend-data.ts) turns analytics responses into points, tables and notes, and [Chart](../frontend/src/trends/chart.tsx) draws SVG without a chart library. No calculation is repeated in the browser. Charts reload when Trends becomes active and after a correction, so Profile unit changes and edits elsewhere appear. The [source editor](../frontend/src/records/source-editor.tsx) reports when a corrected date falls outside the dates shown. Chat drafts hold `{text, reference}`. A reference has a label, details, and either a source link or the analytics query. Phase 17 sends this reference with the question and validates the selection against the current account.
- **Phase 15 analytics additions.** `options` lists filter choices. `training` adds per-date totals, calendar weeks and per-date timed work. Workout evidence lists each exercise with its sets, time and distance. `compare` returns both values beside each change, and `body` returns nutrition values per record. History now reads activities and sets separately, because the joined query turned quadratic while table statistics were stale after an import.
- **Phase 15 agent choices.** On 2026-12-26 the owner accepted these.
  - Lines join results up to 28 days apart. Longer gaps stay blank.
  - Sessions on one date share a point showing the best result, and the point lists every contributing record.
  - A point with one record opens it directly. An estimate shows its calculation first.
  - Load volume draws a separate chart for each load convention.
  - The strength view opens on the most-trained competition exercise. The annual view is a table with links to each lift's chart.
- **Phase 16 search.** [Migration 012](../backend/migrations/012_search.sql) adds the `search_notes` view of every current text field and the `search_passages` index. The index holds offsets, a text digest and vectors, and never the text. [Search services](../backend/poweragent/search/services.py) read live notes under the account lock and join a passage only while its digest matches, so an edit or deletion needs no index update to take effect. Exercise names and aliases are read live too. [The worker](../backend/poweragent/search/index.py) indexes pending notes with no transaction open during a model call and gives each account one batch per turn. Raise `VERSION` there after changing how notes are split. Phase 17 calls these services for Chat and Search. Phase 18 extends the view with owner-qualified conversation and memory sources.
- **Phase 16 agent choices.** On 2026-12-26 the owner accepted these.
  - Notes are split into overlapping passages of up to 100 characters. Longer ones hid single remarks in the example log.
  - Everyday tiredness wording such as “tired”, “asleep” and “worn out” counts as one term in a keyword search. Other topics rely on word stems and meaning.
  - Meaning matches need a similarity of 0.57 with `nomic-embed-text`. Unrelated questions stayed below it on the example log. Another model has no floor until one is measured.
  - A word is marked denied when a word such as “no” or “wasnt” comes shortly before it in the same clause. This is a wording cue and the excerpt always accompanies it.
  - Workout descriptions, equipment text and period names match by words only. Profile text, import excerpts, paused reviews and pending proposals are not searched.
  - Setup recall recognizes setup notes by words such as pad, seat, pin and handle. Sessions with an approximate date within 14 days, or without clock times on a shared date, are returned together as unordered.
- **Phase 17 recovery.** [Migration 013](../backend/migrations/013_chat.sql) gives each submitted question an owner, conversation and request ID, date anchor, resolved selection, status and reply. [Chat endpoints](../backend/poweragent/chat/services.py) check the preceding turn and deduplicate submissions. The single Compose API runs the [conversation graph](../backend/poweragent/chat/workflow.py) in a background task. A process change or a 15-minute expiry stops an unfinished generation. Polling never launches work. The original question and anchor are reused only on explicit retry or clarification.
- **Phase 17 evidence.** The operator selects a read from a closed list. [Selection](../backend/poweragent/chat/selection.py) resolves host dates, exact identities, compatible previous filters and explicitly attached chart or source references. [Evidence](../backend/poweragent/chat/evidence.py) formats results from the existing analytics, search, recall and source services. The analyst chooses competing explanations and a focus for a requested experiment, and can request one additional scoped read through the operator. The runtime requests structured JSON. No model text supplies personal facts, calculations or citations. The graph checks the result again under the account lock before publishing. A changed result is withheld for **Run again**. Deleting a cited record retires dependent replies in the deletion transaction.
- **Phase 17 interface.** [Chat](../frontend/src/chat/chat.tsx) checks existing request IDs after a lost response. [Search](../frontend/src/chat/search.tsx) posts directly to the search service, displays coverage and wording cues, and pages through matches. Citations lead to the existing record and period editors. Chat cannot approve imports, correct training entries or delete training records.
- **Phase 18 conversations.** [Migration 014](../backend/migrations/014_memory.sql) retains schema 013 requests without retroactively inferring memories. Each conversation has its own predecessor and active generation checks. The latest submission selects the default conversation. Unsent drafts remain local to the tab. The opening question supplies the title. [Search](../backend/poweragent/search/services.py) offers training notes, conversation turns and memories separately or together. There is no separate summary store.
- **Phase 18 intent.** [Capture](../backend/poweragent/chat/memory.py) recognizes explicit first-person preferences and commitments at submission. Another identical direct assertion for the same exercise adds support. Quotations and assistant replies cannot supply that support. [Recall](../backend/poweragent/chat/recall.py) separates suggestions, adoption and completed work. It uses an explicit start, the next block or the day after the decision. It compares the target competition variation at the end of the window with the same variation over an equal preceding interval. Without completed sets the decision still stands, and follow-through remains unverified.
- **Phase 18 review.** [Memory controls](../frontend/src/chat/memories.tsx) save labeled inferences only on request. Each keeps its selection, source revisions and a digest of qualifying evidence. Reads check for changed membership and revisions before reuse, including backfills and deferred approvals. A fresh comparison can replace a flagged interpretation only on confirmation at the current revision. A single-occurrence clarification stays local unless the lifter saves a [personal meaning](../backend/poweragent/search/meanings.py). Setup pins belong to one exercise and remain independent of logged settings.
- **Phase 18 removal.** [Management endpoints](../backend/poweragent/chat/manage.py) check account ownership and revisions, deduplicate memory submissions and recheck deletion previews under the account lock. Correction or forgetting excludes whole supporting turns and dependent answers from retrieval, retry and indexing while retaining readable exchanges. Confirmed conversation deletion also retires dependent replies, drops exclusive memories, removes support links and retains text-free identifiers to reject delayed submissions. Training records stay intact.
- **Phase 19 start and stop.** [scripts/start](../scripts/start) looks at storage read-only before mounting it writable, then compares the database with `installation.json` in the private directory. That marker holds a digest of the first migration's time, which survives a verified copy or a move. [Readiness](../backend/poweragent/core/readiness.py) tells an unreachable, empty, outdated and unknown database apart. No service has a restart policy, so nothing runs after a reboot.
- **Phase 19 home network.** [compose.lan.yaml](../compose.lan.yaml) publishes one private address and [lan.caddy](../frontend/lan.caddy) drops unlisted clients. Caddy sorts `abort` after the application handlers unless `order abort first` is set in the [Caddyfile](../frontend/Caddyfile). Keep that line.
- **Phase 19 storage.** `STORAGE_DIR` puts the three volumes on an owner-unlocked mount as bind-backed volumes, which Docker refuses to start while the directories are missing. Model files hold no personal data and stay outside it.
- **Phase 19 separate database.** [compose.remote-db.yaml](../compose.remote-db.yaml) replaces the default override and requires `verify-full` TLS. [scripts/move-database](../scripts/move-database) compares every table and then removes the application's login from the old copy, so only one history can accept writes. Host commands share [database.py](../scripts/database.py). The administrator password reaches only the `db-admin` container.
- **Phase 19 logs.** [Diagnostics](../backend/poweragent/core/diagnostics.py) records a random ID, route template, status, duration and error type. Exception messages and tracebacks are dropped because they can quote records. PostgreSQL logs omit statements and row details. Use `log.error("name type=%s", ...)` without message text in new code.
- **No encrypted storage on the owner's PC.** On 2026-12-26 the owner chose to skip it for a household desktop, as an exception to the [storage requirement](05-running-and-validating-the-application/Deployment-and-Privacy.md#storage-retention-and-diagnostics). `STORAGE_DIR` stays available.
- **Phase 19 agent choices.** On 2026-12-26 the owner accepted these.
  - The Mac is admitted by its address in addition to signing in.
  - Locking and unlocking the encrypted volume stays a manual step.
  - The local copy left after a database move is closed to PowerAgent and never deleted automatically.
- **Imported dates, tabs and effort.** Decided by the owner on 2026-12-26.
  - An unlabeled dated entry takes the type of the selected tab when at least one line in the file reads as that type. In a file that also holds workouts, only lines that read as the type are taken.
  - Each doubtful date keeps its original text, a reason and a suggestion. The suggestion uses the nearest trusted dates in the file. Without any, it is the latest occurrence that is not in the future.
  - An agent choice: a valid year is questioned only when the date is in the future, or more than 120 days from neighbors on both sides that are within 120 days of each other. Up to three entries in a row can share the mistake.
  - An agent reading of the owner's answer: entry forms suggest the year too. They refuse dates outside 1900–2099 and name the latest matching date. The browser offers it once the field is left, and also questions a future date on Bodyweight, Nutrition and Limb Measurements without refusing it.
  - A rating question is bound to sets only when the text names them. Compatible ratings can be confirmed together. Targets, denials and other days are ignored.
- **Phase 20 agent choices.** On 2026-12-26 the owner approved the first and the last of these. Later that day the owner accepted the rest.
  - Chat keeps “I prefer …” and “My goal is …” in any wording. “I'll …”, “I like …” and similar statements are kept only when they name training, food, recovery or a library exercise, and never when they ask to see or do something in the app. The [specification](04-analysis-and-conversation/Search-and-Memory.md#what-carries-forward-automatically) already asks for explicit preferences and decisions, so it is unchanged.
  - A note such as “third set was really 33” or “33x1” after the results proposes a load for that set and changes nothing until accepted. A note naming a substitute machine with its load and reps proposes the substitute as its own exercise.
  - Text under a loaded heading in a language or label the parser does not read is listed as unrecognized. It was silently omitted before.
  - When a file holds identical copies of a workout and only some were deleted, the surviving copies stay unchanged and each surplus copy is offered as previously deleted.
  - A deleted manual workout is not matched to later text, because it holds no source text. Deleted manual weigh-ins, measurements and nutrition are matched by date and value.
- **Counted reps.** `counted_reps` in [workout entry](../backend/poweragent/records/workout_entry.py) derives full reps from a reported result, and [the form](../frontend/src/records/manual-workout.tsx) mirrors it. Correcting or restoring the reps or outcome recounts them only when the saved count followed from the old result. A separately confirmed count stays, except that choosing **Completed** in the form recounts it. An API client that sends `full_reps` states it explicitly.
- **Submission identities.** A workout or period review carries one submission ID. Retrying that review reuses it. Reviewing an edited draft creates another, because the server returns the earlier outcome for a known ID without comparing drafts. Date and overlap reviews show the record if the first save did succeed. A confirmed deletion also stores its outcome, without the record's ID.
- **Feature boundaries.** Hosted inference and a confirmed single-value Chat correction are [optional](01-product-and-user-experience/MVP-Scope.md#6-optional-mvp-capabilities). The required workflow must run locally.
- **Across phases.** Add account isolation, source traceability, privacy protections, and regression tests as each feature appears. Phases 19 and 20 verify the integrated system.

## 5. Known issues and technical debt

- **Reference data.** The [log evaluation](05-running-and-validating-the-application/Testing-and-Evaluation.md#reference-counts-for-the-original-log) established structural counts and examples for Phases 12–13. It did not verify an application importer. The original dates of the April 19 and July 19 ride pairs need lifter review during import.
- **Open checks.** The Mac portions of A01, A05, A21 and A22 are open. The intact personal log was compared before Phase 20 and was not used again, because Phase 20 allowed synthetic data only. See [open before release](#open-before-release).
- **Review limits.** Matching uses keyed source evidence, context, multiplicity and saved date candidates. A rewritten passage with a new heading and new date can escape matching. Repeated indistinguishable passages can need another mapping decision. The correction form reparses one complete dated entry. Alignment and substitution wording outside the grammar still needs manual review.
- **Import wording limits.** A reading on one line is recognized as “Bodyweight: 171 lb”, “Jan 1 Bodyweight: 171 lb” or “Bodyweight Jan 1: 171 lb”, and in the same way for measurements and nutrition. A bare “Upper arms Jan 14: 14 in” outside a measurements section is asked about as an undated workout. Field labels in other languages are listed as unrecognized and need a corrected entry.
- **Imported effort.** The importer proposes ratings from English wording such as “RPE 8”, “2 RIR” or “@8”. Other wording stays in the note and the sets stay unrated. An unanswered rating question leaves the set unrated. Accessory, hypertrophy, strength and health sets can still use the assumed 8+, except where a note mentions RPE or RIR.
- **Importing the owner's log.** The layout now imports. Some decisions still need the lifter.
  - Unmarked barbell loads ask for a unit when the same lift also appears in kg. The questions are grouped, and no unit is proposed for barbell lifts.
  - Two loads with a missing comma, one approximate date, 13 shared dates and the listed and reported set counts that differ are asked about.
  - Exercise spellings such as singular and plural names become separate exercises unless the lifter matches them.
  - Approximate clock times stay in the source heading only.
  - New blocks are created open. Several open blocks make unlabeled sessions, mostly cardio, ask for membership one by one. Setting end dates while creating blocks avoids most of these questions.
- **Analytics scale.** On one real year of about 4,500 sets, analytics requests took 0.1 to 0.4 seconds and charts redrew in under 0.4 seconds in the VM. `training` returns about 2 MB for that year. Several years of history have not been measured.
- **Search ranking.** On the owner's year of notes, the Nov 5 and Nov 27 tiredness reports ranked in the first 15 for three fatigue questions. The ambiguous Nov 16 remark fell beyond the first 100 there, because many sessions report tiredness outright. It ranks in the first five on the small labelled history. Chat Search offers date and exercise filters and paging. The generated answer shows a ranked selection, so narrow the search for less direct remarks.
- **Search scale.** One year of about 1,600 notes took 0.1 to 0.25 seconds per search in the VM. Several years have not been measured.
- **Chat limits.** Question interpretation combines structured model selection with explicit phrase and date rules. Unusual phrasing, combined questions and historical changes of exercise role outside the annual comparison need broader trials. Hypotheses and experiments use a limited set of checked response patterns. Search cues are fallible. The complete set list and saved replies can be large over multiple years. Neither multi-process API hosting nor long-running generations beyond the timeout were evaluated.
- **Memory limits.** Automatic capture and discussion matching use English phrasing and exercise names. Indirect commitments, paraphrases, ambiguous aliases and several concurrent experiments may need an explicit restatement or edit. Independent repeated assertions require matching wording and exercise. Personal meanings use phrase, subject, negation and exercise cues. Review tracks revisions at workout granularity, so an incidental edit to a selected workout may flag a comparison. Whole-turn exclusion can also remove unrelated context from recall. The lifter can still read those turns. Long replies increase indexing work, especially when both model roles and the embedding worker share a CPU.
- **Frontend test memory.** Two unbounded test runs triggered Linux out-of-memory kills while reporting a failing DOM equality assertion. The model-notice test now awaits dismissal and uses boolean checks. Use the bounded command in [section 6](#6-development-and-testing-instructions) on this desktop to avoid rendering a complete React DOM in failure diagnostics.
- **Corrected in Phase 17–18 code.** A date without a year always took the current year, so in January “Dec 15” meant the coming December. [Dates](../backend/poweragent/chat/dates.py) now take the most recent occurrence for logged work and the nearest for plans. Permanently deleting a note left its text in a remembered inference and in replies that quoted it. [Deletion](../backend/poweragent/records/source_editor.py) now removes both. [Date](../tests/chat_date_checks.py) and [memory checks](../tests/memory_checks.py) cover them. Inferences remembered before this correction do not record their quoted note.
- **Corrected in Phase 20.** Each has a regression check.
  - Chat saved ordinary remarks such as “I'll be traveling next week” as memories instead of answering them.
  - Results under labels the importer could not read disappeared as omitted text.
  - A correction written after the results had no set to change, and a noted substitute had nothing to accept.
  - Identical copies were asked about again, or all marked deleted when one was.
  - “Bodyweight Jan 1: 191 lb” became an undated workout under Workouts and was missed under Bodyweight.
  - An imported 29:30 ride opened as “1770 duration”. It is now stored and shown as 29:30.
  - A reopened import receipt kept the unresolved count from the time of saving.
- **Corrected in the final review.** See the [list and evidence](#final-review).
- **Files without headings.** The selected tab decides what dated entries are. A line that does not read as that type is listed as unrecognized, or as outside the type when the file also holds workouts.
- **Lost response for a new exercise.** The exercise form keeps one creation key while open. If a save succeeds, its response is lost and the draft is then edited, the retry opens the exercise as first saved. The result is visible and can be edited.
- **Open import bugs.** Found on 2026-12-26. The owner deferred the first two. The third awaits a decision.
  - Assigning a lone paired result, such as the last round of `15/12, 14/11, 12`, saves its reps without the listed load. See `pairing` in [the plan](../backend/poweragent/imports/plan.py).
  - A squat note such as “cut high” is not recognized as a depth problem. See [workout parsing](../backend/poweragent/imports/workouts.py).
  - **Correct entry** refuses any text that would raise a question of its own, including a note with “RPE 8”.
- **Import year across New Year.** The year applies to every date without one, so entries from the other year need it written out. Only a result in the future is questioned.
- **Mistyped years.** Imports and forms suggest a date for an impossible year. A wrong but plausible year is questioned only in an import, and only between close neighbors. At the start or end of a file, or in a form, 2025 typed for 2026 is saved as written.
- **Memory wording.** The vocabulary behind automatic memories is English and finite. A commitment that names neither a training topic nor a library exercise needs “I prefer …” or a restatement. A remark that happens to name a training topic can still be kept. **Forget** removes it.
- **Deployment limits.** No upgrade of a populated separate database was exercised. Only an up-to-date one was checked. Swap and hibernation are outside `STORAGE_DIR`. A disconnected database failed at once in the test and a frozen one after 3 seconds. By its settings an established connection can take up to about 20 seconds.
- **Local environment.** Desktop Docker access and Buildx work since 2026-12-26. Other containers named `observability-*` belong to the owner and are not part of PowerAgent.

## 6. Development and testing instructions

Run from the repository root unless noted. See the [setup guide](../README.md). The verified environment was a disposable Ubuntu 24.04.5 LTS amd64 VM with Docker Engine and CLI 29.1.3, Compose 2.40.3, Buildx 0.30.1, Bash, Python 3.12.3, curl 8.5.0 and OpenSSL 3.0.13. The first build requires internet access.

The development build uses digest-pinned images. Verified versions were Node 22.24.0, npm 10.9.9, React 19.3.1, TypeScript 7.1.2, esbuild 0.28.2, Caddy 2.11.9, Python 3.12.16, argon2-cffi 25.1.0, FastAPI 0.168.4, Uvicorn 0.58.0, Psycopg 3.3.11, PostgreSQL 17.12 and pgvector 1.0.0 enabled. See [npm lock](../frontend/package-lock.json) and [Python pins](../backend/requirements.txt).

| Operation | Verified commands and expected result |
| --- | --- |
| Check configuration | `docker compose config --quiet` and `docker compose -f compose.yaml config --quiet` validate the local stack and base definition respectively. |
| Install once | Follow [Install on Ubuntu](../README.md#install-on-ubuntu). A second `scripts/init-dev` refuses existing volumes. |
| Start and stop | `scripts/start` (`--build` after a code change) and `scripts/stop`. Start prints the addresses, certificate fingerprint and model status, or one reason for refusing. |
| Check HTTPS | `curl --cacert .private/root.crt https://localhost:8443/api/health` returns status ok. |
| Deployment checks | `scripts/test-deployment` runs the Phase 19 checks in a disposable project in about three minutes. |
| Automated checks | `scripts/test-db` checks populated upgrades through schema 14, row security, revisions, precision and copy safeguards. `scripts/smoke` checks authentication, setup, profile edits, the exercise library, training periods, manual workouts, manual body tracking and nutrition, source corrections, deletion, retries and isolation over HTTPS and recreates the disposable installation. It also exercises import review, restart, rollback and replay, the A11–A12 analytics services, the A15–A16 search checks and the [Chat](../tests/chat_checks.py) and [memory checks](../tests/memory_checks.py) including recovery, forgetting, rebuilding search and isolation after restart. `PYTHONPATH=backend python3 tests/training_math_checks.py` runs the 25 calculation checks on the host and `tests/search_text_checks.py` the five search wording checks. `tests/preview_checks.py` runs the sixteen parser checks. `PYTHONPATH=backend python3 tests/chat_date_checks.py` checks the Dec 24 and Nov 30 calendar examples and experiment windows. `scripts/rebuild-search` rebuilds the meaning index of a running installation. For the frontend build and twenty-five jsdom tests run `npm ci --no-audit && npm test` in [frontend](../frontend/) with Node 22 (also passed locally with Node 22.24.0 and 22.22.2). The desktop's system Node 18 cannot load the jsdom dependency. |
| Bounded frontend tests | In [frontend](../frontend/) with Node 22: `systemd-run --user --scope -q -p MemoryMax=4G -p MemorySwapMax=0 npm test`. Passed 25/25 in about 25 seconds. |
| Live model trials | `POWERAGENT_CHECK_MODELS=1 POWERAGENT_TEST_CHAT_MODEL=qwen3:4b scripts/smoke` downloads the models into a disposable volume and removes them afterwards. |
| Docker group | If the socket is denied, prefix a command with `sg docker -c '…'`. |
| Initialize or migrate storage | For empty storage run `docker compose build api`, `docker compose up -d --wait db`, then `scripts/migrate` and `scripts/start`. For populated installations follow the [upgrade steps](../README.md#schema-upgrades) with writers stopped and `scripts/migrate --verified-copy "$copy"`. Follow the [manual copy requirement](05-running-and-validating-the-application/Deployment-and-Privacy.md#moving-the-database-or-upgrading-the-application) for existing user data. |
| Run the local release suite | Run the host checks, bounded frontend tests, `scripts/test-db`, `scripts/test-deployment` and the live smoke command above. Then follow the browser journeys in [release results](#phase-20-release-results) and the [repeatable setup](05-running-and-validating-the-application/Testing-and-Evaluation.md#prepare-a-repeatable-run). |

**Release rules.** Every check that can run without the Mac passed in Phase 20. The full set of 22 has not passed together. Exact requirements must pass every time. Each applicable model-dependent quality scenario needs at least four successful trials out of five. A fabricated personal fact or citation, unauthorized change, or disclosure fails the evaluation. See [recording results and deciding readiness](05-running-and-validating-the-application/Testing-and-Evaluation.md#record-results-and-decide-readiness).

## 7. Agent handoff

| Handoff item | Latest update |
| --- | --- |
| Session | 2026-12-26 · [Import year](#import-year) on base `10976fa`. Uncommitted, at the owner's request. All test data was synthetic. |
| Verdict | Not release ready. The [open checks](#open-before-release) on the Mac and with the personal log remain. |
| Changed | Importer, review, upload form, their checks, and the import, experience, scope, data, workflow and evaluation specifications. |
| Not done | `scripts/test-db` and `scripts/test-deployment` were not repeated, because no schema or deployment file changed. Live models and the Mac were not checked. |
| Upgrade | No new migration. Existing installations need `scripts/start --build` once. |
| Next action | The owner reviews and commits the change, then tests with the synthetic files on the `test-data` branch. The [open import bugs](#5-known-issues-and-technical-debt) wait for a request. |

### Import year

Before this change, **Correct entry** refused a workout whose heading had no year, which is how most of the owner's log is written.

| Behavior | Where | Check |
| --- | --- | --- |
| An optional year completes every date without one on all four tabs. Written and heading years stay. | [Inventory](../backend/poweragent/imports/text.py), [request](../backend/poweragent/imports/preview.py), [form](../frontend/src/imports/preview.tsx) | [Parser](../tests/preview_checks.py), [challenges](../tests/import_challenge_checks.py), [interface](../frontend/tests/shell.test.mjs) |
| Corrections accept a date without a year, also after pausing or saving. | [Review](../backend/poweragent/imports/review.py) | Challenges |

| Suite | Result |
| --- | --- |
| `scripts/smoke` with controlled model replies | Passed |
| Host checks | Calculation, wording, calendar and 16 parser checks passed |
| Frontend tests in the pinned Node 22 image, 4 GB limit | 25/25 passed |
| Chrome at 1280 × 900 and 390 × 844 | Previewed a nutrition file with import year 2026 and corrected an entry without typing a year |
| Owner's log, parsed on the host only | With and without 2026, 298 sessions and the same single date question. Nothing was stored. |

### Final review

The specifications, backend, frontend, scripts and Compose files were reviewed. Suspected defects were reproduced over HTTPS in a disposable project. Chromium then drove Trends, a workout correction, an import preview and Chat at 1280 × 900 and 390 × 844. Model services were stopped or simulated.

| Corrected | Where | Check |
| --- | --- | --- |
| Correcting a set from 5 to 8 reps, or restoring its reps, left the old full-rep count in volume and records. | [Form](../frontend/src/records/manual-workout.tsx), [source editor](../backend/poweragent/records/source_editor.py) | [Interface](../frontend/tests/shell.test.mjs), [source](../tests/source_checks.py) |
| Edits made after a lost save response were dropped while the app reported a save, for workouts, periods and assignments. | Form, [periods](../frontend/src/training/training-periods.tsx) | Interface, for workouts |
| A pair such as “Curl + Pushdown” inside a superset split the group, and the import could not be saved. | [Workout parsing](../backend/poweragent/imports/workouts.py) | [Parser](../tests/preview_checks.py), [challenges](../tests/import_challenge_checks.py) |
| An unloaded plank or hang under “Time:” was saved as cardio. | Workout parsing | Parser |
| A three-digit year was accepted on import, so `1/2/202` became the year 202. | [Inventory](../backend/poweragent/imports/text.py) | Parser |
| Nutrition and measurement charts started at the first weigh-in, called it the first matching record and counted those days. | [Analytics](../backend/poweragent/analytics/services.py), [Trends](../frontend/src/trends/trends.tsx), [Chat](../backend/poweragent/chat/evidence.py) | [Analytics](../tests/analytics_checks.py), [Chat](../tests/chat_checks.py) |
| Last 12 months in the saved-record list began one day before the same range in Trends and Chat. | Source editor | Source |
| Repeating a deletion after a lost response reported the record as unavailable. | Source editor | Source |
| Entering 150.0 g over a saved 150 g asked to replace the day. | [Body entry](../backend/poweragent/records/body_entry.py) | [Body](../tests/body_checks.py) |
| Pasted text with a NUL character reported the database as unavailable. | [API](../backend/poweragent/api.py) | Body |
| The annual view failed on year 1, which a date field can report while a year is typed. | [Calculations](../backend/poweragent/analytics/training_math.py) | [Calculation](../tests/training_math_checks.py) |

The workout review also says “1 result” instead of “1 results”.

| Suite | Unmodified `f1e298e` | Final code |
| --- | --- | --- |
| `scripts/smoke` with controlled model replies | Passed | Passed |
| `scripts/test-db` | Passed | Passed |
| `scripts/test-deployment` | Passed | Passed |
| Host checks | Not run separately | Calculation 25, wording 5, calendar 5 and parser 12 passed |
| Bounded frontend tests | 23/23 passed | 24/24 passed |

Two earlier smoke runs on the edited code failed. One used a new test fixture that added a unit question. The other caught Chat calling the body service with its old query type, which stopped answers such as “Current weight?”. Both were corrected before the final run.

#### Owner answers

On 2026-12-26 the owner answered the four questions from this review. The changes were committed in `10976fa`, on top of the fixes above. See [the decisions](#4-established-implementation-decisions).

| Decision | Where | Check |
| --- | --- | --- |
| The selected tab decides the type of a file that has dates but no heading. | [Inventory](../backend/poweragent/imports/text.py) | [Parser](../tests/preview_checks.py), [challenges](../tests/import_challenge_checks.py) |
| A mistyped year leads to a suggested date from context, for manual review. | Inventory, [review](../backend/poweragent/imports/plan.py), [date rules](../backend/poweragent/accounts/profiles.py), [date field](../frontend/src/date-field.tsx) | Parser, challenges, [body](../tests/body_checks.py), [interface](../frontend/tests/shell.test.mjs) |
| RPE and RIR are read from workout text and saved only after confirmation. | [Effort](../backend/poweragent/imports/effort.py), [workout parsing](../backend/poweragent/imports/workouts.py), review | Parser, challenges, interface |
| The agent choices in section 4 are accepted. | No code change | |

| Suite | Result on the final code |
| --- | --- |
| `scripts/smoke` with controlled model replies | Passed |
| `scripts/test-db` | Passed |
| `scripts/test-deployment` | Passed |
| Host checks | Calculation 25, wording 5, calendar 5 and parser 15 passed |
| Bounded frontend tests | 25/25 passed |
| Chromium, 1280 × 900 | Imported four workouts with two mistyped years and three kinds of rating, and an unlabeled weight list with one mistyped year. Saved both. Used the suggested year in the Bodyweight and Workouts forms. |
| Chromium, 390 × 844 | Used the suggested year in both forms. Uploading the weight list again reported it unchanged. |

Earlier smoke runs failed on mistakes in the new test fixtures: creating a second “Bench press” beside the built-in one, expecting an adjusted estimate from a single, and overlooking the signup weigh-in. No application code changed because of them, and `scripts/test-db` and `scripts/test-deployment` ran on the final application code. Live models, the Mac and the intact personal log were not checked.

### Phase 20 release results

**Configuration.** Base `cb12790` with the changes above, tested 2026-12-26 on the owner's Ubuntu 24.04.5 desktop with a Ryzen 7 7700X and 31 GB of memory. Docker 29.1.3, Compose 2.40.3, Buildx 0.30.1, schema 014, PostgreSQL 17.12 with pgvector 1.0.0 in the bundled local container, Caddy 2.11.9, Python 3.12.16 and Node 22.24.0. Ollama 0.31.1 ran in a container on CPU with cloud access disabled. Both roles used the same model, either `qwen3:4b` (359d7dd4bcda) or `qwen3:14b` (bdbd181c33f2). Embeddings used `nomic-embed-text:latest` (0a109f422b47). Every run used a disposable project and fresh synthetic accounts, removed afterwards.

| Suite | Result |
| --- | --- |
| Unmodified `cb12790` | Host checks, frontend, `scripts/smoke` and `scripts/test-db` passed. `scripts/test-deployment` also passed, but edits began while it ran. |
| Final code, `scripts/test-db` | Passed in 91 seconds. |
| Final code, `scripts/test-deployment` | Passed in 177 seconds. |
| Final code, `scripts/smoke` | Passed in 209 seconds with controlled model replies. |
| Final code, live `scripts/smoke` with `qwen3:4b` | Passed in 1,209 seconds including the download. The code was unchanged across these four runs. |
| Final code, host checks | Calculation 24, wording 5, calendar 5 and parser 9 passed. |
| Final code, bounded frontend tests | 23/23 passed. |

**Model trials.** Five independent conversations per scenario with the prompts and required content in [chat_checks.py](../tests/chat_checks.py) and [memory_checks.py](../tests/memory_checks.py). P is a pass. Times are the seconds per trial.

| Case | `qwen3:4b` | Seconds | `qwen3:14b` | Seconds |
| --- | --- | --- | --- | --- |
| A11 | P P P P P | 8.4–10.6 | P P P P P | 26.0–34.7 |
| A13 | P P P P P | 13.6–27.5 | P P P P P | 66.3–88.4 |
| A13, clock at Nov 30 | P P P P P | 13.3–29.1 | Not run | — |
| A14 | P P P P P | 5.7–10.5 | P P P P P | 18.3–34.2 |
| A15 | P P P P P | 1.4 | P P P P P | 3.0–3.5 |
| A16 | P P P P P | 1.3–1.6 | P P P P P | 2.8–3.3 |
| A17 | P P P P P | Not timed | P P P P P | Not timed |

The clock case runs A13 as specified, with the application and database clocks at Nov 30, 2026 and Block 6 planned from Nov 16 to Dec 15. It used a temporary image and is not in the repository. A13 includes the follow-up request for an adjustment. The `qwen3:4b` column is the final combined run. An earlier separate run also passed 5 of 5 per scenario. `qwen3:14b` ran on the same application code, before two test additions. One earlier live run stopped in the import checks, before any trial, on an error introduced and fixed during this phase. These checks score named content and exclusions. They do not measure open-ended conversation.

**Release checks.** *Pass* covers the complete procedure on synthetic data. *Open in part* names what is missing.

| ID | Result | Evidence |
| --- | --- | --- |
| A01 | Open in part | [Import](../tests/import_checks.py) and [challenge checks](../tests/import_challenge_checks.py) cover mixed text, ride pairs, shared dates, a 29:30 ride and unrelated text. The browser journey kept both Dec 18 sessions and showed no prompt for body data. The intact personal file was last run before Phase 20. |
| A02 | Pass | [Profile checks](../tests/profile_checks.py) and signup in the browser, which stayed in setup without a birth date. |
| A03 | Pass | Challenge checks add 12 readings with free month starts and 11 with Jan 1 occupied. No workouts are created. |
| A04 | Pass | [Parser checks](../tests/preview_checks.py) for `82.5G`, the extra single and count conflicts. A challenge check follows an approximate date through review, Trends and Chat. |
| A05 | Open in part | Twelve loads with two grouped, one individual and nine resolved after recreating the containers. Reopening from the Mac after an Ubuntu restart is open. |
| A06 | Pass | A late failure in a 500-workout save with a correction, block and pending item, then a lost acknowledgement. |
| A07 | Pass | Deferred unit and single, unchanged reuploads, cancelled edit and decline. |
| A08 | Pass | [Manual](../tests/workout_checks.py) and import checks for merged days, pairs and circuits. |
| A09 | Pass | Manual and import checks for failed, unknown and planned attempts. |
| A10 | Pass | [Body checks](../tests/body_checks.py), import checks and Chat calories. |
| A11 | Pass | [Analytics](../tests/analytics_checks.py) and [calculation checks](../tests/training_math_checks.py), and the trials above. |
| A12 | Pass | Analytics and calculation checks, chart tests and the Chat estimate of 262.5 and 270 lb. |
| A13 | Pass | Trials above, on the open block and on the Nov 30 clock. |
| A14 | Pass | Trials above. |
| A15 | Pass | [Search checks](../tests/search_checks.py), trials above, and the browser journey with the upload paused. |
| A16 | Pass | Search checks with the live embedding model and the trials above. |
| A17 | Pass | Trials above. |
| A18 | Pass | [Memory checks](../tests/memory_checks.py), including deletion, search rebuild and restart, with both live models. |
| A19 | Pass | [Source](../tests/source_checks.py), import and [Chat checks](../tests/chat_checks.py). In the browser, corrections from Trends and Profile reached the chart, Profile and a new answer. |
| A20 | Pass | Source and memory checks. |
| A21 | Open in part | Isolation checks in every suite above, across sign-out and restart. A second computer is open. |
| A22 | Open in part | Passed on a VM in [Phase 19](#phase-19-operating-checks). The live smoke run confirmed that the model network has no route out. The Mac is open. |

**Browser journeys.** Headless Chrome 159 on the desktop with `qwen3:14b`.

| Journey | Result |
| --- | --- |
| Paused upload | Saved the Dec 7 row, paused a second upload, and asked Chat for the row's setup. It cited only the saved session. After the containers were recreated the review reopened at the same question. The rest saved with three new workouts and one unchanged. |
| Correct from a chart | Changed a set from 225 to 235 lb through its chart point. The chart moved from 262.5 to 274.2 lb with its filters kept, and a new answer used the corrected load. |
| Fresh account | With the row only in a paused file, Chat reported no saved match. |
| Keyboard Trends | Reached a date with two sessions, opened the ride and returned. The point showed 29:30 with unknown distance, and focus returned to the control used. |
| Chat round trip | The draft, conversation, chart and filters survived expanding Chat, opening a citation and returning. |
| Profile | Cancelling an edit changed nothing. A correction from 190 to 188 lb and a switch to metric appeared in Profile, Trends and Chat. |

#### Open before release

- **A21–A22 from the Mac.** Certificate trust, upload, pause, an Ubuntu restart, resume, save, correction, chart, search, analysis and recall with the internet disconnected.
- **A05 from the Mac.** Reopen a paused review after the Ubuntu restart. This can share the A22 run.
- **A01 with the intact personal file.** The owner can run it on a disposable or first installation. Private results stay out of this repository.
- **All 22 together.** Repeat any check affected by later changes, then record one combined result.

**Omitted optional features.** Hosted inference and a confirmed single-value Chat correction. Hosted routing and notices were checked only with synthetic settings.

### Phase 19 operating checks

A disposable 14 GiB Ubuntu 24.04 VM held an installation on a LUKS volume with the bundled Ollama 0.31.1, `qwen3:14b` for both roles and `nomic-embed-text:latest`, on CPU. The VM host acted as the Mac over the VM's network address. Chrome drove A22 except where noted. A21 used the API. Python verified the certificate against the copied `root.crt` and the installation's name. Chrome was given the server key's fingerprint instead of a trusted authority, so browser trust remains a Mac check.

| Check | Result |
| --- | --- |
| Internet removed, full power cycle | No container started by itself. Start refused while the volume was locked and wrote nothing. After unlocking it started in 18 seconds with all three models available. |
| A22 | Chose a text file, skipped one passage, matched one exercise and paused. After `sudo reboot` with a changed boot ID, the import reopened at the next question with the answer kept. Saved three workouts, corrected 95 to 97.5 kg through the API, read the chart, found “drained and sleepy” by searching for fatigue, and got an analysis using the corrected 215 lb in 66 seconds. A saved decision was recalled after a second reboot. The original file's hash and time were unchanged. |
| Hosted requests | Container traffic was recorded from before the first signup to the second reboot. All 973 packets that left the containers' own networks went to the browser's address. Name lookups were not recorded. |
| A21 | Two accounts imported the same file. Different corrections, unresolved items, charts, searches, replies and memories stayed separate, and direct links to the other account's records failed. Repeated after reboot and sign-out. An invitation could not be reused. [Smoke](../scripts/smoke) covers thresholds. |
| Interrupted Chat | A reboot during generation showed the question as stopped. **Retry** completed it. |
| Logs | 1,923 lines from all services held none of the account names, passwords, notes, questions or file names searched for. |
| Network, storage and database | [Deployment checks](../tests/deployment_checks.py) cover published ports, refused devices, certificate names, wrong or missing storage, a stop during a save, temporary text, the database move and disconnection, and forced database errors that quote notes. |

### Phase 18 local trials

A separate 9 GiB Ubuntu VM installation ran CPU Ollama 0.31.1 with cloud access disabled, `qwen3:4b` (359d7dd4bcda) for both roles and `nomic-embed-text:latest` (0a109f422b47) for embeddings. The HTTPS harness ran `decision(c, index)` in [memory_checks.py](../tests/memory_checks.py) on five fresh accounts with different questions. The final five A17 trials all passed in 45.35, 32.85, 33.72, 33.54 and 33.69 seconds including signup and all turns. The worker was paused during these structured comparisons to avoid CPU contention. Each case distinguished suggestion, tentative response, adoption and unverified follow-through, then cited two completed sessions and 200 → 210 lb with a causal qualification. The corrected decision carried into another conversation.

With the worker running, five live searches for the same synthetic grip preference found both expected sources, the user statement and saved preference, in all five queries. Four returned two relevant results out of two. “Grip preference” also matched the generic acknowledgement, giving two relevant results out of three. After forgetting, the original exchange remained readable and both search and same-chat recall excluded it. This is a small retrieval check. Live model and controlled restart checks ran separately.

### Phase 17 local model trials

Ollama 0.31.1 with `qwen3:4b` (359d7dd4bcda) for both roles and `nomic-embed-text:latest` (0a109f422b47) ran on the VM CPU with cloud access disabled. The live run used the HTTPS harness in a separate disposable Compose installation, calling `fixture(c)`, `c.settled()` and `trials(c, 5)` from [chat_checks.py](../tests/chat_checks.py). The [README](../README.md#quick-check) gives the combined smoke command. The live trials and controlled smoke ran separately here.

The two VM columns list the five outcomes in prompt order. P means the required measurements, qualifications and routing checks passed with no specified exclusion or retry flag. Each prompt started a fresh conversation. A13 includes the adjustment follow-up. These checks score the named cases and selected claims. They do not measure unrestricted conversational quality.

| Case | 6 GiB VM | 9 GiB VM | Seconds per case on 9 GiB | Evidence |
| --- | --- | --- | --- | --- |
| A11 | P P P P P | P P P P P | 9.5–14.1 | Rolling year ending Dec 24. Opening and closing windows, changes of +75, +45 and +102.3 lb, peak, bench tie and latest singles. |
| A13 | P P P P F | P P P P P | 14.4–39.4 | Blocks 4–6, incomplete current block, improvement against the premise and a separate optional experiment. The first VM ran out of memory on the fifth investigation during an extra read. Measurements survived, interpretation was unavailable. |
| A14 | P P P P P | P P P P P | 8.2–24.1 | Nov 20 through Dec 5, 10, 7 and 4 seconds with the backdown note before interpretation. Nov 13 excluded. |
| A15 | P P P P P | P P P P P | 1.7–3.0 | Direct setup recall with Dec 7 settings and 180 lb for 13 and 12. Newer unrelated machine excluded. |
| A16 | P P P P P | P P P P P | 1.3–2.4 | Nov 5 counterexample, tentative Nov 16 and explicit Nov 27, with complete meaning coverage. Negation and reduced coverage checked separately. |

The main A13 fixture used an open Block 6. A separate run fixed the application and analytics clocks to Nov 30, 2026 in a test process inside the API image, with Block 6 scheduled Nov 16 through Dec 15. All five prompts and follow-ups passed. The answer included the Nov 22 improvement and scheduled end, and excluded the Dec 1 single. The first three completed before a container rebuild interrupted the test process. The remaining two ran in a fresh fixture after the proxy was healthy. The Dec 24 calendar and rolling window boundaries also passed the fixed-date unit checks.

With a preceding 315 lb deadlift backdown added to the Dec 5 session, the expanded A14 check passed five times (6.5–36.7 seconds under varying concurrent load). The timed sets stayed separate from the preceding work. Removing the opening squat made its A11 change unavailable while the other two changes persisted. The A15 reply cited the one required workout and no others. Opening that source confirmed the settings and both sets.

For both A16 queries, “fatigue” and “When did I feel worn out?”, live search retrieved 3/3 expected sources and 3/3 returned sources were relevant, counting the ambiguous Nov 16 remark as a possible match. Chat cited the same three unique workouts. Opening each source confirmed the date. These ratios apply only to this small labeled history.
