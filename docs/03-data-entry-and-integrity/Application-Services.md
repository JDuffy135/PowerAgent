# Application services

[Table of contents](../../Table-of-Contents.md) · [MVP scope](../01-product-and-user-experience/MVP-Scope.md) · Data entry and integrity · 9 of 14

When a lifter corrects a weigh-in from 2,000 lb to 200 lb in Trends, Profile and the next Chat answer should agree with the chart. All three read the same dated weigh-in. The source editor still shows the original entry and how it changed.

## Shared responsibilities

Keep the following responsibilities in the backend. They can run together in the local application. The browser and model tools use the same operations, with different permissions. The database location and the choice of model do not change the rules.

| Service | Requests it handles | Result |
| --- | --- | --- |
| Account and profile | Complete setup, read or change personal information, select units, preview or reset proportion thresholds | The signed-in lifter’s settings and derived values, including a link to the current weigh-in |
| Training records | Enter, inspect, edit, and permanently delete workouts, daily nutrition summaries, weigh-ins, and circumferences | A saved record with stable identifiers, confirmation of deletion, or a specific validation or review issue |
| Exercise library and training periods | Find an identity, edit aliases or dated settings, manage blocks and phases, review workout assignments | Matching records, a preview of affected dates and sessions, or the confirmed changes |
| Import and review | Process one selected type, resume a review, apply decisions, save or cancel, resolve deferred items | Durable review progress, a summary before saving, and actual outcomes afterward |
| Trends and evidence | Select eligible history, calculate results, retrieve contributing records and relevant notes | Results with units, scope, coverage, exclusions, and references that open the source editor |
| Conversation and memory | Search notes, chats, and memories, manage personal meanings and pinned setups, revisit conclusions, forget memories, and delete conversations | Dated results linked to evidence, saved decisions, and the effects of confirmed changes |

Use ordinary application logic for ownership checks, clear parsing cases, validation, unit conversions, calculations, and writes. Manual entry, source correction, Profile, and chart lookups stay usable when a model is unavailable. A paused import does not block Chat. A failed Chat request does not interrupt review.

## Who can do what

Determine the account from the signed-in session. Check ownership of the target and every referenced record, including parents, group members, proposed matches, and source excerpts. For example, a user who owns a workout still cannot attach another account’s block to it. A direct link to an inaccessible record reveals no personal details.

| Caller | Allowed operations | Boundary |
| --- | --- | --- |
| Signed-in lifter using a form or source editor | Enter data, inspect evidence, edit a record, restore a field, or confirm permanent deletion | A calculated total opens its contributors. Only the source editor offers whole-record deletion. |
| Import processor | Read relevant matches for the selected type, parse text, and prepare proposals | Work stays in the owner’s upload until the lifter chooses **Save import**. |
| Lifter reviewing an upload | Decide individual or grouped items, confirm a summary, or approve a deferred change | Group decisions apply only within one upload. Approval applies only to the displayed items. |
| Chat and analysis tools | Retrieve the account’s relevant records and calculations, cite sources, and suggest interpretations | A model cannot execute arbitrary database changes, approve a proposal, or treat instructions in a note as permission to act. |
| Lifter managing Chat history | Save an interpretation, correct or forget a memory, confirm an updated conclusion, or preview and confirm conversation deletion | The underlying workouts and measurements remain intact. |

**Optional Chat correction.** If included, let Chat prepare one unambiguous field change. Show the dated record, field, current and proposed values, and units. Bind confirmation to that preview and recheck it before saving. A changed target requires a new preview. Cancellation or ambiguity leaves history untouched. The [source editor](../01-product-and-user-experience/User-Experience.md#correct-a-value) remains available regardless of this feature.

Apply account isolation to search, duplicate checks, saved summaries, background work, and any cached results. A resumed job retains its original owner. On sign-out, clear personal content and ignore late responses from the previous account. Keep routine and analytical model choices independent. The operator controls tool execution. The analyst requests additional evidence through the operator.

## Reading records and evidence

1. **Resolve the selection.** Use stable record IDs for specific entries. For a period, retain the actual dates, filters, and applicable exercise settings. Use the host’s calendar for relative dates. A chart selection becomes Chat context only through [Ask about this](../01-product-and-user-experience/User-Experience.md#ask-about-a-selection). An ordinary question can independently request saved history.
2. **Select eligible records.** Use current accepted values. Keep unresolved proposals out of factual results, including when their wording appears in a saved note. Preserve accepted approximations, unknowns, and explicit zeroes. Resolve exercise roles and muscle assignments on the logged date.
3. **Calculate over the whole selection.** Use all eligible records for numerical questions. Count each contributing set once in an overall total, even when several filters match. Search can supply supporting notes. For an annual comparison, return compact summaries, relevant attempts, gaps, and links to the underlying sessions.
4. **Return inspectable evidence.** Show the interpreted range, units, and exclusions. A chart point summarizing several entries exposes the contributors first. A dated Chat citation opens the same source record. Identify the relevant exercise occurrence and set when applicable. Distinguish an empty result from a failed lookup.

For example, the rides originally labeled July 19 lasted 34:30 and 28:00. Once the dates are corrected, a period covering both rides totals **1:02:30** and links to both records. Editing the second ride targets its ID. Neither the shared date nor the matching headings identify which duration to change.

### Search and memory operations

Follow [Search and memory](../04-analysis-and-conversation/Search-and-Memory.md) for keyword and semantic retrieval. Direct searches return dated results without generating an answer. Enforce the same account and source checks on indexes, summaries, cached results, and conversation history. The [MVP sharing rules](../04-analysis-and-conversation/Assistant-Workflows.md#model-configuration-and-personal-data) allow configured models to receive relevant context from any personal data category, including optional drug history, without a separate sharing prompt.

Remember explicit user preferences and decisions automatically. Require a user action to save an assistant interpretation, generalize a phrase correction, or pin a setup. These actions leave workout records and exercise assignments intact.

Exclude forgotten conclusions before supplying context to any model, including when continuing the original conversation. For permanent conversation deletion, preview and recheck the affected memories before confirmation. Remove the exchange, summaries, and memories supported only by it together. Prevent delayed indexing or pending replies from recreating deleted material.

## Saving a change

Use the same sequence for a manual submission, source correction, accepted import change, and approved deferred item. Apply the [data model and unit rules](Data-Model-and-Units.md) at the point of saving, even when the browser has already validated the input.

1. **Identify the action.** Distinguish a new entry from a change to a specific record. Carry the entered quantities and units, source or review reference, and the saved values on which an edit was based. Give each submission an identity so retrying it can return its existing outcome. Two separately submitted workouts can legitimately be identical.
2. **Check the current state.** Verify ownership, required fields, dates, units, relationships, and duplicate rules. Convert accepted quantities once from the entered values. Validate the resulting record as a whole, including unchanged fields. Return the affected field or review item when a check fails. Keep the user’s input available.
3. **Preview consequences where required.** Show affected dates, settings, sessions, and conflicts before applying a change that needs review. Recheck the preview when the user confirms it. A new overlap or a changed incoming match can invalidate an earlier choice.
4. **Save related changes together.** Keep each record change, its dependent updates, and its correction history consistent. For example, a workout assignment and the approved expansion of its block must succeed together. A failed change leaves the prior record usable.
5. **Return the outcome.** Identify what changed, which records can be opened, and which results need refreshing. Distinguish a successful save followed by a failed chart refresh from a failed save. In the former case, retry the read.

### Concurrent edits

Compare the record version the lifter opened with the current version as part of the write. If another tab or device saved a change, stop and show three values for each affected field — **When opened**, **Currently saved**, and **Your edit**. Keep the draft available. Let the user review their changes against the latest record and save again or discard the draft. Require review even when the two edits affect different fields.

Apply this check to structural changes, restorations, deletion previews, and import updates. A newer change requires renewed confirmation. If the target has been deleted, explain that it is unavailable and prevent the stale action from recreating it.

### Workout date review and source matching

On entry, import, date edits, restoration and deferred approval, compare proposed workout dates with every relevant saved and incoming workout. Run [date review](Entry-Import-and-Review.md#review-shared-workout-dates-first) before duplicate matching. Exclude self-edits and recover earlier decisions for verified unchanged occurrences. Keep submitted drafts intact and show any new date conflict before writing. Confirming a shared date alone never authorizes merging or overwriting.

Recheck group membership and affected record versions inside the transaction. If two devices independently add a session for a free date, the second commit must pause for date review. Recompute matches, dated roles, block choices and affected periods after a correction. Keep original evidence separate from [matching outcomes](Entry-Import-and-Review.md#repeated-uploads-and-corrections). An approved correction to a saved session made during import commits with the other approved changes.

### Rules that span records

| Action | Service behavior |
| --- | --- |
| Complete [initial setup](../02-training-records-and-their-meaning/Profile-and-Body-Tracking.md#account-setup) | Require the five signup inputs. Save the initial weigh-in once and derive age from date of birth. Leave unanswered lift choices pending. Initialize the small editable library once. Apply initial competition selections across historical records. Keep the import weight default independent of display units. |
| Correct a [workout](../02-training-records-and-their-meaning/Workouts-and-Sets.md) | Address the occurrence and set by ID. Preserve neighboring sets, rounds, and notes. Keep unknown reps distinct from a miss. Omit a load-only occurrence with no result or notes and prevent an empty workout. |
| Move a workout outside its assigned block | Ask the lifter to keep and expand the original block, choose another block, or leave the session unassigned. Preview affected dates and overlaps. Explicitly unprogrammed sessions stay unassigned. |
| Switch a competition preference | Preview the outgoing variation, incoming competition role, and affected aliases and links. Commit only approved changes together and refresh the periods affected. |
| Change an [exercise setting](../02-training-records-and-their-meaning/Exercise-Library.md) | Preview the selected settings and affected dates. Preserve later changes for a dated edit. Apply **Correct all history** only to the settings selected. |
| Continue an open block | Match its saved identity. New sessions leave the end blank. Closing it requires confirmation and review of displaced sessions. |
| Edit a [block or phase](../02-training-records-and-their-meaning/Training-Blocks-and-Phases.md#editing-boundaries-and-resolving-overlaps) | Resolve displaced workouts before shortening a block. Unassigning clears program labels and retains the description. Widening a range leaves prior assignments intact. A phase changes the comparison period without moving workouts. |
| Correct a weigh-in | Reevaluate the latest date and time. Ask the lifter to resolve an ambiguous order. An older reading imported today does not automatically become current. |
| Edit daily nutrition | Check the destination date for an existing summary. Recalculate an estimate from complete macros when supplied kcal are absent. Keep supplied kcal intact. |

## Editing and deleting saved records

### Edit a workout

Allow the lifter to add missing exercises or sets, remove duplicates, reorder exercises and sets, and change supersets, circuits, or rounds. Preview the resulting workout before saving. Preserve the IDs, notes, and results of surviving entries. Validate group membership and order, then save the changes together. Removing an exercise occurrence leaves its library identity and other workouts intact.

If an edit would leave the workout empty, require the lifter to keep some session content or use the separate deletion flow. Removing a set from a retained workout is a correction to that workout. Preserve the original source and record the structural change.

### Restore a field

**Restore this value** previews a previous field value with its original unit alongside the current value. Run the same validation, conflict checks, and dependent previews as a new edit. For example, restoring a date can require a block decision. On confirmation, append a correction and preserve unrelated edits and all earlier revisions. This action applies to a single field on an existing record.

### Permanently delete a record

1. Open the individual workout, weigh-in, circumference observation, or daily nutrition summary. Show its date, identifying details, and what will be removed. For a workout, include its exercises and sets. Explain that the action cannot be undone.
2. Require **Delete permanently** to confirm. Cancellation leaves everything intact. Recheck ownership and the reviewed version before deleting.
3. Remove the record, its dependent entries, correction history, and evidence and review items belonging only to it in one transaction. Preserve shared evidence needed by other records, exercise definitions, blocks, and independent records. A deleted record has no archive or restore action.
4. Remove it from search and calculations, refresh affected results, and reevaluate current weight when applicable. Existing citations show that the source is unavailable. A prior answer cannot supply the deleted record as current evidence.

A retry of an earlier save or approval cannot recreate a deleted record. Create the minimal account-scoped [deletion marker](Data-Model-and-Units.md#revisions-and-permanent-deletion) during deletion. A fresh matching upload shows **Previously deleted**, unselected. Require explicit individual selection and **Save import** to create a new entry. It cannot restore the deleted record’s ID or revision history.

## Import and review boundaries

Follow [Entry, import, and review](Entry-Import-and-Review.md) for the full workflow. Reconcile passage coverage independently of the parser, including unrecognized text. Keep progress durable across browser and host restarts. A temporary upload, a saved record, and a deferred proposal have different lifetimes.

| Action | What persists | Effect on saved history |
| --- | --- | --- |
| Parse, review, pause, or resume | Selected tab, relevant entries, pending questions, individual and group decisions, and review position | None. Proposed exercises, blocks, and changes stay in the preview. |
| **Cancel import** | Discard the pending upload and its decisions. Remove the app’s temporary file. | None. No unresolved items are created. |
| **Bypass all reviews** | Retain decisions and show the summary with unanswered questions identified. | None until **Save import**. |
| **Save import** | Recheck matches and permissions. Retain relevant evidence, outcomes, and deferred items. Discard the temporary file on completion. | Save only ready portions. Report creations, updates, unchanged matches, omissions, and outstanding questions separately. |
| **Edit** or **Decline** a deferred item | Keep the revised proposal pending or close it as declined. | None. |
| **Approve** a deferred item | Recheck the current record and record the decision with the change. | Apply the validated change once. Create a withheld record only when it meets its minimum requirements. |

Commit [independently usable portions](Entry-Import-and-Review.md#partially-resolved-workouts). A withheld workout has no live training record. For a saved workout, approving a field fills it on the existing target. Recheck dependencies and update only affected results. For example, unit approval can add load volume without adding another set or changing rep totals.

For the Mar 16 bench entry, the lifter can confirm `82.5G` as 82.5 kg and defer the 100 kg single mentioned in the note. After saving, the listed sets contribute to results. The note remains readable, but the single stays out of performance history until approved. Reimporting the original text must preserve the correction and link to the existing question.

**Save import** commits all ready records, confirmed related changes, retained evidence, review outcomes, and unresolved items in one transaction. Intentionally deferred values stay outside the ready records. If a new conflict or a failed write prevents completion, roll back the entire transaction. Preserve the review separately so the lifter can resolve the issue and retry without repeating earlier decisions.

If the browser loses the response, check whether the transaction committed. Return the saved outcome if it did. Otherwise reopen the review or summary. A repeat upload is a separate action and follows the [matching rules](Entry-Import-and-Review.md#repeated-uploads-and-corrections).

## Change history and refresh

Keep the original entry, accepted values, and correction history accessible from the record. Record the affected field, prior and new values with units, time of change, and origin of the correction. Preserve source text separately from later edits. A unit toggle creates no correction.

After a successful save, refresh affected views while preserving filters and selection where possible. Reevaluate both the old and new scope of a moved entry. If it leaves the active range, explain why and offer to open it. New answers must use current evidence even when a search result or an earlier message contains an older value.

| Change | Results to revisit |
| --- | --- |
| Workout date, exercise identity, set result, or block assignment | Affected dates, exercise histories, group results, block and phase comparisons, totals, bests, and citations |
| Exact RPE changed or removed | Refresh the adjusted estimate and effort filters. Keep unadjusted estimates and observed singles unchanged for the same selection. |
| Set purpose or equipment use | Effort filters, counted sets, [strength estimates and records](../04-analysis-and-conversation/Training-Analytics.md#strength-and-personal-records), equipment labels, and filtered rankings |
| Exercise role, muscles, or intended lift links | Results using the changed settings over the affected dates, including assumed effort, muscle counts, and historical imports |
| Bodyweight, circumference, or nutrition | Corresponding series, comparisons, derived current weight or estimated calories where applicable |
| Height, measured proportion, or personal threshold | Affected measured categories using unrounded values. Preserve manual selections and skipped fields. |
| Display units | Chart axes, summaries, Profile, and new answers. Preserve typed units, source wording, and existing messages. |
| Notes or setup cues | Search results and evidence for subsequent answers. Check the current source before presenting a retrieved passage as current guidance. |

Keep saved data usable if a derived result cannot refresh immediately. Show which result could not be updated and offer a retry. An upload or correction never starts unsolicited training analysis.

### Saved conclusions after a change

Check linked evidence and the selection behind a comparison. An approval, backfill, or date correction can change which records qualify. Mark affected conclusions **Needs review** and exclude them from current claims. Recalculate on the next relevant request and [confirm replacement](../04-analysis-and-conversation/Search-and-Memory.md#when-supporting-evidence-changes) before updating the saved conclusion.

### Evidence changes while Chat is answering

Track the records and selection used for the answer. If a correction changes a cited record or which records qualify while the answer is being generated, flag it as **Potentially outdated** and offer **Run again**. This also applies when a contributing record is deleted. A rerun uses the latest saved evidence and starts only when the user requests it. An unrelated edit leaves the answer alone.

## Checks for review

| Scenario | Passing result |
| --- | --- |
| Correct the second Smith bench result in the Nov 16 superset. | The paired 14 pull-ups and both neighboring rounds stay intact. The original `8/14` remains inspectable. |
| Change one of the two date-corrected rides through its chart point and reopen it through a Chat citation. | Both paths show the same updated duration, the other ride is unchanged, and the total reflects both. |
| Approve the deferred Mar 16 single, then lose the response after the host saves it. | A retry finds the outcome. The 100 kg single appears once and the pending question closes once. |
| Preview a block expansion, then cancel. | Neither the block dates nor the workout assignment changes. |
| Sign out of account A during a request and sign in to B. | A’s late response cannot populate B’s screen. B cannot open A’s source or approve A’s pending item. |
| Correct the latest weigh-in while a model is offline. | Profile and Trends update. A later Chat request uses the corrected value. No hosted fallback occurs. |
| Add a missed set and reorder a circuit. | The preview shows the new order. Existing results stay with their exercises and rounds after saving. |
| Cancel deletion of one of the two date-corrected rides, then confirm it. | Cancellation retains both. Confirmation permanently removes only that ride. Its citation is unavailable and the two-ride period total equals the remaining ride. |
| Restore a previous weight after separately editing the note. | A new correction records the restored weight and unit. The edited note survives. |
| Move a workout from Block 6 into Block 5’s dates. | The user chooses to expand Block 6, switch blocks, or unassign before the date changes. |
| Save different fields of the same record in two tabs. | The second save pauses for a three-way comparison. Neither edit is silently lost. |
| Fail a write near the end of a 500-workout import. | No part of the import enters history. Review decisions survive. A successful retry saves the ready records and outstanding questions once. |
| Correct an eligible bench set during an annual bench analysis. | The reply is flagged. No second request runs until the lifter selects **Run again**. |

## Related specifications

[Training analytics](../04-analysis-and-conversation/Training-Analytics.md) defines the shared calculations. [Search and memory](../04-analysis-and-conversation/Search-and-Memory.md) covers retrieval and earlier conclusions. [Assistant workflows](../04-analysis-and-conversation/Assistant-Workflows.md) defines model coordination and request recovery. [Deployment and privacy](../05-running-and-validating-the-application/Deployment-and-Privacy.md) covers hosting, sign-in, and restart behavior.
