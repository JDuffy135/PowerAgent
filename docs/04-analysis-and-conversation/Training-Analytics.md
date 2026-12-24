# Training analytics

[Table of contents](../../Table-of-Contents.md) · [MVP scope](../01-product-and-user-experience/MVP-Scope.md) · Analysis and conversation · 10 of 14

On Dec 7 the lifter benched 255 lb for one rep. On Dec 15 they completed 250 lb, missed 265 lb, and recorded `N/A` at 275 lb. Across those two sessions the best completed bench was **255 lb**. The latest completed single was **250 lb**. The heaviest confirmed attempt was **265 lb**. Each answer should open the set that supports it.

## One calculation for Trends and Chat

For the same question, dates, and filters, Trends and Chat use the same [backend calculations](../03-data-entry-and-integrity/Application-Services.md#reading-records-and-evidence). The model can interpret the results and retrieve context. A search for relevant notes cannot determine a yearly best.

1. **Define the selection.** Identify the signed-in account, measure, inclusive dates, exercise or muscle, and any role, block, phase, equipment, or effort filters. Show the dates behind a named period. Use the logged date for sessions crossing midnight.
2. **Read the entire selection.** Use current saved records, including confirmed portions of partially reviewed sessions. Exclude pending changes, unresolved proposals, and deleted records. Keep accepted approximations visible. If an uncertain date could change the comparison, ask before settling it.
3. **Apply eligibility separately for each measure.** A pending date withholds the incoming session. A pending block excludes a performance from block results while leaving calendar, exercise and other independent results usable. An unresolved unit leaves confirmed reps, frequency and eligible muscle sets usable, with no weight-based result for that set. Unclassified exercises retain general volume and performance. Exclude only measures requiring the missing assignment. A timed hold can contribute seconds with no rep count. A missed single can contribute an attempt with no completed reps. Report why a record was omitted from a measure and how much usable evidence remains.
4. **Calculate once per contributing record.** Deduplicate by the appropriate ID before aggregating. A set can appear under two muscle filters, two program days, or two overlapping phases and still contribute once to a combined total.
5. **Return evidence.** Include the value, unit and load convention, comparison basis, coverage, exclusions, and links to the source records. Calculate with unrounded [canonical quantities](../03-data-entry-and-integrity/Data-Model-and-Units.md#quantities-and-units). Convert and round for display only.

If no eligible results exist, explain the gap. A verified miss has zero completed reps. An empty history provides no measured maximum. A failed read must be visible as an error. Recalculate affected periods after corrections, approvals, or deletions. Follow the [Chat refresh rules](../03-data-entry-and-integrity/Application-Services.md#evidence-changes-while-chat-is-answering) when evidence changes during analysis.

## Comparable performances

Use the [exercise identity](../02-training-records-and-their-meaning/Exercise-Library.md#exercise-identity-and-history) attached to the performed work. An alias or display-name edit preserves the history. A different machine, grip, stance, or deliberate variation with its own identity has its own results.

| Question | Comparison |
| --- | --- |
| “How did my competition deadlift progress?” | Use the exercise classified as the competition deadlift on each date. If the lifter switched from conventional to sumo, show the transition and separate results. Leave an unanswered preference pending. |
| “How did my sumo deadlift progress?” | Follow that exercise across role changes. Label periods when it was a variation or competition lift. |
| “How much work supported my bench?” | Show the competition lift, linked variations, and linked accessories separately using their links on each training date. A Larsen press cannot set a bench press record. |
| “How did my rows improve?” | Show distinct machines and grips separately. Compare reps at the same resistance or resistance at the same reps. Include relevant setup changes. |

Initial competition choices apply to historical imports unless corrected. On a dated switch use the approved roles and links for each period. A proposed match for a generic name cannot count as the preferred lift until resolved.

**Oct 9 example.** The deadlift heading lists one 405 lb set followed by four sets marked `deficit`. Once the identities are confirmed, the regular deadlift history receives 405 × 3. The deficit history receives 315 × 4, 325 × 4, and two more sets of 315 × 4. A combined view has five sets. A query for regular deadlifts alone has one.

### Equipment context and filters

Keep **one overall ranking per exercise**. A heavier successful deadlift can set the overall record whether the lifter used straps or a belt. Show equipment alongside the load, reps, date, and prior best so the lifter can interpret a change. Equipment worn during a set does not create a new exercise identity.

| Lift | Optional filters |
| --- | --- |
| Deadlift | Straps or strapless, belt or beltless |
| Squat | Belt or beltless |
| Bench press | Elbow wraps or no elbow wraps |

Default each filter to **All**, including unknown use. Apply selected filters together at the set level. An unknown value matches neither a positive nor a negative selection. Label a filtered best with its conditions and compare it with history under those same filters. Clearing filters returns the overall ranking.

The Dec 15 note in `LiftingNotes2026.txt` says all deadlift attempts used straps. The completed 455 lb single contributes to the overall and strapped results. A strapless filter excludes it. Keep the two 500 lb misses in the attempt history. The log alone cannot certify a meet result.

### What a change in resistance means

| Resistance | Useful comparison |
| --- | --- |
| Total, per hand, or per side | Compare like conventions after unit conversion. Keep the convention in the result. Never infer an equipment starting weight or double an unlabeled quantity. |
| Added load | Use one series for zero and positive added loads on the same movement, grip and execution. Compare added load and reps, with historical bodyweight as separate context when available. A pull-up with zero added load still counts as performed work. |
| Assistance | Compare reps at fixed assistance or less assistance at the same reps and setup. Keep assistance out of lifted-load records. |
| Machine level, band, or fixed resistance | Compare the same machine and setting or band. Do not infer pounds or rank colors. For fixed-resistance finger extensions, compare sets and reps without a weight. |
| Unknown | Use confirmed reps or time where applicable. Omit load-dependent results and disclose the gap. |

Keep left and right results distinguishable. A single set recorded for both sides contributes one recorded set. If the lifter recorded separate sets for each side, preserve both and label the basis when comparing counts.

## Strength and personal records

Use the [recorded outcome](../02-training-records-and-their-meaning/Workouts-and-Sets.md#results-and-attempts). A planned weight, an unrack, a skipped set, or an unexplained `N/A` establishes no attempt. A completed rep followed by a miss retains the successful work and the documented failure. An extra set mentioned only in a note requires approval.

| Measure | Definition |
| --- | --- |
| Heaviest completed load | Greatest comparable load with at least one confirmed full rep. Show the actual reps and any later miss in that set. |
| Heaviest completed single | Greatest comparable load logged for one successful single. Keep multi-rep results separate. A single may have been submaximal. |
| Most reps at a load | Highest confirmed full-rep count in one comparable set at that load. Preserve any partial component alongside it. |
| Heaviest attempt | Highest confirmed attempted load. Show the actual outcome and preserve repeated misses. |
| Period best | Best eligible result within the selected dates. Include ties and source dates. |
| Personal record (PR) | A result that strictly exceeds the prior best in the comparable saved history, including earlier dates outside the visible range. Label the first observation as a baseline and an equal best as a tie. |

When order within a date is unknown, compare the day's best with earlier dates and show tied sources. Avoid inventing a sequence of PRs. Reevaluate later records after historical backfills or corrections.

### Rep records across different rep counts

For **best load for N reps**, take the heaviest set with at least N confirmed full reps. Display its actual result. A request for an exact double selects sets of two. Keep **heaviest completed single** distinct from the one-rep threshold.

For **best estimated strength across rep counts**, rank eligible sets by estimated one-rep maximum (e1RM) within each series. Label the series and compare like estimates across dates. A lighter set can win this comparison. Label an improvement as an e1RM PR and show the performed sets behind the comparison. Only completed reps qualify a set for a rep threshold.

For example, consider these bench performances at RPE 10, each compared with a previous best of 220 × 2.

| Performed set | Best load for at least two reps | Estimated strength |
| --- | --- | --- |
| 220 lb × 2 | 220 lb baseline | 234.7 lb |
| 225 lb × 3 | 225 lb beats 220 lb and also qualifies for the three-rep record | 247.5 lb beats 234.7 lb |
| 215 lb × 4 | 220 lb remains the heavier qualifying load | 243.7 lb beats 234.7 lb |

### Estimated one-rep maximum

1. **Check the performed set.** Require a comparable total load and 2–10 confirmed full reps. Exclude warm-ups, partial or uncertain counts, sets containing a miss, and sets requiring assistance. Keep singles in the observed series at their actual load. Sets over ten reps remain available for volume and rep records.
2. **Compute the unadjusted series.** For every eligible set use `r = completed full reps`, regardless of effort information.
3. **Compute the RPE-adjusted series independently.** Only with an exact reported RPE, calculate `r = completed reps + (10 − RPE)`. Use the [recorded RPE](../02-training-records-and-their-meaning/Workouts-and-Sets.md#set-purpose-and-perceived-effort), including one converted from RIR. This adjustment affects the estimate alone. Preserve fractional values of `r`.
4. **Select the formula separately for each count.** An adjusted count above ten leaves the adjusted result blank. Keep the unadjusted result. Never substitute one series for another. Use the following [Epley and Brzycki equations](https://www.coa.org/docs/2021AnnualMeeting/ColyvasNicholas.pdf#page=6) with the app’s rep ranges.

| Reps used in the estimate | Formula | Example at 225 lb |
| --- | --- | --- |
| 2 ≤ r < 6 | Epley · `load × (1 + r ÷ 30)` | 5 reps at RPE 10 → 5 → 262.5 lb |
| 6 ≤ r ≤ 10 | Brzycki · `load × 36 ÷ (37 − r)` | 5 reps at RPE 8 → 7 → 270 lb |
| Above 10 | No result for that series | 9 reps at RPE 8 → 11 → adjusted unavailable, unadjusted 289.3 lb |

**Missing or imprecise effort.** Missing, assumed, approximate, bounded, ranged or invalid effort never supplies an adjusted estimate. Keep the qualification and the independently calculated unadjusted result. Never use a target, midpoint or assumed RPE as an exact input.

**Three independent series.** Show the best completed single (observed 1RM), best unadjusted e1RM and best RPE-adjusted e1RM separately for each session and comparison period. Keep the source set, effort, calculation count and formula for each estimate. Each series has its own gaps, ties and records. Never raise an estimate to match a performed lift. For example, 405 × 1 and 315 × 5 give a 405 lb observed single and a 367.5 lb unadjusted estimate. Explain the difference using available context.

Compare unrounded estimates. The formula switch can cause a small drop at the same load. For example, 225 lb at five effective reps yields 262.5 lb, while six yields 261.3 lb. Identify the formula change before interpreting the difference as a loss of strength.

The 225 × 5 set at RPE 8 contributes five reps to records and 1,125 lb·reps to volume. It yields 262.5 lb unadjusted and 270 lb adjusted. Count the physical set only once.

## Volume and effort

### Which sets count

Count top sets, backdowns, standard working sets, and unlabeled sets with at least one confirmed full rep toward default rep-based volume. Exclude explicit warm-ups. Treat unlabeled sets as working sets for counting while leaving the saved purpose blank. Show how many sets were unlabeled and allow filtering by purpose or effort. A missing RPE does not disqualify a set.

Sum only confirmed full reps for standard rep totals, load volume, and rep records. Preserve partial work alongside the result. Report partial-only sets and unsuccessful attempts separately. When the number of full reps is uncertain, show the logged count and qualification, and omit the uncertain count from exact totals. A known performed set can still establish that the exercise was trained.

| Evidence | Contribution |
| --- | --- |
| `8.5` reps | One counted set, eight full reps, and a reported half rep. |
| June 17 deadlift at 455 lb for `0.99` | One missed attempt with a partial. Zero completed reps and no completed-load record. |
| Dec 15 deadlifts at 500 lb for `0, 0` | Two misses. Neither adds completed volume. |
| EZ-bar curl logged as `14+4` with four forced negatives | One set of 14 regular reps. Preserve the negatives in context. |
| Four sets of 25 fixed-resistance finger extensions | Four sets, 100 reps, and no weight-based volume. |

### Load volume

For each eligible set with a compatible physical load, multiply load by full reps and sum the products. Show the unit as lb·reps or kg·reps, the load convention, and coverage. Keep added-load volume separate, exclude assistance, and leave unknown resistance out of the arithmetic. If only three of five sets have usable loads, label the subtotal **3 of 5 sets**.

**Nov 16 bench example.** The lifter changed the planned warm-up at 225 lb into the actual top set. The five sets were 225 × 1, 210 × 3, and three sets of 190 × 3. They yield **13 full reps** and **2,565 lb·reps**. Neither the intended 235 lb press nor the 275 lb unrack contributes. The paired incline Smith bench later that night has its own history.

### Muscle volume

For each muscle, count eligible sets with a primary assignment and sets with a secondary assignment in separate columns. Resolve the [assignments](../02-training-records-and-their-meaning/Exercise-Library.md#primary-and-secondary-muscle-groups) on the workout date. Show unclassified work separately. Do not sum muscle columns to compute whole-workout sets.

For example, three squat sets assigned to quads and glutes as primary and hamstrings as secondary give each of the first two muscles three primary sets and hamstrings three secondary sets. The workout still contains three squat sets. Keep the two columns independent without assigning fractional credit.

### Perceived effort

Use a reported assessment first, including a range or bound. A qualified `~8` cannot establish an exact threshold crossing. Never substitute assumed effort for an invalid assessment awaiting clarification. Keep prescribed targets separate. For an RPE ≥8 filter, `8–9` qualifies, `7–8` is uncertain, and `<5` falls below the threshold. Never apply a top-set rating to every backdown.

When the lifter supplied no assessment, resolve the exercise type on the workout date.

| Exercise type | Treatment of an unrated set |
| --- | --- |
| Competition lift or variation | Effort stays unknown. |
| Accessory, general hypertrophy, general strength, or movement health | Use **Assumed RPE 8+** for effort analysis. |
| Unresolved type | Leave effort unknown until the type is established. |

Count assumed sets in the RPE ≥8 view and distinguish them from reported sets. The assumption alone cannot establish RPE 9 or 10. Keep the source field blank. A recorded RPE 7 overrides the assumption. Recalculate affected results after an RPE correction or dated role change. The default volume view still excludes warm-ups.

## Frequency, time, and distance

Use distinct logged training dates as the default frequency measure. Also show distinct sessions. An exercise date requires evidence of performance, including a documented attempt or timed effort. Show attempt-only dates separately. A skipped exercise or unknown result alone supplies no exposure.

For periods of unequal length, show totals and a weekly rate of `7 × count ÷ elapsed calendar days` using both endpoints. Apply the same denominator to sets per week. Label incomplete coverage and show the underlying counts. An unlogged date gives no evidence of rest. Keep program-week views separate from calendar rates.

| Example | Counts |
| --- | --- |
| Dec 18 ride and unprogrammed upper session after shared-date confirmation | Two sessions on one training date. A lifting-only filter retains one session. |
| Dec 5 merged days 4 and 5 | One workout on one date covering two program days. |
| May 11 and 12, same block, week, and day | Two dates and sessions, one program day. |
| Nov 16 Smith bench and pull-ups | Three rounds, three sets per exercise, six sets total. |

For timed strength efforts, compare duration at the same load and setup. Report longest effort and total recorded time separately. For cardio, keep activities distinct. Sum duration and known distance with separate coverage. Compute pace from total time divided by total distance using only matched efforts with valid time and positive distance. Keep approximate values visible.

The two rides originally labeled July 19 total **1:02:30** across a period that includes both corrected dates. Attribute each duration to its confirmed date. Neither supplies distance, so pace is unavailable. The Nov 11 mixed session supplies separate running and cycling distances and times. A combined duration must never become the running time.

## Comparing periods and progress

Use [block membership and phase dates](../02-training-records-and-their-meaning/Training-Blocks-and-Phases.md#comparing-periods) according to the question. Show goals, inclusive dates, elapsed days, actual training dates, and gaps. Use today as the cutoff for ongoing blocks. Display a scheduled end separately if supplied and keep open ends blank. Label overlapping dates when comparing phases.

For a rolling 12-month squat, bench, and deadlift summary, compare the heaviest completed singles in the first and final 28 calendar days for each lift. Apply the same equipment filters to both windows. By default include all equipment and highlight differences between the winning sets. Also show the best across the whole interval and the latest result. A missing endpoint leaves the change unavailable. Show the nearest available observation with its date separately. When singles are sparse, show comparable multi-rep performances and e1RM in their own series.

For example, suppose the opening bench best was 225 lb, a midyear peak was 255 lb, the closing best was 250 lb, and the latest single was 240 lb. The headline change would be **+25 lb**. The peak and latest single explain why neither a 30 lb gain nor a 15 lb gain answers that particular comparison.

Compare the same measure and exercise under the same filters. Calculate change as `later − earlier` and percentage change as `100 × change ÷ earlier` only for a meaningful positive baseline. Avoid a combined strength change when the lifter switched styles or comparable endpoints are absent. Use selected period totals, weekly rates, and comparable performances for blocks and phases of other lengths.

### Body and nutrition context

Use [dated body records](../02-training-records-and-their-meaning/Profile-and-Body-Tracking.md#trends-and-comparisons) within the interval, including for block comparisons. Show recorded dates and coverage.

- **Bodyweight.** Show individual weigh-ins, flag defaulted dates, and use actual dates when describing change. The June 19–July 17 mini cut has a July monthly reading of 147.2 lb if confirmed. That reading alone cannot establish the change across the phase. Never fill gaps with current Profile weight or workout notes.
- **Circumference.** Match site, side, and flexed or relaxed state. Preserve approximation and missing context. The two shared arm readings on Jan 14 and Mar 27 differ by 0.875 in. They do not establish how much muscle the lifter gained.
- **Nutrition.** For each metric, divide its total by the number of dates with a value. Show the denominator and how many calorie values were estimated. An explicit zero contributes to the average. A missing value does not.

### Investigating a plateau or carryover

Start with the premise. Compare repeated like performances and look for counterexamples such as more reps at the same weight, changes in RPE, or a missed test after a better single. Sparse testing, a new variation, and a change in goals can leave a plateau unproven.

For a question about accessory carryover, recover the original hypothesis and decision. Verify when the lifter actually changed the exercise, frequency, or volume. Compare the linked competition lift before and after, including its own training, relevant body and nutrition records, and competing explanations in the notes. State what changed, what stayed uncertain, and which records support each claim. An intended link is evidence of the lifter’s goal. Timing alone cannot establish causation.

For example, from Nov 20 through Dec 5, 405 lb mixed-grip holds lasted **10, 7, and 4 seconds** on Nov 20, Nov 27, and Dec 5. The first note describes stopping with time left. On Dec 5 the lifter also held the 365 lb backdowns beforehand. The recorded hold duration fell. Those conditions limit what the series establishes about grip strength.

Offer incremental suggestions only when asked. Separate a suggestion from a user decision and later evidence of follow-through. When a comparison changes, [flag affected conclusions](Search-and-Memory.md#when-supporting-evidence-changes) and require confirmation before replacing them. Importing records never triggers performance advice.

## Checks for review

| Scenario | Passing result |
| --- | --- |
| Compare Dec 1, 8 and 15 squat sessions. | The 390 lb Dec 1 single wins. The 405 lb partial and later miss do not count. Dec 15 supplies the latest completed single at 375 lb. |
| Compare Dec 7 and Dec 15 bench results. | 255 lb is the period best. The 265 lb miss and 275 lb unknown cannot replace it. A personal-record claim requires earlier history. |
| Inspect Oct 9 deadlifts. | One regular set and four deficit sets remain distinct. Changing the display unit preserves the set counts and order of results. |
| Filter the Nov 16 workout to bench press. | Five sets, 13 full reps, and 2,565 lb·reps. The Smith bench and unrack contribute nothing to that exercise. |
| Approve the Mar 16 extra single after saving the listed sets. | The 100 kg single enters the accepted results once. Reopening the same analysis uses the new evidence. |
| Compare a 14-day period with six training dates to a 28-day period with twelve. | Both report three training dates per week. Total dates and any missing coverage remain visible. |
| Compare an annual chart with Chat for the same lifter and filters. | Both use the entire interval and agree on contributors, exclusions, and bests. A missing opening window produces no invented baseline. |
| Filter a 455 lb strapped deadlift, a 445 lb strapless lift, and a 450 lb lift with unknown strap use. | Overall best is 455 lb. Strapless best is 445 lb. The unknown entry only participates when strap use is unrestricted. |
| Compare 220 × 2 and 215 × 4 at RPE 10. | The heavier qualifying double stays at 220 lb. The estimated best rises from 234.7 to 243.7 lb. |
| Log 225 × 5 at RPE 8. | Epley yields 262.5 lb unadjusted. Brzycki uses seven reps and returns 270 lb adjusted. Five reps qualify for records and volume. |
| Compare 9 reps at RPE 9, 9 reps at RPE 8, and 11 reps at RPE 10. | The first two produce unadjusted estimates. Only the first produces an adjusted estimate. All three retain their completed reps. |
| Compare unrated squats classified as a competition lift with unrated accessory leg curls. | Only curls receive assumed RPE 8+. Entering RPE 7 removes those curls from the ≥8 filter and leaves their volume intact. |
| Record 100 lb × 8.5 on an exercise with two primary muscles and one secondary muscle. | Eight full reps and 800 lb·reps. Each primary column gets one set, the secondary column gets one, and the workout gains one set. |
