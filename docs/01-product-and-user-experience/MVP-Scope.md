# MVP scope

[Table of contents](../Table-of-Contents.md) · Product and user experience · 1 of 14

This document defines the first release and how to evaluate it. Update it when a decision changes what the release must deliver.

## 1. Product purpose and intended user

The assistant helps a powerlifter and bodybuilder understand their training history, investigate changes in performance, and decide what to try next. The lifter can keep planning in Google Sheets and writing informal notes in the gym. The app works with training already performed, including sessions in an ongoing block.

One installation supports multiple independent accounts from the first release, including test accounts. Each lifter registers with a single-use invitation and signs in with a local username and password. The installation owner issues invitations and password reset codes on Ubuntu.

The first release succeeds when the lifter can bring in years of records, inspect and correct them, ask questions grounded in those records, and revisit a decision months later. The entire workflow must work locally.

## 2. Core user questions and workflows

| User question | What a useful answer does |
| --- | --- |
| “How did my squat, bench, and deadlift progress this past year?” | Show the rolling 12-month range, compare like performances across it, identify gaps, and link results to dated sessions. |
| “Why has my squat stalled over the last three blocks?” | Check whether the stall exists. Compare training frequency, loads, bodyweight, goals, and relevant notes. Show evidence for and against plausible explanations. |
| “What small change could I try?” | Offer incremental options, explain the reasoning, and identify what to track. Leave the choice to the lifter. |
| “How did I set up the Arsenal low row last time?” | Find the applicable machine, settings, cues, and previous performance. Link to the entry. |
| “Did the accessory change we discussed help my bench?” | Recover the hypothesis and decision, check what the lifter actually did, and explain what later results support. |

## 3. Required MVP capabilities

### Enter and review records

Upload offers **Workouts, Nutrition, Bodyweight, and Limb Measurements**. Each tab supports a single-record form with deterministic validation and a plain-text upload ranging from one entry to years of history.

**The selected tab controls extraction.** A user can submit the same mixed file on different tabs without splitting or rewriting it. Extract, review, and save only records of the selected type. Ignore unrelated sections without prompting about them. Preserve the original wording of relevant notes, including incidental mentions of other data, without extracting those mentions into other record types. In a file without section headings, the tab names the type of its dated entries.

| Tab | Minimum record and required behavior |
| --- | --- |
| [Workouts](../02-training-records-and-their-meaning/Workouts-and-Sets.md) | Logged date and session content. Preserve exercise order, sets, fractional reps, load conventions, supersets and circuits of any size, cardio, and notes. Support optional set purpose and RPE. Distinguish completed, partial, missed, skipped, and unknown results. |
| Nutrition | One daily summary with date and either calories or all three macros. Preserve supplied calories. If absent, estimate kcal from grams of protein, carbohydrate, and fat using 4, 4, and 9 kcal/g respectively. Label estimates and distinguish zero from missing. |
| Bodyweight | Date and weight, with optional time. Allow multiple daily readings. The latest weigh-in supplies current profile weight. Imports use dedicated, confirmed entries only. |
| Limb Measurements | Date, predefined or custom body site, and circumference. Preserve independent left and right values, flexed or relaxed state, and approximation when supplied. |

Follow the [import and review workflow](../03-data-entry-and-integrity/Entry-Import-and-Review.md). Show the source, interpretation, and reason for material assumptions. Support individual decisions and grouped fixes limited to the current upload. Require a summary and **Save import** before changing history. Preserve paused imports across browser and host restarts.

**Bypass all reviews** defers unanswered proposals to **Upload → Unresolved items** after saving. Allow approval, editing, or decline there. Save [independently confirmed components](../03-data-entry-and-integrity/Entry-Import-and-Review.md#partially-resolved-workouts). Exclude each unresolved value from analytics, Profile, and factual chat answers. An unconfirmed unit permits rep counts but withholds load calculations. An unresolved date withholds the incoming workout. Preserve corrections on subsequent uploads. Retain relevant excerpts and outcomes, then discard the app's full uploaded copy.

Review every new shared workout date before duplicate matching, including manual entries and changes to existing dates. Let the user correct dates or confirm separate sessions. Use [source matching](../03-data-entry-and-integrity/Entry-Import-and-Review.md#repeated-uploads-and-corrections) to preserve previous decisions on verified reimports. Split distinct movements under one heading into ordered occurrences with shared evidence. Reconcile every source passage in an [import coverage report](../03-data-entry-and-integrity/Entry-Import-and-Review.md#import-coverage-report). Expose unrecognized text and disputed results for review. Flag previously deleted matches on all four tabs and leave them unselected unless individually requested as new records.

### Organize training and personal context

- **[Profile and signup](../02-training-records-and-their-meaning/Profile-and-Body-Tracking.md#account-setup).** At first login, require date of birth, gender, height, bodyweight, and preferred units to complete profile setup. Offer skippable prompts for background, sports, competition preferences, drug history and current use, proportions, and notes. Calculate age from the stored date of birth and track lifting experience separately. Classify sitting height, femur length, and wingspan relative to standing height using [default ranges or personal overrides](../03-data-entry-and-integrity/Data-Model-and-Units.md#body-proportions). Offer manual categories when measurements are unavailable.
- **[Exercise library](../02-training-records-and-their-meaning/Exercise-Library.md#competition-lifts-and-intended-transfer).** Start with two or three editable exercises per muscle group. Allow unclassified movements and separate missing assignments from confirmed performances. Once both preferences are set, start with the selected squat, bench press, and selected deadlift as the three competition lifts. Initial roles cover earlier imports. Preview the outgoing variation and affected links on a later switch. Confirm generic competition lift names before saving personal aliases. Support later changes, variations, accessories, general hypertrophy, general strength, and movement health. Let the user edit identities, aliases, type, primary and secondary muscles, and links to multiple competition lifts. Apply dated changes or historical corrections to roles, muscle assignments, and competition links. Preserve equipment, laterality, and load meaning. Support machine settings, bands, and fixed resistance. Default weights on weighted bodyweight movements to added load. Matching weighted and unweighted performances share an exercise history.
- **[Training blocks](../02-training-records-and-their-meaning/Training-Blocks-and-Phases.md).** Support started blocks with a name, a start date and optional end date, goal and notes. Open blocks continue across uploads until closure is confirmed. Confirm new blocks proposed during import. An explicit assignment outside a block's range expands it. Allow overlaps after review.
- **Workout membership.** Default a new manual workout to yesterday before 4 AM. Keep the logged date across midnight and allow multiple sessions per date. Give every workout a description field. Default to the block covering the date, including for cardio. Resolve ambiguity before assigning at most one block. Week and day are optional within a block. Explicitly unprogrammed sessions remain unassigned, with neither week nor day. Preserve merged and continued days.
- **Phases.** Compare independent, potentially overlapping named periods across block boundaries. A phase may remain open without an end date.

### Explore results and continue conversations

- **Trends** provides interactive charts and a [source editor](../03-data-entry-and-integrity/Application-Services.md#editing-and-deleting-saved-records). Allow structural workout edits, restoring individual values as new corrections, and permanent deletion of an individual record after confirmation. Refresh affected results.
- **[Training analytics](../04-analysis-and-conversation/Training-Analytics.md)** uses one overall ranking per exercise with equipment filters. Show performed singles, unadjusted e1RM, RPE-adjusted e1RM and rep records separately. Never raise estimates to match a performed lift. Count full reps and unlabeled working sets, exclude explicit warm-ups from default volume, and separate primary and secondary muscle sets. Show distinct training dates and session counts.
- **Chat** works in a toggleable side panel and full screen. Moving between them preserves the conversation. Reconnect to an active answer or retrieve the completed reply. If generation stopped, preserve the question and offer a manual retry. Profile is accessible through the avatar.
- **[Search and memory](../04-analysis-and-conversation/Search-and-Memory.md)** supports keyword and semantic search inside Chat across notes, conversations, and saved memories. Remember explicit user preferences and decisions automatically. Let the lifter save interpretations and personal meanings, pin preferred setups, and correct or forget conclusions. Ask before replacing an outdated conclusion.
- **Conversation history** survives restarts. Forgetting a conclusion preserves the readable exchange. Permanent conversation deletion requires a preview and confirmation and removes memories supported only by that conversation. Training records remain intact.

## 4. Assistant responsibilities and behavioral boundaries

Respond when asked. Uploads may request clarification about data. They must never trigger unsolicited performance observations, coaching, or reminders.

Follow the [assistant workflows](../04-analysis-and-conversation/Assistant-Workflows.md). The operator controls tool execution and automatically involves the analyst when deeper interpretation is needed. Carry compatible dates and filters into clear follow-ups. Give a concise answer with dated sources and expandable evidence.

For descriptive questions, compute results over **all eligible records** in the interpreted interval. Show the range, incomplete coverage, and relevant exclusions. Use semantic search to find context. A handful of matching notes cannot establish a yearly best.

For investigations, test the premise and consider counterexamples. Distinguish direct reports, calculations, inferred experiences, hypotheses, and general training knowledge. Missing commentary leaves the experience unknown. An association alone cannot establish causation.

For requested suggestions, offer small changes the user can evaluate. Keep a suggestion, a user decision, and evidence of follow-through distinct. The user controls training decisions.

## 5. Data integrity and privacy

- Restrict records, settings, source references, reviews, and memory to the signed-in account.
- Let Chat use relevant optional performance-enhancing drug history and current-use information without a separate request.
- Preserve source entries, original quantities and units, and corrections for the lifetime of each record. Let the user trace personal claims to supporting records. Distinguish defaulted dates from observed dates. Never invent an attempt or program day.
- Review concurrent edits before saving. Commit all ready changes and review outcomes from an import together. Preserve review progress if the save fails. Flag replies affected by changes during analysis and let the user choose **Run again**.
- Offer an optional import year per upload. It completes [dates written without a year](../03-data-entry-and-integrity/Entry-Import-and-Review.md#import-year) and never replaces a written one.
- Accept units per quantity. Store canonical physical measurements in pounds, inches, and miles, macros in grams, and energy in kcal. Apply one imperial/metric display preference to charts and chat. Keep a separate per-account weight unit for unmarked text imports, initially lb for the owner, with a per-upload override. Explicit units, clear exercise context and confirmed exercise defaults precede either fallback, in that order.
- Run [on demand on Ubuntu](../05-running-and-validating-the-application/Deployment-and-Privacy.md#on-demand-operation). Support Mac browser access and file uploads on the home network, local models, and SQL storage on Ubuntu or a separate machine. Retain saved data and paused reviews across shutdowns.
- The installation owner selects the operator and analyst models independently. All accounts use the same configured pair.
- Assume permission in the MVP to share all categories of the signed-in lifter’s personal data with [configured models](../04-analysis-and-conversation/Assistant-Workflows.md#model-configuration-and-personal-data), including hosted models. Disclose provider use at signup and notify existing users when switching from fully local to hosted processing. Send relevant context without a separate prompt per message or upload. Keep the entire workflow available locally.

## 6. Optional MVP capabilities

Include a **single-value chat correction** only if inexpensive. Identify one unambiguous record and field, preview the old and new values, and require confirmation before saving. If the target is unclear, clarify before making any change. Cancellation leaves the record untouched. This feature does not gate release. Chart-based correction does.

Hosted inference through OpenAI or Anthropic is optional.

## 7. Explicit exclusions and future extensions

After the MVP, let each user configure personal data sharing in Profile.

Away-from-home access, application-managed backups, and restoration after storage loss are outside the MVP. Restarting with intact persistent storage remains required. Require a verified manual copy before migrating schemas with existing user data.

Comparing completed sessions with plans exported from Google Sheets is a separate extension. Future blocks, planned workouts, spreadsheet ingestion, CSV uploads, and general conversational data entry are outside the MVP.

The first release excludes performance prediction, full program generation, autonomous programming changes, proactive coaching, scheduled reports, and external research. Meal planning, wearables, video analysis, live timers, native apps, and social features are also outside scope.

## 8. Release acceptance criteria

All required capabilities must work together locally. Apply the [evaluation rules](../05-running-and-validating-the-application/Testing-and-Evaluation.md#record-results-and-decide-readiness) for exact checks and repeated model trials. The following checks illustrate observable release criteria. Examples from `LiftingNotes2026.txt` describe real cases without prescribing a file format. The correction and nutrition examples use test data.

| Check | Passing result |
| --- | --- |
| Import a year of mixed notes | Upload the intact file under Workouts. Review both April 19 and July 19 pairs for date errors. Confirm and retain both Dec 18 sessions. Ignore the measurement and weight preamble and create no weigh-in from a weight mentioned in a session note. No unrelated review prompts appear. |
| Set up a profile | Setup cannot finish without a valid date of birth. The five required inputs suffice, and age appears automatically. Choosing high bar and sumo produces exactly high-bar squat, bench press, and sumo deadlift as initial competition lifts. |
| Reuse the file | Under Limb Measurements, capture the Jan 14 arm measurement for both sides and the approximate chest measurement. Under Bodyweight, ignore workout notes. Use the first of the month for confirmed month-only weights if free, otherwise skip them. Neither upload creates workouts. |
| Review uncertainty | Flag the Mar 16 `82.5G` unit and the Jul 13 discrepancy between six listed sets and five rep results. Show the evidence before applying a guess. |
| Resume and save | Restart the host after individual corrections. Resume the upload and apply a shared fix only to remaining matches. History changes only after **Save import**. |
| Recover from an import failure | Fail a write near the end of the import. The review remains available, history is unchanged, and a retry applies the entire ready portion once. |
| Resolve deferred work | Bypass a proposed extra set. Verify that it stays out of results until approved and that reimporting unchanged text never adds it twice. |
| Preserve session structure | Count Dec 5 as one workout covering days 4 and 5. Keep the Nov 16 paired results `6/16`, `8/14`, and `7/10` with their respective exercises and rounds. Support the Dec 19 forearm circuit as a three-exercise group. |
| Separate attempts from results | On Dec 15 retain two failed 500 lb deadlifts. Count only the 250 lb bench as completed. Keep the 265 lb miss distinct from 275 lb marked `N/A`. |
| Check nutrition and units | Through both entry paths, 150 g protein, 250 g carbohydrate, and 60 g fat yield an estimated 2,140 kcal. Explicitly supplied calories take precedence. Switching display units keeps charts and chat consistent. |
| Describe annual progress | Check each lift’s best completed single in the first and last 28 days of the rolling 12 months, plus the overall peak and latest result. Cite sessions and disclose gaps. Exclude the Dec 8 partial squat. The closing best in the reference history is 390 lb on Dec 1. The Nov 16 planned 235 lb bench and 275 lb unrack count as neither completed presses nor personal records. |
| Estimate strength | Accept RPE 0–10 including decimals. Keep approximate or malformed ratings out of exact adjustments. For 225 lb × 5 at RPE 8, use seven reps in the Brzycki formula to estimate 270 lb. Keep five actual reps. Also show 262.5 lb unadjusted. An adjusted count above ten suppresses only the adjusted estimate. |
| Investigate and suggest | Check a claimed squat plateau against comparable sessions before explaining it. When asked for an adjustment, give a small option and a measure of progress. |
| Interpret context | For Nov 20–Dec 5, report 405 lb mixed-grip holds of 10, 7, and 4 seconds on Nov 20, Nov 27, and Dec 5. Mention the extra holds during Dec 5 backdowns before interpreting the decline. |
| Recall a machine setup | Use a history where Dec 7 is the latest saved entry for the same Arsenal unilateral low row and grip. Report zero holes visible above the chest pad selector, two below the seat selector, and sets of 13 and 12 reps at 180 lb. |
| Search by meaning | A fatigue search distinguishes explicit tiredness on Nov 27 from the possible inference in “wasnt feeling particularly sexy” on Nov 16. One ugly bench rep on Dec 7 does not justify labeling the whole session a bad day. |
| Revisit a decision | In a later conversation, recover a discussed accessory change and check subsequent workouts. If the change was never logged, acknowledge the missing evidence. Correct or delete the remembered conclusion and verify the change in a new conversation. |
| Manage conversation history | Forget a conclusion and continue the same chat without reusing it. Preview and delete the conversation. Verify that memories supported only by it disappear while independently supported memories and training entries remain. |
| Correct a chart entry | Change the latest weigh-in from 2,000 lb to 200 lb through Trends. Verify the chart, profile, and a fresh chat answer agree. Importing an older weigh-in leaves current weight unchanged. |
| Restore a field and delete a record | Restore a prior weigh-in value without losing a later note. Confirm permanent deletion of that weigh-in. Profile uses the latest remaining reading and the deleted record cannot be restored. |
| Isolate two test accounts | Import the same file into both. Edits, unresolved items, personal thresholds, chat answers, and source links remain private to their owner. |
| Verify local operation | With hosted inference disabled, upload from the Mac, review, correct, chart, ask questions, and retrieve prior context using the Ubuntu host. No personal data is sent to a hosted model. |

## 9. Related specifications

| Specification | Details |
| --- | --- |
| [User experience](User-Experience.md) | Navigation defaults, chart interactions, correction flows, and how the user shares a selection with Chat. |
| [Training blocks and phases](../02-training-records-and-their-meaning/Training-Blocks-and-Phases.md) | Block goals, workout descriptions, optional program labels, changes to block boundaries, and independent phases. |
| [Entry, import, and review](../03-data-entry-and-integrity/Entry-Import-and-Review.md) | Approximate dates, incomplete records, repeated uploads, restart recovery, and decisions deferred until after saving. |
| [Training analytics](../04-analysis-and-conversation/Training-Analytics.md) | Comparison rules, equipment filters, estimated strength, effort assumptions, and volume calculations. |
| [Search and memory](../04-analysis-and-conversation/Search-and-Memory.md) | Retrieving evidence, revising conclusions, and managing conversations and saved memories. |
| [Assistant workflows](../04-analysis-and-conversation/Assistant-Workflows.md) | Date and block defaults, model coordination, tool selection, sharing assumptions, and Chat recovery. |
| [Deployment and privacy](../05-running-and-validating-the-application/Deployment-and-Privacy.md) | Home-network access, registration, model configuration, and startup and shutdown behavior. |
| [Testing and evaluation](../05-running-and-validating-the-application/Testing-and-Evaluation.md) | Repeatable checks for each release criterion, reference data, and evaluation of search results and Chat answers. |
