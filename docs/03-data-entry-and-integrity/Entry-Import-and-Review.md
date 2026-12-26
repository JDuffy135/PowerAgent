# Entry, import, and review

[Table of contents](../Table-of-Contents.md) · [MVP scope](../01-product-and-user-experience/MVP-Scope.md) · Data entry and integrity · 7 of 14

An import stays separate from saved history until the lifter reviews the summary and chooses **Save import**. The lifter can save confirmed data and resolve outstanding questions later from **Upload → Unresolved items**. The examples use `LiftingNotes2026.txt` without requiring its format.

## Two ways to enter a record

Start in [Upload](../01-product-and-user-experience/User-Experience.md#2-upload). Choose **Workouts**, **Nutrition**, **Bodyweight**, or **Limb Measurements**. Keep the selected type visible from entry through the result.

- **Enter manually** saves one record. Validate required fields, units, and relationships without a model. Place errors beside the affected fields, preserve the user's edits, and let them correct the problem before saving.
- **Import text file** accepts one entry through years of history. A file selected on the Mac is processed by the app on the Ubuntu host. The entire workflow must work locally. If the operator uses a hosted model, the [MVP sharing rules](../04-analysis-and-conversation/Assistant-Workflows.md#model-configuration-and-personal-data) allow relevant passages to be sent without a per-upload permission prompt. Review and **Save import** still apply.

Both paths use the same rules for a saved record. A model can propose an interpretation, but it cannot waive required information or overwrite a user's correction. An upload can request data clarification. It never initiates performance analysis, reminders, or coaching.

## What each tab accepts

The signed-in account owns the upload, its review decisions, and any resulting records. The selected tab determines which entries the importer extracts, reviews, and saves. The user can submit the same file on several tabs. Ignore unrelated sections without prompting about them. Preserve the wording of notes attached to a selected entry, including incidental references to other record types.

| Tab | Minimum information | Important distinctions |
| --- | --- | --- |
| [Workouts](../02-training-records-and-their-meaning/Workouts-and-Sets.md) | Logged date and session content | Keep exercise order, groups, individual results, and notes. A cardio session can have an unknown distance. A workout note about bodyweight creates no weigh-in. |
| [Nutrition](../02-training-records-and-their-meaning/Profile-and-Body-Tracking.md#nutrition) | Date and either calories or all three macros | Keep one summary per date. Preserve reported calories and explicit zeros. Estimate calories only when calories are absent and all macros are supplied. Never add two daily summaries together. |
| [Bodyweight](../02-training-records-and-their-meaning/Profile-and-Body-Tracking.md#bodyweight-imports) | Date and weight from a dedicated, confirmed reading | Accept distinct readings on one date. Ignore workout narratives, guesses, goals, and monthly changes. For a confirmed month-only reading, use the first day if free and mark it as defaulted. An explicitly dated first-day reading takes priority. |
| [Limb Measurements](../02-training-records-and-their-meaning/Profile-and-Body-Tracking.md#limb-and-body-measurements) | Date, body site, and circumference | Preserve side, flexed or relaxed state, and approximation. Keep shared readings distinct from independently measured sides. Ask before mapping an ambiguous site to a more specific one. |

For example, the June 17 workout note mentions 150.6 lb. Workouts retains the note. Bodyweight ignores the mention even though both the date and weight are present.

When a file has no section heading, the selected tab names its type. “Jan 1, 2026: 191 lb” is a weigh-in on Bodyweight. This applies when at least one line reads as an entry of that type. Other dated lines are then reported as unrecognized. If the file also holds workouts, take only the lines that read as the selected type. A heading, an inline label such as `Nutrition:` or lifting results still decide over the tab.

## Reading a text file

1. **Identify relevant entries.** Inventory nonblank passages independently of successful parsing, including unexpected lines and text between headings. Use headings, units, dates, and surrounding text to establish context. Keep the source passage for each entry. File order may differ from workout chronology.
2. **Read clear values first.** Use ordinary parsing and validation for explicit dates, quantities, units, and recognizable structures. Preserve supplied values and units before conversion. The display preference alone cannot establish a source unit.
3. **Check workout dates first.** Gather all proposed sessions before matching duplicates or assigning blocks. Run [shared-date review](#review-shared-workout-dates-first) against this file and saved history.
4. **Resolve references.** Match known exercises and aliases, identify blocks, and check the existing history. Use the model where interpretation is necessary. Leave uncertainty visible when the evidence supports more than one reading.
5. **Review material assumptions.** Pause before applying a proposed interpretation that could change a record, its meaning, or which history it belongs to. Keep unrelated decisions separate.
6. **Preview and save.** Reconcile the [coverage report](#import-coverage-report) against the original file. Recheck corrected records, show the proposed changes, then wait for **Save import**. This applies even if the file needs no review or the lifter bypasses every question.

An unreadable file and a readable file with no matching entries need different messages. For the former, explain the problem and offer another file. For the latter, name the selected type and offer to change tabs. Neither outcome should imply that records were saved.

### Import year

An upload can carry an optional **Import year**. It starts blank and applies to that file only. When it is set, every date written without a year takes it, on all four tabs and without a question. Label those dates **import year**.

Use the closest evidence for the year:

1. The year written with the date.
2. A year in the section heading above it, such as “Bodyweight 2025”.
3. The import year.
4. Without an import year, nearby dates and the log title for workouts, as described in [what warrants review](#what-warrants-review). Other tabs suggest a year and ask.

An import year overrides nearby dates and the log title. In a file that crosses New Year, write the year on the entries from the other year or leave the field blank. A completed date that falls in the future or does not exist is still questioned. Accept 1900 through the current year.

Keep the import year with the review, so it survives a pause and covers deferred entries. It also completes a date typed without a year in **Correct entry**. An entry whose date is already settled keeps its own year there, even if the import year was blank.

### Weight units in text

First identify what each number describes. Keep a performed load separate from individual plate denominations, an approximate conversion, a prior performance, a goal or a prescription. A kg plate breakdown can explain a total recorded in pounds. A note about last week’s PR cannot set today’s unit. Never count the same weight twice.

Resolve each performed physical weight in this order.

1. An explicit unit on that quantity or a source declaration clearly covering it.
2. Clear evidence for that exercise and set in the heading, results and nearby notes.
3. The lifter’s [confirmed exercise preference](../02-training-records-and-their-meaning/Exercise-Library.md#import-weight-preference) for the resolved identity.
4. The override selected for this upload.
5. The account’s [default import weight unit](../02-training-records-and-their-meaning/Profile-and-Body-Tracking.md#import-weight-unit).

These fallbacks apply to physical weights only. Always preserve an accepted individual correction on reimport. An explicit unit overrides a default. Pause before applying a material inference, malformed unit or conflict in the evidence. Never fill `82.5G` by fallback. If identity is uncertain and could change the unit, defer the load. Apply no weight default to a machine level or band. Keep the added-load convention independent from the selected unit. The Bodyweight section’s declaration cannot set workout units.

Scan the whole exercise history in the selected input before suggesting defaults, even in newest-first files. Repeated explicit kg loads on the same machine can reveal a conflict with an lb fallback. Present one compatible group for confirmation, with exceptions available individually. Do not use a simple majority to rewrite unmarked weights. Bench and deadlift entries can change units between sessions. A machine-specific default requires confirmation and a resolved identity.

Display the proposed value, unit, basis and affected entries. Preserve the chosen defaults across restarts and recheck changed dependencies before saving. A settings change cannot reinterpret a reviewed or saved value silently. Let the user correct exceptions, confirm a group and separately opt into a reusable exercise preference.

| Source | Expected handling |
| --- | --- |
| July 3 preacher curls, `35x1, 30x1, 25x1` | The note identifies 25 kg on this machine. Propose kg for the compatible group for confirmation. Offer to remember the machine preference. |
| Mar 23 bench, `95KGx1, 85x4` | Keep 95 kg and propose kg for the bare 85. Independently review the six results against five listed sets and the note about an extra set. Neither decision settles the other. |
| Dec 27, 2025 bench, `210x1, 175x4` | Keep the reported totals separate from the kg plate description. Do not relabel 210 as kg or derive another set from the plates. |
| Aug 10 bench | A prior 100 kg double in the note does not change the units of today’s 225, 200 and 180. |

### Import coverage report

Before **Save import**, reconcile the original source against the selected tab. Partition nonblank text into traceable passages, splitting mixed lines when necessary. Every passage gets one disposition, even if it produced no record. Count a passage once when it supplies several sets. Count records and review questions separately.

| Disposition | What the user can inspect |
| --- | --- |
| Successfully parsed | The proposed records and their source passages |
| Requires review | Recognized facts with open questions and the affected fields |
| Previously imported | Links to matched occurrences and retained decisions |
| Intentionally omitted | The rule or user decision explaining the omission |
| Unrecognized | Potentially relevant text that has no supported interpretation |
| Outside selected upload type | A quiet count of excluded material, with no unrelated prompts or extraction |

Show the unrecognized excerpt, source location and adjacent relevant context. Let the lifter attach it to the right entry, supply a missing record or value manually, or dismiss it with an omission decision. Bypassing leaves it reviewable in **Unresolved items** after saving. Keep only the relevant excerpt then. A file with only unresolved candidates must allow review even when no record is ready. If a read stops early or the report leaves a gap, show incomplete coverage and require a successful rescan before finalizing. A fully accounted file can still contain interpretation errors.

Check recognized entries for internal omissions too. Reconcile load counts, result counts, group members and claims in the notes. For a contradiction, show both readings and withhold disputed results. On Feb 27, the M-Torture reverse pec deck heading and listed reps conflict with a note describing a different machine at 20 kg for 10 and 9. Propose the substitution for review. Never count both versions automatically. On Dec 8, flag the [squat depth conflict](../02-training-records-and-their-meaning/Workouts-and-Sets.md#contradictory-results).

#### Check inside each entry

- **Continuations.** A line outside the usual field layout may complete the preceding note. Lines 1787–1790 list three face-pull sets at 38.5, then suggest that the third used 33. Present the possible correction on the third set. Do not create a fourth set. Offer an unstructured comment such as line 2670 for attachment to the session.
- **Alignment.** Preserve result positions. In `12, qp` keep the first result and request the second. A lone `11` after paired rounds needs a partner decision. Keep `N/A` intact when splitting slashes. A trailing comma alone creates no extra result. Compare counts only after resolving malformed loads and removing parenthetical weight conversions from the count. A conversion after a stray comma, as at line 5383, still describes the preceding load.
- **Scope.** When `N/A` covers an explicitly skipped exercise, retain the skip and its reason once. For an uncertain scope show the discrepancy once per affected occurrence. Keep a clear top set when only the backdowns are disputed. For example, Jan 1’s 315 lb squat single survives review of the shorter backdown list.
- **Repeated wording.** “Instead of” in a form cue, a load change or a comparison is not a substitution. Require a note saying another machine did the work.
- **Narrative context.** Check what actually happened before raising a question. A note saying the wrong plate was used can agree with the recorded load. Lines 976–978 already list the actual 145 lb first set. A setup cue about gripping too high says nothing about squat depth. Preserve results and avoid redundant prompts when the evidence agrees.

### Review shared workout dates first

**Flag every new date collision before duplicate matching.** Group all workout entries sharing a logged date, even if their contents appear identical, within the file or across the upload and saved history. Include nonadjacent headings, different activities, and different times. Apply the same check to manual entry and date changes, including restorations. Exclude the very record being edited. Restore known source decisions first. A verified unchanged occurrence refers to its saved workout or existing pending item. Use resolved dates when matching a later cumulative file. Count it only once. If identity is uncertain, show the date question before offering any match or merge.

- Show **Check workout dates** with the source dates, current dates, times if known, descriptions, and distinguishing details for every session. Offer **Edit date** on each and **Confirm same date** for genuine shared dates. Never infer a replacement date from file order or merge sessions at this step.
- Preserve the original heading when correcting a date. Stage changes to saved sessions as explicit, revision-checked updates. During import they take effect only through **Save import** or later approval. Recheck the old and new dates, including any newly created collisions, before matching records, resolving dated exercises, or proposing block assignments.
- Once confirmed, keep distinct sessions even if both are cardio. If evidence still suggests the same occurrence was submitted twice, follow [repeat matching](#repeated-uploads-and-corrections). Remember the resolved group and date choices. An additional workout or a date change that creates another shared date requires review again. Unrelated edits do not.
- When bypassed, keep affected incoming sessions and proposed date changes pending. Existing saved records retain their dates. Other ready work can be saved. After resolution, review any resulting matches or block changes before approval. Keep this decision specific to the displayed workouts.

The owner identified a date error in each pair of rides labeled April 19 and July 19. Ask which dates to correct. Neither the intended dates nor the direction of the corrections can be inferred. The Dec 18 ride and upper session illustrate the other outcome when the lifter confirms both dates.

## What warrants review

| Example | Expected handling |
| --- | --- |
| Late 2025 entries in a file titled “Lifting 2026” | Preserve explicitly supplied years. Give an undated year to a session from the nearest dated session in the file, and label it as taken from nearby dates. When an [import year](#import-year) is set, use it instead. Ask when the neighbors disagree, the gap exceeds 120 days, the result falls in the future, or the title names a year the file does not contain. A title alone sets the year only if the sessions do not cross New Year. |
| `12/5/0202` among December 2026 sessions, or `2006`, `2025` or `2062` where the sessions on both sides are from 2026 | Suggest the same month and day in the year that fits the nearest dated entries, never in the future, and show why. Save nothing until the lifter accepts it, enters another date or keeps the date as written. An impossible year cannot be kept. With no other dated entry, suggest the latest date it could be. Question a valid year only when the date is in the future, or when it is more than 120 days from close neighbors on both sides and the suggested year is not. Make the same suggestion where a missing year has to be asked about. |
| `BENCH PRESS (185) / TRICEP EXTENSIONS (60)` with `5/18` | Read each load with the exercise written beside it. Bench has 185 lb and the extensions have 60 lb. Never move a load to the other member. If only one member lists a load, leave the other without one. |
| Nov 16 bench header `225x1, 210x1, 190x3` and five rep results | Read three sets at 190 from the combined evidence. The planned 235 lb press and 275 lb unrack are not completed presses. |
| Mar 16 bench `90KGx1, 82.5Gx4` | Suggest 82.5 kg and show why the unit needs confirmation. Treat the 100 kg single mentioned only in the note as a separate proposal. |
| July 13 bench header with six sets and five rep results | Show the conflicting counts and the note about three backdowns. Do not manufacture the missing result. |
| Oct 9 regular and deficit deadlifts under one heading | Create ordered exercise occurrences for the two movements. Preserve the common excerpt and attach each result exactly once. Apply the same rule to bench and Spoto press. |
| Nov 16 paired results `6/16, 8/14, 7/10` | Preserve the three rounds when exercise order is clear. Ask if an ambiguous pairing could attach reps to the wrong exercise. |
| Dec 15 bench results `1, 0, N/A` | Retain the completed rep, the missed attempt, and the unconfirmed outcome separately. Never create an attempt from `N/A` alone. |
| `WEIGHTED PULLUPS (45)` or weighted dips | Treat a listed weight as added load by default. With the owner’s lb fallback, 45 means 45 lb added. Honor a stated metric unit or contrary explicit convention. |
| Finger extensions with four sets of 25 and one fixed resistance | Keep the sets without requesting a load. Preserve machine levels and band labels without inventing physical weights. |
| Dec 15 note stating all deadlift attempts used straps | Mark the deadlift sets as strapped, including the misses. Leave belt use unknown unless the source establishes it. A mention of equipment on one set alone applies only to that set. |
| `Last set was 1 maybe 2 RIR`, `5 @8`, or `RPE: 8, 8.5, 9` under an exercise | Propose the [rating](../02-training-records-and-their-meaning/Workouts-and-Sets.md#set-purpose-and-perceived-effort) for the sets the text names and show the original words. Save it only after confirmation. If the text names no set, ask which. Skipping keeps the note and leaves the sets unrated. Targets, denials, ratings from another day and invalid values raise no question. |
| Informal spelling, an unknown bike distance, or a missing optional RPE | Preserve the note or unknown value without interrupting review. A valid omission needs no guessed replacement. |

Keep absent purpose, RPE, and equipment answers blank. Preserve approximate, out-of-range, or malformed ratings under the [effort rules](../02-training-records-and-their-meaning/Workouts-and-Sets.md#set-purpose-and-perceived-effort). [Analytics defaults](../04-analysis-and-conversation/Training-Analytics.md#volume-and-effort) apply when results are read. Never insert an assumed effort into the imported record or add reps to reflect how many more the lifter might have performed.

### Exercise and block choices

Use the [exercise library](../02-training-records-and-their-meaning/Exercise-Library.md#finding-and-editing-an-exercise) to show plausible matches with identifying equipment and grip details. Let the lifter choose a match or create a separate exercise. Choosing a machine for one ambiguous occurrence does not establish a permanent alias.

For generic competition lift headings, [propose the dated competition choice](../02-training-records-and-their-meaning/Exercise-Library.md#generic-competition-lift-names) once per compatible group. Separate explicit variants before applying an alias. Let the user handle exceptions first and choose whether to save a personal alias. Stage new exercises and aliases until the import commits. A new movement may have a confirmed identity while suggested roles and muscles await review.

Match a compatible open block before proposing another. The latest logged date is a coverage boundary only. A subsequent block may prompt a separate closure proposal. Both creating and closing a block need confirmation.

For a [new block](../02-training-records-and-their-meaning/Training-Blocks-and-Phases.md#blocks-discovered-during-import), show the observed date span and supporting sessions once for the proposed group. Let the user adjust the proposal, match an existing block, or decline. Creating a block requires confirmation. Review overlapping or conflicting assignments individually.

Keep workout descriptions such as `SBD_practice_day`. A missing week or day is valid. The user can decline a proposed program label and retain the block. Explicitly unprogrammed sessions stay unassigned. Cardio otherwise follows the same date-based assignment rules as lifting.

### Approximate dates

For `12/~24/25`, propose **approximately Dec 24, 2025**. Let the lifter accept the approximation, correct the date, or defer the decision. Once accepted and saved, include the workout in historical analysis and keep the approximation visible in Trends, Chat, and the source record. If uncertainty could change a block assignment or period comparison, request clarification before treating that relationship as settled.

The first-of-month rule for confirmed monthly weigh-ins is a separate convention. An unknown workout date cannot use that fallback.

### Incomplete records

Preserve each independently usable part of a session. Apply the following rules to the affected exercise without dropping valid neighboring exercises or shifting rounds.

| Evidence | What enters the workout |
| --- | --- |
| A load with blank reps and blank notes, with no other result | Omit the exercise. On May 5, save the five Larsen press sets and omit `PULLUPS (0)`. Do not create a failed attempt or a pending exercise just because the load was listed. |
| A load and meaningful exercise notes but no reps | Retain the exercise, load, and notes. Leave the rep count unknown. If the notes explicitly say the exercise was skipped, preserve that outcome. |
| An explicit zero, partial rep, or reported `N/A` | Preserve the recorded result in context. A zero-rep miss is different from an empty rep field. |
| A timed hold or a ride with a duration and unknown distance | Keep the measured effort. Repetitions are unnecessary for a timed result. |

If the record still lacks required information, hold it for correction. Examples include an undated workout, a weigh-in missing its weight, and a nutrition entry missing calories and a macro. If omitting empty exercises leaves no session content, do not save an empty workout. For manual entry, show missing requirements on the form. For imports, allow unresolved information to be completed later.

### Partially resolved workouts

Save each independently confirmed component. Keep missing values distinguishable from pending proposals and intentional choices. Show the scope of each omission in the summary.

| Question still open | Save and count now | Withhold until resolved |
| --- | --- | --- |
| Date missing or shared date awaiting review | Other unaffected workouts | The affected incoming workout and any dependent changes |
| Exercise identity or set pairing unclear | Independent activities, results and usable session context | Affected occurrences or uncertain links and any results that depend on them |
| Physical load unit unresolved | Confirmed sets, full reps, frequency and otherwise eligible muscle volume | Comparable weight, load records, load volume and e1RM for affected sets |
| Exercise type or muscle targets unknown | Exercise history, general volume and metrics independent of the missing classification | Role-dependent analyses, effort assumptions or muscle counts requiring the missing assignment |
| Block assignment unresolved | Calendar history, description and confirmed performances | Proposed block, week and day and their use in program summaries |
| Extra set in a note | Original note and listed sets | The proposed set and its contribution to results |

For Mar 16, bypassing the unit question alone leaves five confirmed bench sets with 31 full reps. Only the 90 kg set has a usable load. Retain the raw `82.5G` separately. Later approval fills the four missing loads in place. A pending 100 kg single stays independent. Do not save a workout if withholding its activities would leave no usable session content.

## Review interactions

Show the record type, date or other identifying context, original excerpt, proposed interpretation, and reason together. When a choice changes an existing record, show its saved value alongside the proposed change. If no reliable interpretation exists, explain what is missing and let the user supply it or skip.

| Action | Effect |
| --- | --- |
| **Accept** | Use the displayed interpretation for the indicated item. Leave unrelated proposals untouched. |
| **Correct** | Let the user enter or select the intended value. Validate it and preserve the original excerpt. |
| **Skip** | Decline this proposal. Show which portion of the record would be omitted before the user acts. |
| **Bypass all reviews** | Stop prompting for this upload and go to the summary. Preserve earlier decisions. After **Save import**, unanswered proposals remain available in **Unresolved items**. |

Accepting the Mar 16 unit correction does not confirm the additional single. Skipping the single leaves the working sets and the original note intact. Skipping a review item is also distinct from recording that the lifter skipped an exercise.

### Grouped decisions

Group questions only when the same action makes sense for all matching entries in the current upload. Show the original excerpts, affected count, and intended effect. Let the lifter act on one entry, a selected subset, or every remaining match. A decision removes those entries from the remaining group.

For example, suppose the lifter wants to review the fallback for 12 compatible unmarked exercise loads. The lifter selects two and assigns kg, then corrects a third individually. **Apply to all remaining (9)** can now assign lb to the other nine. If the lifter starts with that action, all 12 eligible entries are affected. Explicit units, conflicting contexts, and previously resolved or skipped entries stay untouched.

Show a preview before applying a group action. Keep the same limits when revisiting unresolved items. A group decision alone never establishes a default for future uploads. Saving a personal alias is a separate action. Remembering a decision for an unchanged source entry is different from applying it to new entries.

## Saving or cancelling an import

Until **Save import**, keep the parsed entries, proposals, and review decisions separate from live records. Accepting an item changes the preview only. **Cancel import** discards the pending upload and its decisions without changing existing history or creating unresolved items.

Show the coverage report and unresolved text alongside the record counts. The summary separates new records, updates, unchanged matches, omissions, and unresolved questions. Let the lifter inspect what will be withheld, including whether a question affects one field, a set, or an entire record. Count questions separately from records because a single workout may contain several questions.

On **Save import**, recheck every update against the version reviewed. If a target changed, pause the save and show the original, current, and proposed values for review. A deleted target cannot be recreated by a pending update. Bypass cannot approve a guessed value, create an unconfirmed block, add a proposed extra set, or overwrite an existing record.

Save all ready records, confirmed related changes, review outcomes, and unresolved items in [one transaction](Application-Services.md#import-and-review-boundaries). A conflict or write failure leaves history unchanged and preserves review progress. On success, report what changed and link to outstanding items. Intentionally deferred values stay outside saved history.

## Resolving items after import

**Upload → Unresolved items** is a separate view from resuming an unfinished file. Show outstanding items by upload and record type. Include the original excerpt, the proposed interpretation or missing information, the reason for review, and the current saved value when applicable.

| Action | Result |
| --- | --- |
| **Approve** | Validate the proposed change against the current record. Apply it once when valid. If no proposal exists, require the user to supply the missing information first. |
| **Edit** | Let the lifter revise the proposal or fill in missing details. Preview the result and require approval before saving it. Leaving the editor without approval leaves the item pending. |
| **Decline** | Close the proposal without adding or changing the disputed data. Keep the source excerpt and decision. |

If the underlying record changed, show the difference before approval. Add a resolved set to its original workout without duplicating the session. If the entire record was withheld, create it only when its minimum information is present. Refresh affected charts, totals, personal records, Profile, and evidence for subsequent chat answers after approval.

Pending values cannot contribute to charts, calculations, personal bests, current weight, or factual claims in Chat. Confirmed portions of the same workout remain usable. For example, approving the Mar 16 unit correction and bypassing the proposed 100 kg single saves the listed sets when the import is saved. Only a later approval of the single adds it to performance history.

## Repeated uploads and corrections

After [date review](#review-shared-workout-dates-first), check within the file and against saved records for the current account and selected type. Preserve a link from each resolved source occurrence to its accepted record and decisions, separate from the record’s current values. Use the relevant source passage, surrounding context, occurrence count and earlier matches. A changed filename or reordered file alone must not create a new entry. A filename, line number, date, program label or identical text alone cannot prove a match.

| Match outcome | Action |
| --- | --- |
| Confirmed unchanged source | Skip automatically. Preserve corrections and accepted, skipped or declined decisions. Link any open proposal once. Reuse confirmed dates and shared-date decisions for unchanged occurrences. |
| Probable updated source | Compare the original, current saved values and incoming changes, including notes. Require review before applying an update. |
| Ambiguous duplicate | Show the candidates, including repeated identical occurrences. Ask whether to match an existing record or keep both where allowed. Do not collapse repeated entries by text alone. |
| Confirmed new source | Include it as new in the summary. Check for [previous deletion](#previously-deleted-entries) before preselecting anything. |

For proposed changes offer **Keep existing**, **Update**, or **Keep both** where permitted. Bypass preserves saved history and defers the uncertain match. If a decision creates another shared workout date, return to date review. File selection on one tab cannot suppress entries on another.

| Example | Why it matters |
| --- | --- |
| Two rides originally labeled July 19 | Show four loops in 34:30 and three loops in 28:00 during date review. Retain both original labels and apply only the lifter’s corrections. |
| May 11 and 12 share Strength Block 2, week 3, day 1. | The second entry is marked `CONTINUED`. Both dated sessions belong in history. |
| The lifter corrects 2,000 lb to 200 lb in Trends, then uploads the original file again. | Protect the saved correction. Reappearance of the original text gives no permission to restore the old value. |
| A daily nutrition summary already exists. | Show conflicting totals for correction or retention. A second total for that date cannot be added as another meal. |

Keep original values, units, source excerpts, and corrections available through the [source record editor](../01-product-and-user-experience/User-Experience.md#correct-a-value). A saved correction refreshes the affected history, charts, derived profile values, and evidence used in subsequent answers.

### Previously deleted entries

Apply this rule to Workouts, Nutrition, Bodyweight and Limb Measurements. After resolving any shared workout dates, compare the original source occurrence against the account’s [deletion markers](Data-Model-and-Units.md#revisions-and-permanent-deletion). A match displays **Previously deleted** and an unchecked **Import as a new record** option. Show only the newly supplied evidence. Exclude it from bulk selection, automatic saves and bypass. Report exclusion as an intentional omission. Explicit selection still requires normal validation and **Save import**. Create a fresh ID with no old revisions, pending actions or citations.

A possible match requires review. Do not infer deletion from a date, name or similar performance. A changed source may be unrecognizable from a minimal marker alone. A verified live match after deliberate re-entry follows ordinary unchanged-source rules. When identical occurrences include both retained and deleted records, preserve multiplicity and ask if the mapping is uncertain.

## Recovery and source retention

Resuming a paused import after closing the browser or restarting the Ubuntu host is required for the MVP. Preserve progress locally, including the selected tab, pending entries, individual and grouped decisions, and current review position. Resume from Upload without requiring another file selection. Chat and Trends remain usable against saved history throughout review.

If a save is interrupted, check whether the transaction completed. Return the saved outcome if it did. Otherwise, resume the review or summary with previous decisions intact. Retrying must never duplicate a record or a pending question.

Keep the original file locally only while needed to process or resume the upload. On completion, retain the relevant source excerpts, original quantities and units, import outcomes, review decisions, and correction history. Include enough context to resolve deferred items without the file. Discard the app's temporary copy of the full file on completion or cancellation. Leave the user's own file untouched.

## Checks for review

| Scenario | Passing result |
| --- | --- |
| Import both April 19 and July 19 pairs, correct their dates and reupload the same entries in a different order. | Both groups receive date review first. Confirmed matches preserve corrections without another prompt. |
| Add a previously unseen session to an already confirmed date. | Review the changed group again. A retry of the same submission cannot create a new collision. |
| Bypass the Mar 16 unit and extra set. | Five bench sets count for reps. Only the first has a confirmed load. Each later approval changes only its own part. |
| Approve changes, then cancel at the summary. | No history, profile value, or outstanding review item changes. |
| Fix three exceptions in a group of 12, restart the host, then apply a common fix. | The same three decisions survive. Only the nine outstanding matches change. |
| Bypass the Mar 16 extra single and save, then reopen Unresolved items. | The 100 kg single stays out of performance results until approved. Editing and approving it adds one set. Declining it instead leaves the workout unchanged. |
| Import the May 5 session, then test a version with notes on the pull-ups. | Blank reps and notes omit the pull-ups. Notes alone preserve the exercise with unknown reps. Both versions retain the Larsen press sets. |
| Accept the approximate Dec 24 run. | The run contributes to historical results with its approximation visible. An uncertain period boundary prompts clarification. |
| Reimport a mixed file with unchanged, edited, and new sessions. | Unchanged entries add no duplicates or repeat prompts. Changed matches require review. New entries appear in the summary. |
| Finish a mixed-file import with deferred items. | The full uploaded copy is gone. Each outstanding item remains reviewable from its retained excerpt. |
