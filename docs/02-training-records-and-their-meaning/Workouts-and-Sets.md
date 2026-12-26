# Workouts and sets

[Table of contents](../Table-of-Contents.md) · [MVP scope](../01-product-and-user-experience/MVP-Scope.md) · Training records and their meaning · 4 of 14

This specification defines how to record a session as performed. Examples from `LiftingNotes2026.txt` illustrate the information to preserve across different logging styles. [Training analytics](../04-analysis-and-conversation/Training-Analytics.md) defines how these records contribute to metrics.

## What counts as one workout

A workout represents one session with a logged date and session content. It may include lifting, timed efforts, cardio, or a combination. Keep a session's overall notes alongside its activities. The lifter can record what happened without supplying a plan, exact start and end times, or total lifting duration.

| Situation | Expected record |
| --- | --- |
| Dec 18 bike ride and unprogrammed upper session | Confirm the shared date during review and keep two workouts. A date alone cannot establish a duplicate. |
| Dec 15 mock meet from 11:06 PM to 1:12 AM | One workout dated Dec 15. Preserve the original time text without splitting the session at midnight. |
| Dec 5 `w3d4-5` | One workout in week 3 with both day 4 and day 5. Retain the logged exercise order across the combined session. |
| Dec 13 practice session naming a block without week or day | Assign Block 6 with description `SBD_practice_day`. Week and day can remain blank. |
| May 11 and May 12 · Strength Block 2, week 3, day 1 | Keep two workouts for the same program day. Preserve `w3d1 CONTINUED` on May 12. |

Flag any two or more workouts sharing a proposed date for [date review](../03-data-entry-and-integrity/Entry-Import-and-Review.md#review-shared-workout-dates-first) before deciding whether entries overlap. This applies to distinct activities and different clock times too. Keep confirmed same-day workouts separate.

If two sessions share a date and their order is unclear, distinguish them by their content and any supplied labels. File position alone is unreliable. The Dec 19 forearm circuit appears between the Dec 18 entries.

For an [approximate workout date](../03-data-entry-and-integrity/Entry-Import-and-Review.md#approximate-dates) such as `12/~24/25`, retain the approximation after confirmation. Show it in Trends and Chat and clarify uncertain block boundaries before assuming membership.

Every workout has a `description` field for the session label, separate from freeform notes. For example, `block 6 w2d3` gives description `w2d3`, week 2, and day 3 within Block 6. A workout may belong to one block without any week or day values. Cardio defaults to the block covering the date when one exists. An explicitly unprogrammed workout keeps its description and has null `block_id`, `week`, and `day`. See [workout assignment](Training-Blocks-and-Phases.md#assigning-a-workout) for overlaps, suggestions, and exceptions.

### Time of day

When opening a new manual workout form, suggest the previous host calendar date from midnight through 3:59 AM and today from 4 AM onward. Show this editable date and retain it across navigation and time changes. Never shift an explicitly supplied date, including a 12:09 AM Dec 1 squat logged for Dec 1. A missing historical import date requires review. Body records and Chat calendar periods keep ordinary calendar dates.

Use the workout's **start time** as logged. If the start is missing or unknown, use the **end time**. If neither is available, store `null`. A duration such as a 29-minute ride supplies no time of day.

| Label | Inclusive clock times |
| --- | --- |
| Morning | 4:00 AM through 11:59 AM |
| Afternoon | 12:00 PM through 5:59 PM |
| Night | 6:00 PM through 3:59 AM, spanning midnight |

For example, a workout from 5:50 PM to 7:00 PM is **Afternoon**. The Dec 19 forearm circuit lists only a 5:47 PM finish, so it is also **Afternoon**. A 3:59 AM start is **Night** even if the session ends after 4:00 AM. The label never shifts the workout to a different logged date.

## Exercise order and set details

Preserve each occurrence of an exercise in the order logged, even if the lifter returns to the same exercise later. Refer to the [exercise library](Exercise-Library.md) for identity, machine, grip, aliases, and the exercise's role on the workout date. Keep each occurrence's sets and notes together.

| Detail | What to preserve |
| --- | --- |
| Order | Position within the workout, set order within the exercise, and round when grouped. |
| Load | Entered value, unit, and meaning for each set. Retain changes between sets. A missing value stays unknown. |
| Performance | Repetitions, elapsed time, or other relevant result as reported, including partial work and unsuccessful attempts. |
| Purpose and effort | Optional set purpose and reported rating of perceived exertion (RPE). |
| Context | Side when given, equipment and setup details, cues, and comments specific to that occurrence or set. |

Track strap use on deadlifts, belt use on deadlifts and squats, and elbow wraps on bench press for each applicable set. Preserve **used**, **not used**, and **unknown** independently. A note about beltless warm-ups alone leaves the working sets’ belt status unknown. These details support filtering within a lift’s overall ranking.

The [manual form](../01-product-and-user-experience/User-Experience.md#enter-one-record) lets the lifter change an exercise, load, set, or result without rebuilding the rest of the session. For imports, keep the original passage available alongside the interpretation. A correction to a single set leaves neighboring sets and the exercise library unchanged.

### Read loads and reps together

In the Nov 16 bench entry, the header `225x1, 210x1, 190x3` describes how many sets used each load. The next line gives the reps `1, 3, 3, 3, 3`.

| Set | Load | Reps |
| --- | --- | --- |
| 1 | 225 lb | 1 |
| 2 | 210 lb | 3 |
| 3 | 190 lb | 3 |
| 4 | 190 lb | 3 |
| 5 | 190 lb | 3 |

The note mentions a planned 235 lb top set and a 275 lb unrack. Neither counts as a completed bench press. The meaning of `x` depends on the surrounding text. Another lifter may use the same notation for repetitions.

On July 13, the bench header describes six sets but the results contain five entries. Present both alongside the note about three backdowns. Leave the discrepancy visible until resolved. Do not add a sixth result or silently change the header.

### One heading with several exercises

A single heading can describe multiple exercise identities. Split the results into ordered occurrences wherever the movement changes. On Oct 9, `405x1, 315x1deficit, 325x1deficit, 315x2deficit` and `3, 4, 4, 4, 4` yield one regular deadlift set followed by four deficit sets. On April 20, two bench sets at 92.5 kg precede four Spoto press sets at 82.5 kg. A return to the first movement creates another occurrence.

Link each occurrence to the shared excerpt. Preserve individual set order, rounds, and the scope of each note. If a modifier’s scope is unclear, ask before assigning the affected sets.

### Load conventions and unilateral work

Keep total load, per hand, per side, added weight, and assistance distinct. Label the convention when displaying a set. For example, pull-ups with zero added weight still involve bodyweight. Missing load, zero added weight, and assistance describe different situations.

Use one identity for matching weighted and unweighted movements, including the same grip and execution. A specified weight on a weighted bodyweight exercise defaults to added load. For example, `WEIGHTED PULLUPS (45)` means 45 lb added in the log. Keep explicit units and assistance distinct. Store machine levels and band descriptions with their equipment. Fixed-resistance exercises such as finger extensions can record reps with no setting. See [resistance and load conventions](../03-data-entry-and-integrity/Data-Model-and-Units.md#resistance-and-load-conventions).

Preserve which side performed the work when supplied. A machine loaded per side does not by itself imply that the lifter performed separate left and right sets. Retain explicitly different results for each side. Never double an unlabeled rep count to estimate bilateral volume.

Allow different units in one workout. Preserve the original values when switching display units. For the Mar 16 entry `90KGx1, 82.5Gx4`, show why kg is a plausible reading for the second load and request review before applying it.

### Set purpose and perceived effort

The lifter can label a set **warm-up**, **top set**, **backdown**, or **standard working set**. Leave the purpose unset when unknown. A change in weight alone does not establish the purpose.

Unlabeled sets count as working sets for [default volume](../04-analysis-and-conversation/Training-Analytics.md#which-sets-count). Keep unreported RPE blank. For exercises other than competition lifts and variations, [effort analysis](../04-analysis-and-conversation/Training-Analytics.md#perceived-effort) assumes RPE 8+ when no assessment was supplied. A reported value, range, or bound takes precedence.

Use **RPE** as the only structured effort measure. Accept values from **0 through 10**, including decimals, ordered ranges, and bounds such as `<5`. Preserve a stated approximation such as `~8` separately from an exact 8. Validate each endpoint and require the expression to cover at least one possible rating. Keep out-of-range or malformed expressions in the source without silently clamping or converting them. Ask for clarification only when the interpretation would materially affect the record. A bound preserves what the lifter could judge without assigning a more precise number. Keep a prescribed target in context and populate the set's RPE only from an assessment of the work performed.

When a note reports reps in reserve (RIR), use the lifter's convention `RPE = 10 − RIR`. Preserve the source wording for inspection without storing a second effort field. Apply the assessment only to the indicated sets. An import proposes every rating it finds and saves none without [confirmation](../03-data-entry-and-integrity/Entry-Import-and-Review.md#what-warrants-review).

| Report | RPE recorded | Interpretation |
| --- | --- | --- |
| `2 RIR`, `1 RIR`, or `0 RIR` | 8, 9, or 10 respectively | Zero RIR is a reported value. |
| “Last set was 1 maybe 2 RIR” | 8–9 | Convert both endpoints and keep the range on the last set only. |
| “Less than RPE 5” on the 375 lb deadlift single | `<5` | Keep the strict upper bound. Leave the three backdowns unrated unless separately assessed. |
| `RPE ~8` | Approximately 8 | Keep the qualifier. Only the unadjusted estimate is available until exact effort is confirmed. |
| `RPE 11` or `RPE 70% of e1RM` | No valid numeric rating | Preserve the note. Do not cap at 10 or interpret a percentage as RPE. |
| Target RPE 7–8 with no assessment | `null` | Preserve the target in the note. |

## Results and attempts

Keep the reported performance and the outcome of an attempt distinguishable. A lifter can complete several reps and then miss the next one. Retain the completed work, any reported partial effort, and the missed attempt without adding a successful rep.

| Result | Evidence | Example |
| --- | --- | --- |
| Completed | The lifter reports successful work. | Dec 15 bench at 250 lb for one rep. |
| Partial | The lifter reports incomplete range or a fraction of a rep. | Preserve the partial in a set logged as `5.5` without rounding it up. |
| Missed | The lifter attempted the lift unsuccessfully. | Two separate 500 lb deadlift misses on Dec 15, each with zero completed reps. |
| Skipped | The lifter explicitly says the work was omitted. | The preacher curl entry says the exercise was skipped entirely. Preserve the reason without generating failed sets. |
| Unknown | The evidence does not establish what happened. | A blank or unexplained result cannot establish success or a failed attempt. |

On Dec 15 the bench results are `1, 0, N/A` at 250, 265, and 275 lb. Keep the recorded `N/A` distinct from the miss at 265. Do not invent a 275 lb attempt. Likewise, if a note says one or two reps in each set were partial, preserve that uncertainty instead of subtracting a fixed count from each result.

Omit a load-only exercise when reps and notes are blank and no other result was recorded. On May 5, keep the five Larsen press sets and omit the blank pull-up entry. If the exercise has notes but no reps, keep it with the notes and unknown reps. Preserve recorded misses, timed efforts, and explicit outcomes. See [incomplete records](../03-data-entry-and-integrity/Entry-Import-and-Review.md#incomplete-records).

### Contradictory results

If a note explicitly disputes the listed result, show both sources and request confirmation of the affected performance before counting it. Retain the reported value independently of the confirmed full reps and outcome. A merely difficult or ugly successful rep still counts.

For the Dec 8 low-bar squat the heading and rep line list 405 × 1, but the lifter describes stopping above depth. The confirmed interpretation is one partial attempt, zero full reps and unknown fraction. Preserve the listed 1 and note, count no completed single or full-rep volume at 405, and keep all three 365 lb singles. Do not turn the partial into a miss. For Dec 1 the lifter reports barely reaching depth at 390 lb, which counts.

### Fractional reps

Keep the exact reported count and distinguish its whole and fractional parts. Do not round a partial into a completed rep. The fraction describes reported progress through a rep. Whether the attempt failed depends on the evidence.

| Logged reps | Full reps | Partial component | Context |
| --- | --- | --- | --- |
| `8` | 8 | 0 | Eight completed reps. |
| `8.5` | 8 | 0.5 | Eight completed reps and a reported half rep. |
| `0.99` | 0 | 0.99 | On June 17 the lifter lost grip before lockout at 455 lb. Record one missed attempt with the reported fraction. |
| `0` | 0 | 0 | Each Dec 15 deadlift miss at 500 lb has zero reported reps. |

### Advanced techniques

For the MVP, keep drop sets, rest-pause work, and forced negatives in set-level notes with their original notation. Preserve any separately listed loads and results in order. No separate segment editor is required.

For example, the EZ-bar cable curl result `14+4` describes one set of 14 regular reps followed by four forced negatives. Record 14 regular reps and retain `14+4` with the explanation in that set's note. Do not turn it into 18 regular reps or create an extra set. Interpret other uses of `+` from their own context.

## Supersets, circuits, and rounds

An exercise group can contain two or more exercises with no fixed upper limit. Preserve exercise order within each round and keep each member's sets in its own performance history. For the Nov 16 superset, the order of the exercise names establishes the order of the paired results.

| Round | Incline Smith bench | Normal-grip pull-ups | Source |
| --- | --- | --- | --- |
| 1 | 140 lb × 6 | 16 reps, zero added load | `6/16` |
| 2 | 120 lb × 8 | 14 reps, zero added load | `8/14` |
| 3 | 110 lb × 7 | 10 reps, zero added load | `7/10` |

Changing the second bench result leaves its partner and all other rounds intact. A missing partner does not shift later rounds. If a single `N/A` follows a paired round and its scope is unclear, preserve the text and ask which results it applies to. A slash in isolation does not establish a superset.

The Dec 19 forearm circuit illustrates a three-exercise group. Each movement has four logged sets. When the sequence is confirmed, each round contains three wrist roller extensions, 25 finger extensions, and five crush grip trainer reps. A session title alone cannot establish round order. If a member skips a round, preserve the other members' results in that round.

## Editing a saved workout

Use the [source editor](../03-data-entry-and-integrity/Application-Services.md#edit-a-workout) to add missing exercises or sets, remove duplicates, reorder activities and sets, and repair groups or round assignments. Preview the resulting workout before saving. Keep each surviving set’s identity, result, and notes together. Removing a duplicate in round two must leave round three intact. Preserve the original text and record the correction.

If removing the last activity would leave no session content, offer the separate [permanent deletion flow](../03-data-entry-and-integrity/Application-Services.md#permanently-delete-a-record). Deleting one session leaves other sessions on the same date intact.

## Timed efforts and cardio

Timed strength work can have both a load and a duration. The Dec 5 mixed-grip hold was 405 lb for four seconds. A weighted plank entry lists three separate efforts of 60, 50, and 45 seconds at 25 lb. Keep seconds distinct from repetitions.

For cardio, preserve the activity, duration, distance, approximate values, stated intensity, and notes when supplied. The workout date groups activities into a session only when the entry indicates they belong together.

| Source example | Expected record |
| --- | --- |
| Dec 18 bike ride | Retain 29:30 as 29 minutes and 30 seconds, the light-to-moderate description, and two loops in the notes. Distance remains unknown. |
| Nov 11 heading says bike ride, but the results describe running and biking | Keep one session with 1.5 miles running in 17:00 and 0.75 miles biking in 5:30. Preserve the heading. Do not attribute both distances to biking. |
| Jan 25 snow shoveling | Preserve the activity and about three hours of work. No distance is required. |
| Run stopped early with time and distance marked `N/A` | Preserve that the run started and why it stopped. Neither duration nor distance is zero. |

## Notes and evidence

Keep general reflections at the session level, setup instructions with the exercise, and comments about a particular attempt with that set when the connection is clear. Preserve original wording and uncertainty. A comment about an awkward first rep does not describe every rep in the session.

Targets, comparisons with previous sessions, and intentions for next time remain distinct from today's results. If a note describes work already listed, attach the context to that set and avoid counting it twice.

When a note describes an additional performed set absent from the results, **propose it for confirmation**. Show the excerpt, the proposed exercise, load and result, and why it appears to be additional work. Let the user confirm, correct, or skip the proposal. Preserve the source note in every case. Only add the extra set to confirmed results with the user's approval.

For example, the Mar 16 bench note mentions a 100 kg single absent from the working sets. Offer it once as a separate set. Resolving the `82.5G` unit question does not confirm the single.

## Checks for review

| Scenario | Passing result |
| --- | --- |
| Check the minute before and at each time boundary. | 3:59 AM → Night, 4:00 AM → Morning, 11:59 AM → Morning, noon → Afternoon, 5:59 PM → Afternoon, 6:00 PM → Night. |
| Omit the start, then omit both times. | The first case uses the end time. The second returns `null` and leaves the logged date intact. |
| Inspect June 17 and Dec 15 deadlift attempts. | The June miss retains `0.99` and the December misses remain two separate attempts. None adds a successful rep. |
| Skip the Mar 16 proposed single. | The note remains searchable. The listed working sets stay intact and no 100 kg single appears in confirmed results. |
| Inspect a set rated `<5`, one at 0 RIR, and one with no assessment. | Their RPE values are `<5`, 10, and `null` respectively. |
| Edit a result in round two of a three-exercise circuit. | The other two exercises and all other rounds keep their recorded results and positions. |
