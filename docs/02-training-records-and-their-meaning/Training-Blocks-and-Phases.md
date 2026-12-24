# Training blocks and phases

[Table of contents](../../Table-of-Contents.md) · [MVP scope](../01-product-and-user-experience/MVP-Scope.md) · Training records and their meaning · 5 of 14

Block membership, program position, and calendar dates answer different questions. A bike ride can belong to a block without being a numbered program day. An explicitly unprogrammed workout can fall inside the same dates and remain outside the block. The examples use `LiftingNotes2026.txt`.

## Two ways to look at training

| Question | How to select the records |
| --- | --- |
| “Which workouts did I do as part of Block 1?” | Use the workouts assigned to that block, including any merged program days. |
| “What else did I do while Block 1 was running?” | Use the block's date range and identify which sessions were outside its program. |
| “How did my training and bodyweight change during the mini cut?” | Use the phase dates across workout and body records, regardless of block membership. |

A **training block** organizes workouts around a training goal. A **phase** is a named period the lifter wants to examine. A workout can belong to at most one block. Including the workout in a phase comparison never changes its block assignment.

## Creating and identifying a block

Open **Manage blocks** from the [workout form](../01-product-and-user-experience/User-Experience.md#enter-one-record). Each block has a generated `block_id`, a required name, a required start date and an optional end date. An optional free-text **goal** describes the intended outcome. Keep it separate from optional notes about the training context. Show the goal in comparisons when available and leave it blank when unknown.

A name can repeat. Show dates next to names in pickers, comparisons, and answers so the lifter can distinguish two blocks called “Strength block 1.” Renaming a block preserves its assigned workouts.

Only blocks that have started are in scope. The start date can be today or earlier. A supplied end date may be in the future and cannot precede the start date. Both endpoints are inclusive. A blank end date stays open until the lifter sets it.

- **Ongoing** applies from the start date through the supplied end date or indefinitely while it is blank. Use today as the cutoff for elapsed results.
- **Completed** applies only after a supplied end date has passed.

For example, a block ending July 18 remains ongoing on July 18 and becomes completed on July 19, even if the final workout occurred earlier. A rest day inside the range does not end the block. No planned workouts, future blocks, or separately managed week records are required.

### Blocks discovered during import

When a workout references a block the app cannot match, **propose it for confirmation**. Show the name, earliest and latest associated workout dates, and the source entries supporting those dates. Treat this span as observed coverage. The latest session alone cannot establish an end date. Offer **Still ongoing**. Whenever a past boundary is uncertain, let the user confirm it or defer the assignment before applying defaults to other sessions. The first visible Block 1 entry on June 27 says `w1d3 kinda`, so the first logged workout may be several days into the block.

Let the lifter adjust the name, dates, goal, and notes, match an existing block, or decline creation. Only create a new block after confirmation. Keep the source text available if the match remains unresolved. Review a proposed block once for the associated entries, with separate review for any conflicting assignments.

On a subsequent upload, match a compatible open block using its identity, labels and dates. A later workout extends observed coverage without creating another block or changing its end. A repeated name alone cannot establish continuity. If a new block appears, offer to close the earlier one, showing a proposed last date and any displaced sessions. Allow a different date, continued overlap, or deferral. Never infer closure from silence or a new heading. Review overlaps before assigning ambiguous sessions. Apply approved boundary changes only with the corresponding save.

A heading such as `hypertrophy phase w1d1` can describe a program despite the word “phase.” The sequence starting Dec 27, 2025 includes numbered weeks and days. Use those labels as evidence when proposing a block. The independent phases below use dates alone.

## Assigning a workout

Every workout has a **description** field. Use it for the session label in the header, separately from the block name, date, times, and longer notes. Retain qualifiers such as “kinda” or “CONTINUED” and preserve the complete source heading for inspection.

| Field | Meaning |
| --- | --- |
| `description` | Short label such as `w2d3`, `MAX OUT DAY`, `CARDIO`, or `unprogrammed forearm circuit`. Retain it even when the workout has no block. |
| `block_id` | Reference to one block, or `null` for an unassigned workout. Names below stand for the corresponding generated IDs. |
| `week` | Optional program week within the assigned block. |
| `day` | Optional program day within that week. Preserve every day number when one session covers several days. |

**A block assignment is valid without a week or day.** A workout can also have a known week and an unknown day. Unassigned workouts always have null week and day values. A missing program label alone does not require review.

The Mar 2 label `offseasn w10d1` precedes Mar 3 `hypertrophy phase w10d2`. Show the conflicting label alongside the neighboring weeks. Ask whether it continues the same program before proposing another block or closing one. Keep the original label even after confirmation. A narrative marker such as “end of peak 1” is evidence for a boundary proposal only.

### Choosing a block

Resolve [shared workout dates](../03-data-entry-and-integrity/Entry-Import-and-Review.md#review-shared-workout-dates-first) before using dates to suggest a block or its boundaries. Recompute the proposal after each correction. With a confirmed date and unresolved block, save usable calendar history with no active membership, week or day. Retain the pending choice separately from an explicit **Unassigned** decision. Later approval rechecks overlaps and program labels.

1. Honor an explicit “unprogrammed” label or **Unassigned** choice. Keep all three assignment fields null, even if a block covers the date.
2. Respect an explicit block selection. For an imported name, use the name and dates to identify the intended block. If they conflict or the name is ambiguous, show the candidates for review.
3. Otherwise use the [logged workout date](Workouts-and-Sets.md#what-counts-as-one-workout), including for cardio. Default to the one block covering that date. With no matching block, leave the workout unassigned. With multiple matches, request a choice for that workout.
4. Retain the saved assignment. Reopening a session, importing later records, or changing the order of entries in a file does not cause a new assignment.

When an [approximate workout date](../03-data-entry-and-integrity/Entry-Import-and-Review.md#approximate-dates) could fall on either side of a block boundary, ask for clarification before treating the assignment as settled. Accepting the approximate date alone does not settle that choice.

| Workout heading or situation | Description | Block | Week | Day |
| --- | --- | --- | --- | --- |
| `block 6 w2d3 @…` | `w2d3` | Block 6 | 2 | 3 |
| June 17 · `peaking block MAX OUT DAY` | `MAX OUT DAY` | Peaking block | `null` | `null` |
| Dec 13 · `block 6 SBD_practice_day` | `SBD_practice_day` | Block 6 | `null` | `null` |
| June 15 · `CARDIO` within the peaking block | `CARDIO` | Peaking block | `null` | `null` |
| `CARDIO` outside all blocks | `CARDIO` | `null` | `null` | `null` |
| `unprogrammed cardio` within a block's dates | `unprogrammed cardio` | `null` | `null` | `null` |
| Dec 5 · `block 6 w3d4-5` | `w3d4-5` | Block 6 | 3 | 4 and 5 |

### Program labels and suggestions

Read explicit week and day values from the header when clear. Program day numbers are independent of weekdays. After confirming their shared date, the June 15 bike ride and lifting session can belong to the same block while only the lifting session has `w3d5`. Do not copy those values to the bike ride.

For a one-off session such as `MAX OUT DAY`, the model may suggest a week and, if supported, a day using the most recent preceding workout in the same block. Use workout chronology, even when a file lists newer entries first. Show the source workout and reasoning. The lifter can accept the week alone, accept both, correct the suggestion, or leave the values blank. Unconfirmed suggestions do not populate the fields or replace the description.

For example, the June 15 `w3d5` entry provides context for June 17. It cannot establish that the max-out was day 6. If chronology or labels conflict, explain the uncertainty. The Dec 8 `w4d2` and Dec 10 `w6d3` entries warrant review before assuming a correction. Preserve both source labels.

### Merged and continued days

| Case | Workout history | Program view |
| --- | --- | --- |
| Dec 5 · `w3d4-5` | One session containing all of its sets in order. | Week 3, days 4 and 5. Either day finds the workout. A combined view returns it once. |
| May 11 · `w3d1` and May 12 · `w3d1 CONTINUED` in Strength Block 2 | Two separate workouts with their own dates, descriptions, sets, and notes. | One distinct program day containing both sessions. Show each set once. |

A block, week, and day combination can recur across workouts. It cannot identify a duplicate by itself. A workout with no numbered day remains visible in its block's history without increasing the count of distinct numbered days.

## Editing boundaries and resolving overlaps

**Correcting a workout date.** If the new date falls outside the assigned block, ask the lifter to keep and expand the original block, choose another block, or leave the workout unassigned. Show the affected dates and any overlaps before saving. For a different block, review the week and day labels with the lifter. Unassigning clears both. Keep explicitly unprogrammed sessions unassigned. Save the date, membership, and any approved boundary changes together. Cancellation preserves all three.

- **Explicit assignment outside the range.** Preview the change before saving. Automatically extend only the boundary needed to include that workout. Assigning a June 27 workout to a block dated June 29–July 18 moves its start to June 27 and leaves the end unchanged.
- **Widening a range.** Keep existing assignments and explicit exceptions intact. Moving the start earlier on an open block leaves the end blank. A newly covered date alone does not move a saved workout.
- **Shortening a range.** Closing an open block also follows this rule. Preview the workouts that would fall outside it. Before saving, let the lifter reassign each affected workout, leave it unassigned, or revise the dates. Unassigning clears week and day but preserves the description, notes, and results.
- **Overlapping ranges.** Permit overlap after review, including overlap caused by automatic expansion. Show the affected dates and block names. Resolve ambiguous assignments one workout at a time. A previously confirmed assignment remains attached to its chosen block.

## Independent phases

From the [Trends phase picker](../01-product-and-user-experience/User-Experience.md#explore-the-record), give a period a name and start date. The end date and notes are optional. Include both endpoints when an end date is supplied. An ongoing phase with no end date covers the start date through today and remains open until the lifter supplies an end date.

Phases may overlap each other and cross block boundaries. A session within two phases appears in each phase's view without duplicating the underlying record. Use the dates to find relevant workouts, weigh-ins, nutrition entries, and measurements. Neither creating nor editing a phase assigns workouts to a block, changes program labels, or moves the source records.

The log describes a **mini cut from June 19 through July 17**. The following records illustrate how a date-based comparison differs from a block summary.

| Date | Record | Included in the mini cut? |
| --- | --- | --- |
| June 17 | Peaking block max-out day | No. It precedes the phase. |
| June 20 | Unprogrammed lifting | Yes. It stays unassigned. |
| June 27 | Block 1, week 1, day 3, qualified as “kinda” | Yes. Keep the original program context. |
| July 17 | Block 1, week 4, day 4 | Yes. The final day is included. |
| July 18 | Block 1, week 4, day 5 | No. It still belongs to Block 1. |

The mini cut dates appear in bodyweight notes. They illustrate a phase the user can define. A Workouts upload still ignores the bodyweight preamble. A reference to a named period in the file does not authorize creating records of another upload type.

## Comparing periods

In Chat, [“last few blocks”](../04-analysis-and-conversation/Assistant-Workflows.md#recent-blocks) means three blocks including the ongoing one. Halfway through Block 6, compare Blocks 4–6. “Last three completed blocks” selects Blocks 3–5 instead. With no ongoing block, use the three most recently completed blocks. Clarify overlapping current blocks when the choice affects the result.

Show whether the comparison uses assigned workouts or all records in a calendar interval. Include the period names, dates, ongoing or completed status for blocks, and any gaps in the data. When comparing an ongoing block with a completed one, distinguish the elapsed portion from any scheduled range. Label an open block **Ongoing through today**. Do not report future dates as missed workouts.

Use the block's dates for context such as bodyweight and nutrition. A weigh-in during a block can inform the comparison without acquiring a program day. Keep source workouts and dates accessible from results. [Training analytics](../04-analysis-and-conversation/Training-Analytics.md#comparing-periods-and-progress) compares totals and weekly rates over elapsed dates. Distinct training days, sessions, and numbered program days remain separate counts.

## Checks for review

| Scenario | Passing result |
| --- | --- |
| Import a previously unseen Block 1 starting with day 3. | The importer shows observed dates for confirmation. The user can set an earlier start or match an existing block without creating a duplicate. |
| Save the June 17 max-out without accepting any suggested program labels. | It appears in the peaking block as `MAX OUT DAY` with null week and day. Accepting just a week later leaves the day null. |
| Log cardio and explicitly unprogrammed cardio inside one block and confirm the shared date. | Only the first workout defaults to the block. Neither inherits a lifting session's program labels. |
| Shorten a block to exclude one workout, then cancel. | Both the original dates and the workout's assignment remain intact. |
| Expand a block into another block's range. | The overlap is visible for review. A new workout in the overlap requires an explicit choice and can belong to at most one block. |
| Import part of Block 6, confirm it as open, then import later sessions and the start of another block. | Later Block 6 entries reuse the same ID. The next block can trigger a closure proposal. Cancellation keeps the original block open and previous assignments intact. |
| Compare a closed phase and an overlapping ongoing phase. | Each view shows its dates and matching records. The ongoing view ends at today without writing a permanent end date. Block membership remains unchanged. |
