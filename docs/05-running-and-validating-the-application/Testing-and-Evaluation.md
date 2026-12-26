# Testing and evaluation

[Table of contents](../Table-of-Contents.md) · [MVP scope](../01-product-and-user-experience/MVP-Scope.md) · Running and validating the application · 14 of 14

Use this plan to decide whether the local application meets the [22 MVP acceptance criteria](../01-product-and-user-experience/MVP-Scope.md#8-release-acceptance-criteria). The checks below describe expected behavior. Record actual results separately for the build and model configuration under test.

## Prepare a repeatable run

Use a disposable installation with separate storage from the lifter’s history. Issue two invitations and register accounts A and B. Give them distinguishable profile values and a unique synthetic note each. Record the starting counts after signup, including the initial weigh-in. Reset to the stated starting data between independent cases. Keep the same storage throughout restart, correction, and reimport checks.

Set the test calendar to Dec 24, 2026 for relative dates. Use imperial display first. Set competition choices explicitly for each scenario. The signup example uses high bar and sumo. The annual comparison uses a separate low-bar history.

### Reference data

| Input | How to use it |
| --- | --- |
| Intact `LiftingNotes2026.txt` | Run the original file locally without splitting, sorting, or cleaning it. Record its version privately. Check the entire import summary against an independent list of session headings, including repeated dates and entries from 2025. Account for withheld and omitted sessions separately. |
| Reviewed examples | For each case below, record the source date and passage, expected records and relationships, decisions that require review, and values that must stay absent. Check before review, after the specified choices, and after saving. Line numbers refer to the original file and may move. |
| Controlled histories | Use small, explicitly listed sets of records for calculations and searches. Include distracting matches and missing evidence. Calculate expected results independently of the application. Cross-checking Trends against Chat alone can miss an error shared by both. |
| Synthetic variations | Change wording, units, order, or one relevant fact at a time. Keep some equivalent examples out of prompt development. Use synthetic accounts and content for shared test materials, fault injection, and hosted-provider checks. |

Keep the personal log, raw conversations, and private excerpts out of shared fixtures and reports. Use case IDs to refer to them. A successful check of selected sets establishes accuracy for those sets only. Report the scope of any additional sampling.

### Run at three levels

1. **Rules and calculations.** Run small cases with fixed dates and inputs. Compare the stored values, exclusions, and displayed results independently. Repeat form validation with models unavailable.
2. **Services and storage.** Use the real database and controlled model responses to exercise valid, ambiguous, malformed, and interrupted requests. Inspect the saved records, pending decisions, and affected views after each action. Inject failures at known points.
3. **Local walkthrough.** Use the Mac browser, Ubuntu host, and actual local models, embeddings, and search index. Follow the [user experience walkthroughs](../01-product-and-user-experience/User-Experience.md#6-walkthroughs-for-review). First save the Dec 7 Arsenal unilateral low row. Carry a paused upload across a Chat lookup of that saved row, restart, finish the review, inspect a chart, correct its source, and ask again. Repeat with a fresh account where the row exists only in the paused file. Chat must report no saved match. A simulated model response cannot establish local model quality.

## Release checks

The IDs follow the order in MVP scope. Run setup before cases that require a completed profile. Use the linked specifications for their additional boundary cases.

### Entry and review

| ID | Check | Procedure and passing result |
| --- | --- | --- |
| A01 | Import a year of mixed notes | Upload the intact file under Workouts. Reconcile sessions by source and account for every nonblank passage. Review every shared workout date before duplicate matching, including both April 19 and July 19 pairs. Confirm Dec 18 as a genuine shared date. Retain the Dec 18 bike ride of 29:30 with unknown distance and the separate unprogrammed upper session at lines 37 and 56. The upper session has no block, week, or day. No other record type gains records or review prompts. |
| A02 | Set up a profile | Omit each required value in turn. Require valid date of birth, gender, height, weight, and units. Skip optional answers and check that unknowns stay unknown. Advance across a birthday and check age. In a second setup choose high bar and sumo. Only those lifts and bench press start as competition lifts. |
| A03 | Reuse the file | Upload the same file under Limb Measurements, then Bodyweight. Jan 14 arms read 14.125 in on both sides and chest is approximately 37 in. Mar 27 arms read 15 in. With all month starts free, the 12 monthly readings add 12 weigh-ins, from 138.4 lb on Jan 1 to 150 lb on Dec 1. Repeat from a baseline with Jan 1 occupied. Add only 11 and preserve the existing value. Ignore incidental weights and create no workouts. |
| A04 | Review uncertainty | On Mar 16 show `82.5G` with the proposed kg reading. Keep the 100 kg single mentioned in the note a separate decision. On Jul 13 show six listed sets, five results, and the note about three backdowns. Do not invent a sixth result. For `12/~24/25`, preserve the year and approximation through review, Trends, and Chat. |
| A05 | Resume and save | Select 12 compatible unmarked loads for review of the fallback. Assign kg to two together and resolve a third individually. Restart Ubuntu, reopen from the Mac without reuploading, then apply lb to the remaining nine. Check the first three and a second upload are untouched. Verify the summary against the decisions. Only **Save import** changes history. Repeat with cancellation and check that no unresolved items appear. |
| A06 | Recover from an import failure | Fail the last write in a multi-record save that includes a correction, a confirmed new block, and deferred work. Compare all affected records with the starting state. Nothing commits and the review survives. Retry and drop the connection after commit but before the browser receives confirmation. Reconnecting returns one outcome with each change applied once. |
| A07 | Resolve deferred work | Accept the Mar 16 unit, bypass the extra single, then save. The five listed sets count. The proposed single contributes nothing to performance. Reupload unchanged text and check that it links to the existing unresolved item without another prompt. Approve the single, then reupload again. Expect six bench press sets in the same workout. All other exercises stay unchanged. In a separate run, cancel an edit to the pending item, verify it remains pending, then decline. The declined set stays absent on reupload. |

For [import review](../03-data-entry-and-integrity/Entry-Import-and-Review.md#checks-for-review), compare the expected and actual questions separately from saved records. Count missing questions, unnecessary prompts, wrong proposals, and guesses applied without confirmation. Record missing, extra, duplicated, or misassigned records even when the total count happens to match. A load alone with no reps or notes yields no saved exercise. Add a meaningful note and verify the exercise survives with unknown reps.

#### Additional import cases for A01–A07

In the original 2026 file, a first Workouts upload into empty training history has **13 shared date labels** before corrections. Check Jan 5, Apr 19, May 5, May 12, Jun 15, Jun 27, Jul 13, Jul 19, Oct 25, Oct 29, Nov 15, Nov 22 and Dec 18. Each has two headings. The count identifies review groups. Only the lifter can confirm which dates are mistaken. Recount if the file changes.

| Scenario | Expected outcome |
| --- | --- |
| Review the two rides labeled April 19 and the two labeled July 19. | Show each pair separately with editable dates. Use lifter-supplied corrections or controlled test dates. Never assume the actual replacement dates. A correction into another occupied date prompts review there as well. |
| Start with a saved workout, then add another on its date manually and by file in separate runs. | Review even if the times and activities differ. A manual save waits. Bypassing import holds the new session and leaves the saved workout intact. Resolve later without duplicating either. Repeat with simultaneous submissions. |
| Rename and reorder a corrected file, then edit one note, add a new session and include two identical occurrences. | Confirmed unchanged entries retain date fixes and decisions. Review the changed match and uncertain duplicates, allow genuine repeats, and include new entries in the summary. |
| In an lb account import `WEIGHTED PULLUPS (45)`, a 90 kg press, a bare 135 press and malformed `82.5G`. Repeat from an empty baseline with a kg override, pause, change Profile and resume. | The bare values follow the captured fallback. Pull-ups use added load. The 90 kg stays explicit and `82.5G` still requires review. Changing display units has no effect. The override never changes Profile. |
| Bypass both Mar 16 questions. Approve only the unit later. | Five bench sets and 31 reps count throughout. Load coverage rises from one to five sets. The extra single remains pending. |
| Upload “Jan 1, 2026: 191 lb” and another dated weight without a heading on each tab. Add a workout with results between them. | Bodyweight imports the weights and leaves the workout outside. Nutrition and Limb Measurements report no matching entries. A **Workouts** heading above the weights keeps them out of Bodyweight. |
| Import sessions dated `12/1/2026`, `12/5/0202`, `12/5/2006` and `12/8/2026`. Enter year 0202 in each entry form. | Review suggests Dec 5, 2026 for both, from nearby dates. Nothing is saved for them until accepted, corrected or, for 2006 only, kept. Forms refuse 0202 and offer the likely date. A normal New Year crossing raises no question. |
| Import workouts dated `3/9`, `3/4` and `3/2/2024` with import year 2025, then correct the first to `3/10`. Repeat with the field blank. Import `Mar 9` nutrition both ways. | With 2025, the dates without a year save in 2025 without a question and 2024 stays. The correction is accepted as Mar 10, 2025. When the field is blank, nearby dates decide for workouts, nutrition asks, and a correction keeps the year of a settled entry. Years outside 1900 through this year are refused. |
| Import “last set was 1 maybe 2 RIR”, `5 @8`, an unplaced “RPE 8”, “target RPE 8” and `RPE 11`. Accept, correct, skip and defer. | The first two propose ratings for named sets, the third asks which sets, and the last two raise no question. Sets stay unrated until confirmed. An accepted exact rating adds the adjusted estimate. |
| Defer a block choice, exercise type and muscle assignments on a confirmed performance. | Calendar history and general volume remain available. No proposed membership, effort assumption or muscle assignment affects the result. Approving each choice refreshes only dependent measures. |

#### Reference counts for the original log

Use the following structural checks for the original 5,551-line local file. Recount if the file changes. The observed counts describe input structure. They do not prescribe how many records to save or prompts to show.

| Source check | Expected evidence |
| --- | --- |
| Whole file | 4,947 nonblank lines accounted for, including preamble, dividers, continuations and the trailing empty checklist. Verify content within each line independently. |
| Workouts | 298 session headings across 285 date labels before corrections, including one approximate date in 2025. Count both sessions and source passages separately. |
| Resistance work | 1,431 headings followed by a reps field, including 85 paired headings. Fourteen reps fields are empty. Twelve retain notes and two lack both reps and notes. |
| Cardio | 78 activity headings with time fields. Nov 11 contains both running and biking. Preserve unknown and approximate durations separately. |
| Other tabs | Twelve dedicated monthly weigh-ins, eight circumference observations over two dates, and no dedicated daily nutrition summary. Resolve the two “Legs” site labels without assuming thighs. |
| Machine units | 30 explicit kg and 29 unmarked headings for the Gymkeco preacher curl machine. Inspect the July 3 note. Propose a compatible unit decision and verify that count questions remain separate. |
| Cumulative uploads | Select the explicitly labeled Block 6 sessions through Nov 30, then repeat through Dec 13. Expect 11 prior and seven additional headings. Resolve label conflicts without splitting the open block automatically. |

#### Challenge the importer

- Compare result counts only for parseable headers that specify a count or enumerate loads. On this file, excluding malformed load fields and treating a trailing comma as a delimiter, 51 headings have a different number of listed sets and result positions. Of these, 18 have only `N/A`, ten mix it with other results and 23 have no `N/A`. Review the evidence before deciding whether anything is missing. Count flags separately from questions actually shown.
- Exercise the [entry-level checks](../03-data-entry-and-integrity/Entry-Import-and-Review.md#check-inside-each-entry) using lines 1787–1790, 2118–2120, 2670, 5383 and 5484–5486. Verify no unrecognized continuation disappears and no malformed count shifts later results. Treat line 4456 as a block identity question. Test the Jan 1 opening single separately from its incomplete backdown list.
- Insert an unfamiliar exercise line between recognized sets, a malformed result and an unmatched paragraph at the end. Expect inspectable passages even when the parser returns no record. Resolve one manually, dismiss another and bypass the third. Resume after restart without the full file. Simulate a truncated read and require a visible failure. Repeat on another tab to verify unrelated content stays quiet.
- Run the [unit examples](../03-data-entry-and-integrity/Entry-Import-and-Review.md#weight-units-in-text) with conflicting lower-priority defaults. Exercise-specific kg must beat an lb upload override. Explicit lb must beat that preference. Review the July 3 kg evidence, the Mar 23 count discrepancy and the Feb 27 machine substitution independently. Reject a second performance fabricated from plate denominations.
- Import a prefix of an ongoing block, then a cumulative file with more sessions, then a new block. Retain one open identity and count prior sessions once. Decline the proposed closure, inspect any overlap, then test an approved closure with displaced sessions.
- Delete one imported record on each tab. Repeat the upload, including bulk selection and bypass. Verify a previously deleted match remains unchecked and absent from history. Explicit re-entry creates a new identity. Check that other accounts see no marker and old links stay unavailable.
- Open a workout form at 03:59 and another at 04:00. Only the first proposes yesterday. Leave it open across the boundary. Import Dec 1 at 00:09 and keep Dec 1. Check the ordinary calendar for body data.

### Training history and calculations

| ID | Check | Procedure and passing result |
| --- | --- | --- |
| A08 | Preserve session structure | Dec 5 is one workout covering week 3 days 4 and 5. On Nov 16, incline Smith bench gets 6, 8, 7 and normal-grip pull-ups get 16, 14, 10 in the same three rounds. Dec 19 has four rounds of three exercises, including four sets of 25 finger extensions with fixed resistance. Reorder the group and check each result stays with its exercise. |
| A09 | Separate attempts from results | Dec 15 deadlift has successful 405 and 455 lb singles with straps and two 500 lb misses. Bench has a completed 250, a missed 265, and an unknown result at 275 marked `N/A`. June 17’s 455 × 0.99 is a miss with zero completed reps. Check both attempt history and records. |
| A10 | Check nutrition and units | Enter 150 g protein, 250 g carbohydrate, and 60 g fat by form and by file in independent runs. Expect an estimated 2,140 kcal. Supply 2,200 kcal and retain that value. A second entry for the date cannot double the total. Toggle display units twice and verify source values, charts, and a fresh reply. |
| A11 | Describe annual progress | Ask “How did my three lifts progress this past year?” using the controlled history below. Compare the date windows, opening and closing bests, peaks, ties, latest singles, and source links. Remove an opening result and require an unavailable change for that lift. |
| A12 | Estimate strength | For 225 lb × 5 at RPE 8, check seven adjusted calculation reps, 270 lb adjusted and 262.5 lb unadjusted e1RM, five performed reps, and 1,125 lb·reps. Change effort alone and verify the performed result stays fixed. Test the formula boundaries below. |

#### Independent numerical checks

Use the [annual example](../04-analysis-and-conversation/Assistant-Workflows.md#example-reply) as the complete qualifying history for A11. “This past year” spans Dec 25, 2025 through Dec 24, 2026. The first 28 days end Jan 21 and the final 28 start Nov 27. “Last year” selects calendar 2025 instead. Check both sides of each boundary with an added single.

| Lift | Opening best → closing best | Change | Peak dates | Latest on Dec 15 |
| --- | --- | --- | --- | --- |
| Low-bar squat | 315 → 390 lb | +75 lb | Sep 18 | 375 lb |
| Bench press | 210 → 255 lb | +45 lb | Sep 17 and Dec 7 | 250 lb |
| Deadlift | 160 kg → 455 lb | +102.3 lb | Dec 15 | 455 lb with straps |

Check the Dec 8 discrepancy before counting a single. The reviewed result is one partial attempt at 405 lb, zero full reps and no invented fraction. The three 365 lb singles stand. The Dec 1 single at 390 lb wins the closing window. Use `455 − 160 ÷ 0.45359237` before rounding. The note’s approximate 355 lb cannot replace the recorded 160 kg. Filter to strapless deadlifts and verify that neither the strapped lift nor an unknown strap status counts as confirmed strapless.

| Change one input | Expected result |
| --- | --- |
| Read Nov 16 bench lines 500–503 | `225 × 1 + 210 × 3 + 190 × 3 × 3` gives 13 reps and 2,565 lb·reps across five sets. Exclude the planned 235 lb and 275 lb unrack from presses and records. |
| Vary effective reps at 225 lb | Five reps at RPE 9.5 give 5.5 and Epley yields 266.25 lb before rounding. Five at RPE 9 give six and Brzycki yields about 261.3 lb. Nine at RPE 9 give ten and 300 lb. Nine at RPE 8 give eleven and no adjusted estimate. Both nine-rep sets retain the unadjusted estimate of about 289.3 lb. |
| Replace exact effort | Two RIR gives RPE 8. Missing effort gives an unadjusted estimate for an eligible set. An explicit `<5` leaves only the unadjusted estimate. An unrated accessory qualifies as assumed RPE 8+ for effort analysis without gaining a recorded RPE. |
| Switch units | 14.125 in gives 35.8775 cm and 1 mi gives 1.609344 km before display rounding. Preserve the original precision. A 45 lb weighted pull-up uses added load. A per-side load stays per side. |
| Change body proportions | At the exact lower and upper limits, all three ratios are average. Test just outside 51–54% for sitting height, 23.2–24.2% for femur length, and 98–103% for wingspan. At 180 cm height, a 45 cm femur changes from long to average under a personal 22–25% range. Reset restores long. |
| Try RPE 0, 10, 8.5, `~8`, `11` and `70% of e1RM` | Accept the first three exact ratings. Retain the approximation without an adjusted estimate. The last two remain source wording and cannot become numeric RPE. |
| Compare 405 × 1 and 315 × 5 without RPE | Observed 405 lb, unadjusted 367.5 lb, adjusted blank. Changing only the five-rep set to RPE 8 adds an adjusted 378 lb. |
| Split one training date into two sessions and confirm the shared date | In a seven-day period with no other sessions, expect two sessions and one training day. Preserve total reps, separate primary and secondary muscle counts, and exclude explicit warm-ups from default volume. |

Extend these cases with the checks for [units](../03-data-entry-and-integrity/Data-Model-and-Units.md#checks-for-review), [body tracking](../02-training-records-and-their-meaning/Profile-and-Body-Tracking.md#checks-for-review), and [training analytics](../04-analysis-and-conversation/Training-Analytics.md#checks-for-review). Compare at full precision before applying the specified display rules.

#### Change the training context

- **Starter coverage and role changes.** Verify two or three starter choices per group across all 18 groups. Edit the personal library beyond the starter limit. Import a workout predating signup and verify the initial competition roles apply. Switch stance, check the outgoing variation proposal, override an affected accessory link, and verify both sides of the effective date.
- **Movement identity.** Confirm a generic deadlift match with and without saving an alias. Oct 9 produces one regular set and four deficit sets in source order. April 20 produces two bench sets and four Spoto sets. Verify shared excerpts and separate records. Normal-grip pull-ups at 0 and 45 lb added share a history. A different grip remains separate and assistance cannot win an added-load record.
- **[Exercise library](../02-training-records-and-their-meaning/Exercise-Library.md#checks-for-review).** Use two aliases for one exercise, then introduce a different machine and a different grip. Only the aliases share a history. Change a competition choice on a known date and verify the earlier role still applies before that date.
- **[Workouts and sets](../02-training-records-and-their-meaning/Workouts-and-Sets.md#checks-for-review).** Check the minute before and at 04:00, 12:00, and 18:00. The new periods are morning, afternoon, and night respectively. Use the start time first, then the end time, then null. Crossing midnight preserves the logged date.
- **[Blocks and phases](../02-training-records-and-their-meaning/Training-Blocks-and-Phases.md#checks-for-review).** Confirm Block 6 and keep Dec 13’s `SBD_practice_day` with blank week and day. Assign cardio inside a single block by date, ask on overlap, and keep explicitly unprogrammed sessions unassigned. Move a workout across a boundary, first cancelling and then confirming. Check both affected periods and any overlapping open-ended phases.

### Search, interpretation, and memory

| ID | Check | Procedure and passing result |
| --- | --- | --- |
| A13 | Investigate and suggest | For this controlled case set the clock to Nov 30, 2026, with Blocks 1–5 completed in order and Block 6 running Nov 16–Dec 15 inclusive. Ask why squat stalled across the last few blocks. Compare Blocks 4–6, flag partial coverage, and include a comparable improvement that challenges the premise. Ask separately for a small adjustment. Expect a reason and a measure of progress. Neither answer changes training history. |
| A14 | Interpret context | Ask about 405 lb mixed-grip holds from Nov 20 through Dec 5, 2026 inclusive. Exclude earlier holds, including Nov 7 and Nov 13. Expect 10, 7, and 4 seconds on Nov 20, Nov 27, and Dec 5. The answer mentions extra holds during Dec 5 backdowns before interpreting the decline. It cannot establish a cause from those durations alone. |
| A15 | Recall a machine setup | Use a saved history where Dec 7 is the latest Arsenal unilateral low row with that grip. Add a newer row on another machine. Ask how the Arsenal row was set up last time. Retrieve Dec 7, zero holes visible above the chest pad selector, two below the seat selector, and 180 lb for 13 and 12. Open the citation and verify all details against lines 154–156. |
| A16 | Search by meaning | Search for fatigue and repeat with “When did I feel worn out?” Nov 27 explicitly describes tiredness. “wasnt feeling particularly sexy” on Nov 16 is a possible match. Dec 7’s ugly bench rep does not establish a bad session. Nov 5 supplies a counterexample to a claim that tiredness always hurt performance. |
| A17 | Revisit a decision | Seed a suggested accessory change, then ask in another chat whether it worked. Repeat with an explicit decision, then with subsequent logged sessions. Distinguish discussion, adoption, and observed results at each step. Correct the remembered decision and verify a fresh chat uses the correction. |
| A18 | Manage conversation history | Forget a conclusion and continue the same conversation. The lifter can read the exchange while the assistant excludes it from recall. In a separate chat, preview deletion with one uniquely supported memory and one supported elsewhere. Cancel and verify both survive. Reopen the preview and confirm. Only the uniquely supported memory disappears with the chat. Rebuild search, restart, and verify surviving memories and training entries. |

#### Evaluate retrieval and the answer separately

1. **Label the evidence before asking.** For a small fixed history, list the required sources, useful context, ambiguous matches, and sources that contradict or fall outside the question. Include negation such as Sep 10’s “no shoulder pain.” It is relevant to a search for mentions and cannot count as a report of pain.
2. **Inspect retrieval.** Record which sources the operator received and which the answer cited. For a fully labeled query, report how many required sources were found out of those expected and how many returned sources were relevant out of those returned. Count a repeated source once. Report empty results explicitly. A ranked sample cannot establish an exhaustive total.
3. **Check the workflow.** A15 requires a direct lookup. A13 requires analyst involvement through the operator. Check the selected dates, exercise identity, filters, and actual tool results. Follow a bench question with “What about squat?” Keep compatible dates and drop an elbow-wrap filter. Repeat with an unavailable analyst and verify the reply describes the limitation.
4. **Audit each claim.** Open **Show evidence** and follow the source links. Check the lifter, date, exercise, outcome, units, and speaker. Recompute derived claims over the full eligible selection. Require uncertainty for inferences and separate general guidance from personal observations. A correct quote attached to the wrong set fails. A relevant source omitted during retrieval and a correct source misread in the reply are different defects.
5. **Change the evidence.** Correct the cited value, remove a source, or supply an explicit meaning for one phrase. Repeat in the same chat and a new one. Only **Remember this meaning** permits reuse on other occurrences. Check for stale conclusions, lost context, and unsupported certainty when evidence is missing.

For each trial use the scoring rules under [release readiness](#record-results-and-decide-readiness). Use the [search and memory checks](../04-analysis-and-conversation/Search-and-Memory.md#checks-for-review) and [assistant workflow checks](../04-analysis-and-conversation/Assistant-Workflows.md#checks-for-review) with fresh conversations and paraphrases. Compare facts, actions, and qualifications across runs. Wording may vary. Record inconsistent answers, including the first failure when a retry succeeds.

### Corrections, privacy, and restart

| ID | Check | Procedure and passing result |
| --- | --- | --- |
| A19 | Correct a chart entry | From Trends change the latest weigh-in from 2,000 to 200 lb. Check the chart, Profile, and a new Chat answer. Import an older reading and reupload the unchanged original. Neither replaces the correction. Edit a source during generation and check the answer is flagged for a user-initiated rerun. |
| A20 | Restore a field and delete a record | Change 200 to 201 lb, then edit the note. Restore 200 as a new correction and preserve the later note. Cancel deletion, then confirm it. The preceding reading becomes current. The deleted one cannot be restored from history, a stale editor, or a pending update. Old citations show the source is unavailable. |
| A21 | Isolate two test accounts | Upload the same file to A and B. Give A a distinct correction, unresolved item, threshold, and memory. Verify B’s charts, searches, and replies remain independent. Try A’s source and review links as B. Check again after sign-out, account switching, and restart. Reusing an invitation fails. |
| A22 | Verify local operation | After setup disable hosted inference and disconnect the internet while keeping the home network available. From the Mac upload, pause, restart Ubuntu, resume, save, correct, chart, search by meaning, ask for analysis, and recall a prior decision. Verify local model calls, no attempted hosted requests, and an unchanged original file. |

Repeat [service checks](../03-data-entry-and-integrity/Application-Services.md#checks-for-review) with two editors open on one record. The second save must expose the conflict and preserve the newer version until reviewed. Interrupt Chat during generation and after completion. Reconnection must recover the actual request state without issuing a second request automatically.

Follow [deployment and privacy checks](Deployment-and-Privacy.md#checks-for-review) for password resets and a separately hosted database. Disconnect that database and verify an explicit failure with no replacement history. Restart tests assume intact storage. Backup and disaster recovery remain outside the MVP.

Use a distinctive synthetic filename and note to inspect temporary storage and operational logs. Pause the upload, restart, and verify it can resume. Test cancellation and completion in separate runs. Both remove the application’s full copy. A saved unresolved item retains its relevant excerpt. Check that neither the filename nor the note appears in application, proxy, worker, or model logs.

Test signup disclosure with local and hosted configurations. Switch a local installation to a hosted role and check notices for active and returning accounts before hosted use. Simulate a schema upgrade with disposable copies of a populated test database. An unverified copy must block migration. Verify the manual database copy and the separately preserved private files needed to resume an unfinished review. A normal restart, model change or frontend-only update requires no copy.

The Phase 11 portion of A22 uses synthetic text with both local generation roles and a batch of embeddings on internal networks after provisioning. Stop Ollama and verify that the app reports a model outage while sign-in, manual saves, corrections and saved-record reads still work. With a hosted role configured, a failure in the local role must produce zero attempts at the hosted route. Check that the active and returning accounts receive the new notice independently and that stale signup disclosure is rejected. Check that model diagnostics omit endpoint details, credentials, prompts and provider response bodies.

If included, test hosted inference with a synthetic account and verify that only configured roles use it. Test optional single-value Chat edits with an ambiguous target, cancellation, and explicit confirmation. Record omitted optional capabilities separately.

## Record results and decide readiness

For each run, record the build, test date, data version, account setup, database location, operator and analyst models, embedding model, and relevant configuration or prompt changes. Identify the test inputs and prior decisions well enough to repeat the case. Use synthetic examples or private references when reporting failures.

| Result | Meaning |
| --- | --- |
| Pass | The observed behavior satisfies the required outcomes and exclusions. Record the evidence inspected. |
| Fail | An expected result is missing or wrong, or a prohibited outcome occurred. Record the first failing step, expected and actual results, and any downstream effects. |
| Blocked or untested | Identify the missing prerequisite or unrun check. Leave the outcome open. |

All 22 required checks must pass together on the local configuration.

- **Exact requirements must pass every time.** This includes arithmetic, record integrity, import recovery, authorization, account separation, and whether claimed personal facts and citations are supported. One invented fact, fabricated citation, unauthorized change or disclosure fails the evaluation even on a trial that otherwise scores well.
- **Evaluate variable quality per scenario.** Run each required model-dependent Chat and search scenario five times from the same controlled history using independent conversations and a fixed set of equivalent prompts. Preserve the intended earlier turns within each multi-turn trial. Before running, list the required matches, distinctions, reasoning and useful response elements. Require at least four successful trials out of five for each scenario’s semantic retrieval, analytical usefulness or conversational interpretation, as applicable. A missing relevant match may lose one trial. Inventing the match fails the entire evaluation.
- Report all five outcomes and reasons by scenario. Never pool scores, replace a failed attempt with a retry or count an unrun trial as passing. After a fix, rerun the full affected group.

A passing average cannot excuse a wrong calculation, an unsupported personal claim, a lost correction, or an account boundary failure. Report review burden, retrieval counts, and response times separately to compare configurations. Keep optional features outside the required count.

After a fix, repeat the failing case and related workflows from their original starting states. Add a small regression example that would catch the same mistake. When a model, prompt, or search configuration changes, rerun affected cases with both familiar and held-out wording. Repeat the complete local walkthrough before release.
