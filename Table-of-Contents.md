# Personal training assistant | Table of contents

## Project overview

The app helps you understand your training history and decide what to change. You can log a session in your own words, explore trends across training blocks, and ask questions that connect performance with technique notes, bodyweight, nutrition, and training goals.

For example, you might ask, *“My squat has stalled over the last three blocks. What changed, and what could I try next?”* The assistant should show which sessions it compared, explain what the evidence supports, and suggest small adjustments you can evaluate. Later, you can revisit that conversation and check what happened after you made a change.

The MVP covers completed and ongoing training. Program planning stays in your existing workflow. Predictions, full program generation, automatic coaching, and external research are outside the first release.

## Principles that guide the project

1. **You make the training decisions.** The assistant offers analysis when asked. Uploads can prompt you to resolve ambiguous data, but they never trigger unsolicited training advice.
2. **Logging should fit the workout.** Keep forms fast and accept flexible text, mid-session changes, and mixed units. Ask for review when an interpretation affects the training record. Leave informal wording alone.
3. **Every conclusion should be traceable.** Preserve original entries and corrections. Distinguish recorded facts, calculations, inferred observations, and general training knowledge. Make it easy to inspect the evidence and challenge an interpretation.
4. **Respect individual training goals.** An exercise’s role, a block’s success, and the meaning of a note depend on the person and the period being analyzed. Users can override classifications and correct remembered conclusions.
5. **Support local operation and configurable models.** Database location and model choices can change independently. The MVP assumes permission to share all categories of personal data with configured models. Individual sharing controls in Profile will follow the MVP.

## Design documentation

Start with [MVP scope](docs/01-product-and-user-experience/MVP-Scope.md) for the release criteria. Each numbered section links to its folder in [docs](docs/). Select a filename to open a specification. [Testing and evaluation](docs/05-running-and-validating-the-application/Testing-and-Evaluation.md) maps each release criterion to a repeatable check.

These documents evolve with the application. When a design decision changes, update the affected specifications and this index together.

### 1. [Product and user experience](docs/01-product-and-user-experience/)

| Specification | Coverage |
| --- | --- |
| [MVP-Scope.md](docs/01-product-and-user-experience/MVP-Scope.md) | Core user questions, release criteria, optional features, and boundaries between describing results, investigating causes, and suggesting incremental changes. |
| [User-Experience.md](docs/01-product-and-user-experience/User-Experience.md) | Signup, Upload, Trends, Profile, and full-screen Chat. How the side panel follows you across pages, how to correct a chart’s source data, and how the global unit preference affects charts and replies. |

### 2. [Training records and their meaning](docs/02-training-records-and-their-meaning/)

| Specification | Coverage |
| --- | --- |
| [Exercise-Library.md](docs/02-training-records-and-their-meaning/Exercise-Library.md) | Small editable starter library, optional classification, personal aliases, separate histories for machines and grips, six exercise types, the three initial competition lifts, dated role changes, lift links, and editable assignments from 18 fixed muscle groups. |
| [Workouts-and-Sets.md](docs/02-training-records-and-their-meaning/Workouts-and-Sets.md) | Session dates and time of day, exercise order, supersets and circuits, load conventions, set purpose, RPE, fractional reps, attempt outcomes, timed efforts, cardio, and extra sets found in notes. |
| [Training-Blocks-and-Phases.md](docs/02-training-records-and-their-meaning/Training-Blocks-and-Phases.md) | Block goals and import confirmation, workout descriptions, optional program labels, merged and continued days, boundary changes, overlaps, and optional end dates for both blocks and independent phases. |
| [Profile-and-Body-Tracking.md](docs/02-training-records-and-their-meaning/Profile-and-Body-Tracking.md) | Required and optional signup fields, sports and lifting experience, competition preferences, drug history, body proportions, weigh-ins, circumference tracking, and daily nutrition. |

### 3. [Data entry and integrity](docs/03-data-entry-and-integrity/)

| Specification | Coverage |
| --- | --- |
| [Entry-Import-and-Review.md](docs/03-data-entry-and-integrity/Entry-Import-and-Review.md) | Model-free forms and type-specific text imports. Individual and grouped decisions, final save, unresolved items, incomplete records, approximate dates, repeat uploads, restart recovery, and source retention. |
| [Data-Model-and-Units.md](docs/03-data-entry-and-integrity/Data-Model-and-Units.md) | Account ownership, record relationships, validation, resistance types, corrections, input units, display precision, and measurement methods and default ranges for sitting height, femur length, and wingspan with personal overrides. |
| [Application-Services.md](docs/03-data-entry-and-integrity/Application-Services.md) | Shared validation and permissions, concurrent edits, workout changes, field restoration, permanent deletion, all-or-nothing import saves, and how corrections affect charts and Chat. |

### 4. [Analysis and conversation](docs/04-analysis-and-conversation/)

| Specification | Coverage |
| --- | --- |
| [Training-Analytics.md](docs/04-analysis-and-conversation/Training-Analytics.md) | Overall and equipment-filtered records, rep bests, RPE-adjusted strength estimates, muscle volume, training frequency, annual progress, block and phase comparisons, and limits on causal claims. |
| [Search-and-Memory.md](docs/04-analysis-and-conversation/Search-and-Memory.md) | Search inside Chat, personal expressions, pinned setups, persistent conversations, and relevant profile context. How the lifter saves, revisits, corrects, or forgets conclusions and deletes conversations. |
| [Assistant-Workflows.md](docs/04-analysis-and-conversation/Assistant-Workflows.md) | Automatic routing between operator and analyst, LangGraph import and Chat workflows, model data sharing, date and block defaults, follow-ups, expandable evidence, and interrupted requests. |

### 5. [Running and validating the application](docs/05-running-and-validating-the-application/)

| Specification | Coverage |
| --- | --- |
| [Deployment-and-Privacy.md](docs/05-running-and-validating-the-application/Deployment-and-Privacy.md) | On-demand Ubuntu hosting, Mac access over the home network, invitation-only registration, database location, model setup and status, account notices, personal data boundaries, and restart behavior. |
| [Testing-and-Evaluation.md](docs/05-running-and-validating-the-application/Testing-and-Evaluation.md) | All 22 MVP release checks, five-run model evaluations, reference log counts and examples, independent calculations, search quality, Chat evidence, account isolation, and local restart testing. |

## Scope decisions to carry forward

- **Deployment.** Start and stop PowerAgent on Ubuntu as needed. Access it from the Mac over the home network. Saved state and paused reviews survive restarts. Automated backups and disaster recovery are outside the MVP. Verify a manual copy before schema migrations involving existing user data.
- **Accounts.** Issue single-use invitations on Ubuntu for local username and password registration. Keep histories, personal settings, imports, and conversations separate. All accounts share the operator and analyst models configured by the installation owner. Disclose model data sharing at signup and notify all accounts when enabling hosted inference from a local configuration. No account time zone setup is needed.
- **Signup.** At first login, require date of birth, gender, height, bodyweight, and preferred units to complete profile setup. Offer the remaining profile questions during signup. Once both lift choices are answered, the three initial competition lifts are the selected squat, bench press, and selected deadlift.
- **Exercise history.** Start with two or three exercises per muscle group. Allow unclassified movements. Initial competition choices cover historical imports. Preview the outgoing variation and affected links on a switch. Confirm generic names before saving aliases. Keep weighted and unweighted versions of the same grip and execution together. Split distinct variations within a heading in source order.
- **Bodyweight.** Import only confirmed entries. Exclude workout notes. Use the first of the month for month-only readings unless that date already has a weigh-in, in which case skip the monthly entry.
- **Upload type.** The selected tab determines what gets imported. A Workouts upload ignores weigh-ins, measurements, and nutrition, even when they appear in the same file. The user can reuse the file on another tab.
- **Import weight units.** Apply explicit units, clear exercise context and confirmed exercise defaults in that order. Use a per-upload override or the account default for unmarked weights, initially lb for the owner. Keep this separate from display units.
- **Workout dates.** Use a 4 AM cutoff only for new manual workout date defaults. Review each newly shared date before matching duplicates. Allow corrections or confirmation of distinct sessions, including when adding or editing a workout manually. Reuse confirmed decisions for unchanged source occurrences.
- **Import review.** Reconcile source coverage, flag contradictions and show unrecognized text. Save all ready changes together after a final summary. Group fixes within one upload and respect individual decisions. Keep independently confirmed data usable. A pending unit withholds load calculations. A pending date withholds the incoming workout. Bypassed proposals remain outside history until approved in Upload. Review progress survives restarts and failed saves.
- **Saved records.** Allow structural workout edits and restoration of individual values as new corrections. Review conflicting edits before saving. Deleting a whole record requires confirmation and is permanent. Leave previously deleted import matches unselected.
- **Block membership.** Allow open-ended blocks across uploads. Confirm closure. Default to the block covering the logged date, including for cardio. Review ambiguous overlaps. Every workout has a description field. Week and day are optional within a block and always blank for unassigned workouts. Explicitly unprogrammed workouts remain unassigned. A session can cover multiple days, and several sessions can share one program day.
- **Chat edits.** Treat correcting one clearly identified value with a preview and confirmation as an optional MVP feature. Broader conversational entry can wait.
- **Assistant workflows.** The operator controls tool use and calls the analyst automatically when needed. Carry compatible filters into follow-ups. “Last few blocks” includes the ongoing block among three. Lead with a concise answer and offer **Show evidence**. Retry stopped generations only on request.
- **Search and memory.** Search notes, conversations, and saved memories inside Chat. Remember explicit preferences and decisions automatically. Let the lifter choose which interpretations, phrase meanings, and setups to save. Flag outdated conclusions and confirm replacements. The assistant may use relevant drug history under the existing account and hosted-inference rules.
- **Training analytics.** Rank each lift across equipment by default. Separate observed singles, unadjusted estimates and RPE-adjusted estimates. Accept RPE from 0 through 10 and preserve approximations without treating them as exact. Compare annual progress using the best completed singles in the first and last 28 days. Count full reps, separate primary and secondary sets, and report training days alongside sessions.
- **Planned versus completed training.** Treat comparison with exported Google Sheets plans as a separate extension. The MVP should work with recorded workouts alone.
