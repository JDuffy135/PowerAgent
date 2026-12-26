# Data model and units

[Table of contents](../Table-of-Contents.md) · [MVP scope](../01-product-and-user-experience/MVP-Scope.md) · Data entry and integrity · 8 of 14

This document describes what the local SQL database must preserve. It leaves physical tables, indexes, and service interfaces to technical design.

## How records fit together

Give each independently editable record a stable ID. A chart point, a chat citation, and a correction should all lead to the same source record. Dates, names, display units, and positions in a workout can change without changing that identity.

| Record | Relationships and constraints |
| --- | --- |
| Account and profile | One profile per account. Keep the date of birth, gender, height, display preference, and independent default import weight unit. The required initial weight creates a dated weigh-in. Derive age and current weight when read. |
| Profile details | Keep years practiced per selected sport, lifting experience, competition class, proportions, notes, and optional drug history distinct. Unanswered yes/no questions remain unknown. Competition preferences refer to the lifter's exercise identities. |
| Exercise | One identity can have multiple aliases, dated roles, muscle assignments, links to competition lifts and an optional personal import weight unit. Separate machines and grips keep separate histories. Resolve the role, both muscle lists, and intended competition lift links using the workout date. Type and targets may await classification. Keep suggested assignments separate from accepted ones. A shared starter template initializes independently editable libraries. |
| Block and phase | A block has an inclusive start and a nullable inclusive end. A null end remains ongoing. A workout references zero or one block. Distinguish pending assignment from intentional nonmembership using the linked review state. Neither has saved week or day values. A phase selects records by its date range and may overlap other phases or have no end date. |
| Workout | One logged date, description field, optional time of day and notes, plus ordered activities. Several workouts may share a date. Preserve date uncertainty independently of the logged day. |
| Program position | A block assignment can have no week or day, a week alone, or a week with multiple day numbers. Store the day numbers once each against the workout. Different sessions can share the same block, week, and day. |
| Activity | An ordered occurrence of an exercise or cardio activity within a workout. Repeating a movement later creates another occurrence. Preserve the occurrence's own notes, equipment context, and results. |
| Set and round | Each set belongs to one exercise occurrence. A group orders its members and links sets by round within the same workout. A skipped member never shifts another member's results. |
| Set equipment | Preserve strap, belt, and elbow wrap use independently when applicable. Each value can be yes, no, or unknown. Keep the supporting context and apply [equipment filters](../04-analysis-and-conversation/Training-Analytics.md#equipment-context-and-filters) at set level. |
| Bodyweight | Multiple readings per date, each with an optional time. Preserve the user's resolution if it is unclear which reading came last. |
| Circumference | One observation identifies a site, date, value, and any side, flexed or relaxed state, and approximation. Both sides reported together represent one observation. Allow reusable custom sites. |
| Nutrition | At most one summary per account and date. Store supplied calories and macros separately from the calculated calorie estimate. |
| Import and review | An upload has one selected record type, captured weight fallback, optional override, optional import year, source occurrences, excerpts, coverage counts and decisions. Track the exercise preference used, its revision and any reviewed exception. A question may concern a field, set, or whole record. An upload can supply many records and a later upload can refer back to an existing one. |
| Conversation and message | Persist the owning account, ordered messages, speakers, dates, and references to relevant records. Keep discussion dates distinct from the dates of training discussed. |
| Saved memory | Track the statement, kind, scope, origin, status, and supporting or conflicting sources. Keep source identities and revisions so a changed record can flag an affected conclusion. For calculations, retain the dates, measure, and filters. |
| Personal expression and pinned setup | Keep a correction to one occurrence distinct from a meaning explicitly saved for reuse. Associate preferred setups and cues with the account’s specific exercise identity. Preserve dated settings separately. |

The [exercise library](../02-training-records-and-their-meaning/Exercise-Library.md), [workouts and sets](../02-training-records-and-their-meaning/Workouts-and-Sets.md), [blocks and phases](../02-training-records-and-their-meaning/Training-Blocks-and-Phases.md), and [profile and body tracking](../02-training-records-and-their-meaning/Profile-and-Body-Tracking.md) define the meaning of these relationships.

### Ownership and identity

One installation supports multiple independent accounts in the MVP, including separate test accounts. Each has a stable `user_id`, its own login, and its own first-time setup. Determine the active account from the signed-in session. Check ownership on every read, change, and lookup by ID, including direct source links.

Personal records belong to one account, either directly or through their parent. A set inherits its workout's owner. References to an exercise, block, source excerpt, or pending change must belong to that same account. Apply the same boundary to conversations, remembered conclusions, and search results. The local host and the Mac browser access the same saved history.

Common definitions such as units, exercise types, the 18 muscle groups, and predefined measurement sites can be shared. A lifter's aliases, exercise classifications, selection of competition lifts, custom sites, and history stay personal. Run duplicate detection within the account and record type. Two accounts can import the same file without sharing results or review decisions. Pending jobs keep their original owner after logout or restart.

### Import identity and pending values

Track source occurrences separately from submission IDs, editable records and their revisions. Scope matching to the account and upload type. Keep sufficient relevant context to distinguish identical passages, retain their multiplicity, and recognize unchanged occurrences across reordered or renamed files. A single heading may support several ordered exercise occurrences and sets. A later source can refer to the same saved record. Preserve the original date text alongside corrections.

Track which occurrences or saved workouts and dates a shared-date decision covered. Allow multiple sessions per date. Link unresolved fields to the affected record, occurrence, set, or withheld proposal. Keep raw amounts without a resolved unit outside canonical weight fields. Keep a source-location reference and [coverage disposition](Entry-Import-and-Review.md#import-coverage-report) for each passage during review. Save counts and relevant evidence only. Keep reported reps, confirmed full reps, partial outcome and any known fraction distinct. One listed rep can be a partial with zero completed reps and no numerical fraction. A confirmed rep count can exist without a confirmed weight. Pending dates withhold the entire incoming workout. See [partial results](Entry-Import-and-Review.md#partially-resolved-workouts).

### Historical exercise settings

Initial competition selections cover earlier training as well as future imports. A preference switch previews the outgoing variation role and affected links. Store approved role and link changes with their effective dates. A confirmed alias references a specific exercise and cannot silently follow a preference switch.

Allow **Change from a date** and **Correct all history** for the exercise type, primary and secondary muscle groups, and intended competition lift links. Resolve each setting independently for the logged workout date, including historical imports. Preserve later dated changes when editing an interval. A correction across history replaces the selected setting's timeline only after preview. Keep the underlying sets and source notes unchanged.

### Counting the same work once

- **Dec 5, Block 6.** One workout references week 3 and days 4 and 5. A filter matching both days returns each set only once.
- **May 11 and 12, Strength Block 2.** Two workouts reference week 3, day 1. Keep both sessions even though their program positions match.
- **Nov 16 superset.** In round two, the Smith bench set and pull-up set have separate IDs. Correcting the bench result leaves the pull-up result and round order intact.
- **Exercise links.** A leg curl linked to squat and deadlift still represents one performance. Multiple muscle groups or overlapping phases must not duplicate its sets in an overall total.

## Quantities and units

Each confirmed quantity retains its entered value and unit, the corresponding canonical value, and the context needed to interpret it. For an import, preserve the original wording and distinguish explicit units, contextual evidence, exercise-specific defaults, upload overrides, account defaults, and individual review decisions. For unmarked physical weights use the [import precedence rules](Entry-Import-and-Review.md#weight-units-in-text). Keep approximation separate from numeric precision.

Use one backend conversion routine for forms, approved imports, edits, charts, and Chat. Normalize from the accepted input once. Use decimal arithmetic, retain the original input for reproducibility, and round only the final presentation. Switching units never writes a converted result back into the record.

| Quantity | Accepted input | Canonical value | Maximum decimals in summaries |
| --- | --- | --- | --- |
| Exercise load or bodyweight | lb, kg | lb | 1 |
| Height | ft plus in, in, cm | in | 3 |
| Proportions, circumferences, measured setup lengths | in, cm | in | 3 |
| Cardio distance | mi, km, m | mi | 2 |
| Duration | Seconds, MM:SS, HH:MM:SS | Elapsed seconds | Keep fractional seconds when supplied. |
| Protein, carbohydrate, fat | g | g | 1 |
| Energy | kcal | kcal | 0 |
| Repetitions | Decimal count | Reported count and separate outcome | Keep entered precision, including `0.99`. |
| Perceived effort | RPE value, approximation, range, or bound | RPE | Keep precision and qualifiers such as `8–9` and `<5`. |

Keep reported reps, set purpose, and RPE separate from derived values. The [assumed RPE 8+](../04-analysis-and-conversation/Training-Analytics.md#perceived-effort) depends on the exercise type on the workout date. Each [estimated one-rep maximum](../04-analysis-and-conversation/Training-Analytics.md#estimated-one-rep-maximum) uses unrounded load and its own calculation count. Apply load display precision to the result. Keep observed singles, unadjusted estimates and RPE-adjusted estimates independent. No calculation changes the source set.

Apply these limits to ordinary chart and Chat values in the account's display units. Omit unnecessary trailing zeros. Show original precision in details. If rounding would hide a meaningful difference or make a positive amount appear zero, show enough digits to distinguish it. Use unrounded values for comparisons and classification. Keep macros and energy in g and kcal in either display system.

Use the exact relationships 1 lb = 0.45359237 kg, 1 in = 2.54 cm, 1 ft = 12 in, and 1 mi = 1.609344 km. See the [NIST conversion tables](https://www.nist.gov/pml/special-publication-811/nist-guide-si-appendix-b-conversion-factors/nist-guide-si-appendix-b9). For conversions involving division, retain enough decimal precision to reproduce the entered quantity at its original precision.

### Resistance and load conventions

Keep the kind of resistance separate from its amount. A numeric weight also records whether it means total, per hand, per side, added load, or assistance. Preserve side of execution independently.

| Resistance | Example | Behavior |
| --- | --- | --- |
| Weighted bodyweight movement | `WEIGHTED PULLUPS (45)` | Default to **45 lb added** in the example log. Apply the added-load convention to other weighted bodyweight exercises, including dips. Never add the lifter's bodyweight to the stored load. |
| Explicit weight or assistance | Weighted dips at 20 kg, assisted pull-ups at 30 lb | Keep the stated unit. Record 20 kg added for the dips and 30 lb of assistance for the pull-ups. Respect an explicit total or other convention. |
| Equipment setting | Level 8 or a red band | Store the setting or label with the equipment identity. Compare only within a compatible setup. A band color has no implied ranking. |
| Fixed resistance | Finger extensions with one available resistance | Mark the exercise as fixed resistance. Record reps or duration without a load or setting prompt. The four sets of 25 remain four distinct sets. |
| Unknown | Resistance was not recorded | Leave it unknown. An empty load never establishes fixed resistance, zero load, or a machine level. |

Use the same conventions in manual entry and text imports. For weighted bodyweight headings, interpret a bare weight as added load in the resolved unit. With the owner’s lb default, `45` means 45 lb added. An upload override of kg gives 45 kg added. Keep zero and positive added loads on the same exercise when execution and grip match. The display preference does not change the interpretation. Keep equipment settings and fixed resistance out of weight-based calculations when no physical load is known. They still support comparisons of reps or duration.

### Preserve what a number means

| Source example | What the app keeps |
| --- | --- |
| April 20 bench at 92.5 kg and deadlift at 405 lb | Each set keeps its own unit. In imperial display, the bench is approximately 203.9 lb. The deadlift remains 405 lb. |
| Pendulum squat at 60 kg per side | Approximately 132.3 lb **per side**. Do not double it or infer the machine's starting resistance. |
| Pull-ups with zero added weight | An explicit zero added load. Assistance, bodyweight, total load, load per hand, and load per side have distinct meanings. Keep side of execution separate from load convention. |
| July 15 ride, 3.5 loops in 30:00 | Store 1,800 seconds, unknown distance, and the loop description. |
| Jan 14 arms, 14.125 in on both sides | Preserve the shared reading and original precision. Its converted value is 35.8775 cm before display rounding. |
| Arsenal row seat set using two visible holes | Keep a machine-specific setup cue. The number of holes is neither inches nor pounds. |

When correcting a metric input on an imperial screen, expose the original unit and value. A change in display preference cannot reinterpret a number the user is currently typing. A declared competition class keeps its original designation, even when the user changes the display unit for weigh-ins.

## Dates and validation

Refuse a recorded date outside 1900–2099 and name the likely date, the latest occurrence of the same month and day. The person chooses it or enters another. Forms offer it as soon as the date field is left.

The MVP has no per-account time zone setting or travel adjustment. Use the host's local calendar date consistently for “today,” age, and block status.

Keep the user's logged calendar date separate from when a record was imported, corrected, or saved. Only the proposed date of a newly opened manual workout form uses a 4 AM host-local boundary. An explicit date always wins. A session that crosses midnight retains its logged date. Derive [time of day](../02-training-records-and-their-meaning/Workouts-and-Sets.md#time-of-day) from the start, then the end if the start is unknown. An elapsed duration cannot establish a clock time.

Preserve an accepted approximate date and a defaulted first-of-month weigh-in as different cases. Mark approximate readings separately from approximate dates. For example, an approximate waist circumference on Jan 14 has an exact date. A confirmed January weight can have a defaulted day and a precise weight.

| Check | Expected behavior |
| --- | --- |
| Missing, zero, or negative | Keep an unknown value null. Permit explicit zero where meaningful, including missed reps, added load, and macros. Reject negative rep counts and durations. Store assistance as a positive magnitude with its own meaning. |
| Effort | Accept 0–10 inclusive and decimals. Require ordered range endpoints and valid bounds within the scale. Keep approximate ratings qualified. Retain malformed source text separately and never use it as an exact RPE. |
| Physical measurements | Require positive height, bodyweight, measured proportions, and circumference. Reject units from the wrong dimension. Never treat a malformed load such as `82.5G` as confirmed kg. |
| Required relationships | An unassigned workout has no program week or day. Validate that all group members belong to the workout and that referenced records exist. A muscle group cannot be both primary and secondary for the same exercise classification. |
| Nutrition | Accept nonnegative supplied kcal or all three nonnegative macros. If kcal is absent, estimate `4 × protein + 4 × carbs + 9 × fat`. Updating a macro refreshes an estimate and leaves supplied kcal alone. |
| Missing workout evidence | Omit a load-only occurrence without reps, notes, or another recorded result. Keep an occurrence with notes and unknown reps. A missed attempt and a blank field remain distinguishable. |
| Date ranges | Enforce inclusive ranges in chronological order. Blocks must have started. Both blocks and phases may remain open. Use today only for elapsed coverage. An explicit assignment outside a block's dates follows the existing boundary review. |

Manual validation keeps invalid inputs in the form for correction. Imported data that lacks required information follows the [incomplete record rules](Entry-Import-and-Review.md#incomplete-records). A model suggestion cannot satisfy a required value until accepted.

## Source evidence and changes

Keep original evidence, approved values, and unresolved proposals distinguishable throughout the record's life.

1. **Source.** Preserve the supplied quantity or relevant text excerpt, its record type, and the originating entry. An original excerpt may support several sets. Retain only the relevant excerpts when the [temporary upload is discarded](Entry-Import-and-Review.md#recovery-and-source-retention).
2. **Review.** Keep import progress and decisions outside saved training history until **Save import**. Pending questions survive restarts. A deferred proposal may refer to an existing record or a missing record. It has no effect on analytics, current weight, or factual chat answers.
3. **Correction.** Retain the affected record and field, prior and corrected values with units, when the change occurred, and its source. Keep the record ID stable. Recheck the current value before applying an older proposal. A repeated upload cannot silently restore an earlier mistake.
4. **Derived results.** Recompute affected results from accepted data. A corrected weigh-in can change the selected current weight. A correction to an exercise role can apply from a chosen date or across history. Neither operation rewrites original session text.

For example, after accepting 82.5 kg for the Mar 16 bench entry, the source still shows `82.5G`. The accepted quantity converts to approximately 181.9 lb. Approval of that unit correction leaves the separate 100 kg single unconfirmed until the lifter decides on it.

### Revisions and permanent deletion

Track a record’s revision separately from its stable ID. A change to a workout’s activities, sets, order, or groups advances the workout revision. Check the revision used for an edit or confirmation against the current one to detect [concurrent edits](Application-Services.md#concurrent-edits). Preserve the reviewed values for comparison. Restoring one field appends a correction to the current revision and preserves unrelated edits.

After [confirmed permanent deletion](Application-Services.md#permanently-delete-a-record), remove the record, its dependent data, its revisions, and any evidence or pending items exclusive to it. Retain other records and their supporting evidence. A later entry receives a new ID. An old citation must never resolve to a replacement record.

For a deleted record of any of the four upload types, retain only a minimal, keyed source fingerprint scoped to its account and record type when a comparable source exists. Match the original occurrence independently of filename, line position and corrections. For manual entries use the equivalent original input when reproducible. Never retain a recoverable payload, raw date, notes, workout values, revisions or old record link in this marker. It serves [reimport review](Entry-Import-and-Review.md#previously-deleted-entries) only. Exclude markers from search, Chat and analytics. A marker match cannot authorize a write or establish identity by itself.

[Forgetting a conclusion](../04-analysis-and-conversation/Search-and-Memory.md#forget-a-conclusion) removes the memory and its derived copies. Retain the original exchange and enough information to exclude the forgotten passage from future assistant context. [Deleting a conversation](../04-analysis-and-conversation/Search-and-Memory.md#delete-a-conversation) removes its messages, summaries, and memories with no independent support. Detach its source links from retained memories. Search indexes must respect both actions after a rebuild.

## Body proportions

The [profile workflow](../02-training-records-and-their-meaning/Profile-and-Body-Tracking.md#body-proportions) requires automatic classification from measurements. Compute `100 × measured length ÷ standing height` in common units before rounding. Store which method and rule produced the result. A manual category remains self-reported and a skipped proportion remains unknown.

### Measurement landmarks and default thresholds

Use the same measurement instructions and defaults at signup and in Profile. All percentages use **standing height** as the denominator, including the sitting-height measurement.

| Field | How to measure | Short | Average | Long |
| --- | --- | --- | --- | --- |
| Torso length (sitting height) | Sit upright and measure vertically from the seat surface to the top of the head. | <51% | 51–54% | >54% |
| Femur length | Measure from the bony point on the outside of the hip to the knee joint on the same side. | <23.2% | 23.2–24.2% | >24.2% |
| Wingspan | Extend both arms straight out to the sides and measure from the tip of one middle finger to the tip of the other. | <98% | 98–103% | >103% |

Both endpoints belong to **average**. Compare the unrounded percentage with the active limits before formatting it for display. For example, a lifter who stands 180 cm tall and measures 94.5 cm seated has a torso ratio of 52.5%, which is average under the defaults.

### Advanced profile overrides

Under **Profile → Advanced → Body proportion thresholds**, show each default range with its landmarks and the user's current ratio when available. Allow independent lower and upper percentage limits per proportion, with a preview of the resulting category. Require finite, positive limits with the lower strictly below the upper. Wingspan can exceed 100%.

Save the override for the signed-in account only. Show whether each measured category uses default or custom limits. **Reset to defaults** removes the selected override. Saving or resetting immediately recalculates affected measured categories while preserving entered lengths, manual categories, and skipped fields. A custom threshold changes how measurements are classified. It does not unlock the manual category dropdown for measured values.

## Checks for review

| Scenario | Passing result |
| --- | --- |
| Switch a 92.5 kg entry to imperial and back repeatedly. | The entry still reads 92.5 kg, the stored quantity is unchanged, and no correction appears. |
| Record a 405 lb hold for four seconds and a 405 lb deadlift for one rep. | The load can be displayed in either unit. The results remain separate durations and rep counts. |
| Correct a 2,000 lb weigh-in to 200 lb, then reimport its original text. | The original entry remains inspectable. Current weight and fresh answers use the corrected record once. |
| Query both days of a merged workout and both sessions of a continued day. | The first case returns one workout. The second returns two. Neither duplicates a set. |
| Approve a previously deferred set after other fields changed. | Recheck the target before approval. Add the set once, preserving newer edits. |
| Test both endpoints of each default range. | Torso ratios of 51% and 54%, femur ratios of 23.2% and 24.2%, and wingspans of 98% and 103% all classify as average. |
| Compare femur ratios of 23.19% and 24.21%. | The first is short and the second is long, even if the displayed percentages round to the endpoints. |
| Edit height, then toggle units. | The height change recalculates measured categories. The unit toggle alone changes none. Self-reported categories remain intact. |
| Import the same file in two accounts, then edit one account and sign out. | Both imports succeed independently. The other account cannot see the edit, saved questions, source links, or Chat history. |
| Import `WEIGHTED PULLUPS (45)` with the lb default and four sets of finger extensions. | The pull-ups use 45 lb added. The fixed-resistance exercise needs no weight or invented setting. |
| Change a muscle assignment or lift link from July 1 and import a June workout. | The June workout uses the earlier setting. The July workout uses the new one. |
| Set a custom femur range of 22–25% for one account with a 45 cm measurement at 180 cm height. | Exactly 25% becomes average. Resetting the override restores long. Other accounts remain unchanged. |
