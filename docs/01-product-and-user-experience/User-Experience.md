# User experience

[Table of contents](../Table-of-Contents.md) · [MVP scope](MVP-Scope.md) · Product and user experience · 2 of 14

The lifter should be able to move from a question to a chart, inspect the original session, correct a mistake, and return to the same conversation without losing their place. This specification describes those interactions in the browser. The [MVP scope](MVP-Scope.md) defines the release requirements.

## 1. Navigation

| Destination | How to reach it | Primary task |
| --- | --- | --- |
| Upload | Main navigation | Enter a record, import a text file, resume a paused import, or resolve outstanding items from saved imports. |
| Trends | Main navigation | Explore a period, compare results, and inspect or correct source entries. |
| Chat | Main navigation or expand the side panel | Ask a question, revisit a conversation, or inspect the evidence behind an answer. |
| Profile | Avatar on any page | Edit personal context, inspect the current weigh-in, and change display units. |

Keep the active destination visible. Give the avatar an accessible **Profile** label. Distinguish **Open chat panel** from **Chat** so the user can tell whether the current page will stay alongside the conversation.

**Navigation defaults.** Open Upload after the user completes initial profile setup, even though setup creates a first weigh-in. For returning users, open Trends when there is history and Upload when there are no records. Share a chart or record with Chat only when the user chooses **Ask about this**.

### Accounts and initial signup

Each lifter registers with a [single-use invitation](../05-running-and-validating-the-application/Deployment-and-Privacy.md#accounts-and-sign-in) issued by the owner on Ubuntu. Choose a local username and password in the browser. If the lifter forgets their password, let them use a short-lived reset code issued by the owner. A reset preserves the existing profile and history.

Show the [model sharing notice](../05-running-and-validating-the-application/Deployment-and-Privacy.md#notices-for-account-holders) at signup and notify existing users when a fully local installation enables hosted inference. Link to the current model status.

Show the active account in the avatar menu. On sign-out, clear personal content from the current view, including drafts, filters, and source previews. A paused upload remains available only to its owner after signing back in.

At first login, require date of birth, gender, height, bodyweight, and preferred units to complete profile setup. Show age automatically. If the birth date is missing, invalid, or in the future, explain the issue beside the field and keep the other answers intact. Show the date used for the initial weigh-in. Offer every [optional profile section](../02-training-records-and-their-meaning/Profile-and-Body-Tracking.md#account-setup) during signup with a clear way to skip and return later. An unanswered yes/no question stays blank.

Ask two single-choice questions about competition lifts. Offer low bar or high bar for squat and conventional or sumo for deadlift. Show bench press as included automatically. Preview the [three competition lifts](../02-training-records-and-their-meaning/Exercise-Library.md#competition-lifts-and-intended-transfer) once both choices are made. Show any unanswered choice as pending in Profile. Explain that initial choices apply to earlier workouts. Preview later preference switches with the effective date, outgoing variation, and affected links.

Within the same browser session, preserve the active upload review, chart filters, and chat draft during navigation. Before an action would discard unsaved form edits, let the user stay or discard them explicitly.

## 2. Upload

Choose **Workouts**, **Nutrition**, **Bodyweight**, or **Limb Measurements**, then **Enter manually** or **Import text file**. Keep the selected type visible through validation, review, and completion. The file picker reads files from the browser device, including a Mac connected to the Ubuntu host.

### Enter one record

Show required fields first, label units next to each quantity, and leave notes optional. Validate without a model. On a failed save, keep the entered values, identify the affected field, and explain what the user can do next.

| Tab | Form behavior |
| --- | --- |
| [Workouts](../02-training-records-and-their-meaning/Workouts-and-Sets.md) | Start with an editable date, defaulting to yesterday before 4 AM on the host and today thereafter. Keep explicitly logged dates. Question a mistyped year such as 0202 on every tab and offer the likely date. Add, reorder, and group any number of exercises into rounds. Record load changes, misses, and fractional reps on individual sets. Support cardio with duration and an unknown distance. Preserve freeform session, exercise, and set notes. |
| Nutrition | Enter one daily summary with calories or all three macros. Label calculated calories **Estimated**. Preserve explicit zeroes. If that date already has a summary, offer to keep or correct it. |
| Bodyweight | Enter a dated weight, optional time, and notes. Allow multiple readings on the same date. Show which entry supplies the current profile weight. |
| Limb Measurements | Select a predefined or custom site. Enter the dated circumference, approximation, side, and flexed or relaxed state when supplied. Allow different left and right values. |

Show the workout's [time of day](../02-training-records-and-their-meaning/Workouts-and-Sets.md#time-of-day) using the start time, falling back to the end time. Leave it blank when neither is available. Keep the logged date when lifting crosses midnight.

For weighted pull-ups and dips, preselect **Added load**. Keep weighted and unweighted performances together when movement, grip and execution match. For a numbered machine or band, show the setting or label. For a fixed-resistance exercise such as finger extensions, omit the load selector and keep the result fields.

Offer optional set purpose and a single **RPE** field that accepts values from 0 through 10, decimals, ranges, approximations and bounds such as `<5`. Show invalid ratings for correction without clamping. Ask before saving a rating found in imported text. Show imported RIR assessments as RPE and keep the original note available for inspection. Record advanced techniques in set notes.

Leave optional purpose and effort fields blank when unreported. Show **Assumed RPE 8+** separately where the [effort rules](../04-analysis-and-conversation/Training-Analytics.md#perceived-effort) apply. Let the lifter record straps on deadlifts, a belt on squats and deadlifts, and elbow wraps on bench press. Allow the answer to vary by set. Leave unknown use distinct from an explicit **No**.

Show a **Description** field on every workout, separate from notes. Show the proposed block with its dates and an **Unassigned** choice. Default cardio to the block covering the date. Respect explicit unprogrammed labels. When assigned, allow the user to leave week and day blank, enter only a week, or record a week with one or more program days. Multiple workouts can share a program day. Choosing **Unassigned** clears week and day while preserving the description.

Allow the block end date to stay blank. Show ongoing coverage through today. A proposed closure needs confirmation even when another block begins. In [Manage blocks](../02-training-records-and-their-meaning/Training-Blocks-and-Phases.md#editing-boundaries-and-resolving-overlaps), keep the optional goal separate from notes. Preview boundary expansion, overlaps, and sessions affected by shortening a range. Let the lifter resolve affected assignments before saving.

Start with [two or three exercises per muscle group](../02-training-records-and-their-meaning/Exercise-Library.md#starter-library). Let the user review suggested roles and targets or leave them unclassified and return later.

Offer **Exercise library** from the exercise picker and **Manage blocks** from the block picker. Let the user inspect an exercise's equipment, aliases, classification, muscle groups, and linked lifts before choosing it. Return to the workout with entered sets intact after adding or editing an exercise or block.

### Review a shared workout date

Show **Check workout dates** when adding or moving a workout onto a date shared with another session. Reuse prior date decisions for verified unchanged entries. Run this check for manual saves, import, date edits and restoration. List each workout’s original and proposed date, known time, description and distinguishing activities. Allow **Edit date** on either session or **Confirm same date** for separate workouts. A date correction can reveal another shared date or change the proposed block. Refresh the preview before continuing.

For example, display both rides labeled July 19 with their durations of 34:30 and 28:00. Let the lifter fix the mistaken date before asking whether records overlap. For the Dec 18 ride and upper session, allow confirmation of both as logged. During an import, bypass holds affected incoming sessions for [later review](../03-data-entry-and-integrity/Entry-Import-and-Review.md#review-shared-workout-dates-first). A manual save waits for resolution.

### Import a mixed file

Before import, show the filename, selected type, and what will be read. For example, the Workouts tab can say **“Only workouts will be imported. You can use this file again on another tab.”**

If the file has no section headings, the [selected tab decides](../03-data-entry-and-integrity/Entry-Import-and-Review.md#what-each-tab-accepts) what its dated entries are.

Under **Bodyweight**, extract only explicit weigh-in entries. Ignore workout notes even if they describe a weigh-in. Show when a [monthly reading](../02-training-records-and-their-meaning/Profile-and-Body-Tracking.md#bodyweight-imports) defaults to the first of the month. If that date is occupied, report the monthly reading as skipped.

Show **Import year (optional)** on every tab, blank by default. Explain that it fills in dates [written without a year](../03-data-entry-and-integrity/Entry-Import-and-Review.md#import-year) in this file. Show the chosen year in the preview and label each date that used it.

Show **Weight unit for unmarked entries** with the account default and a choice of lb or kg for this file. Label which values would use it. Label each interpretation with its source, including exercise context, confirmed exercise preference or fallback. Offer an optional per-exercise preference in the library. Never let an upload override replace a higher-priority source. Review malformed and conflicting units separately.

1. Show progress for the selected type. Ignore unrelated sections, including their ambiguities. Keep an incidental weigh-in in the original workout note without creating a bodyweight record.
2. Review doubtful and shared dates first. Show the suggested year with its basis. If a material assumption is needed, pause and show the date or other identifying context, original excerpt, proposed reading, and reason together. Let the user accept, correct, or skip the item.
3. For [grouped decisions](../03-data-entry-and-integrity/Entry-Import-and-Review.md#grouped-decisions), show matching excerpts and allow individual fixes or selected subsets. **Apply to all remaining** previews the affected entries and count. Exclude previous decisions and conflicting cases. Limit the action to this upload.
4. Keep **Bypass all reviews** separate from **Skip**. Skip declines a proposal. Bypass takes the user to the summary with unanswered questions deferred. Explain that the proposed values will stay outside saved history until approved.
5. Offer the [coverage report](../03-data-entry-and-integrity/Entry-Import-and-Review.md#import-coverage-report), including unrecognized excerpts with nearby context and manual resolution or dismissal. Preview new entries, updates, unchanged matches, omissions, and unresolved questions. **Save import** applies only the ready changes. **Cancel import** discards the pending upload. If nothing matches, name the selected type and offer another tab or file.
6. Save all ready changes and review outcomes together. If the save fails, keep the review intact and explain how to retry. If the connection drops, check the outcome before offering a retry. After success, show actual results and link to **Unresolved items** when questions remain.

**Example review · Mar 16 bench press**

> **Original** — `90KGx1, 82.5Gx4`  
> **Suggested interpretation** — Four sets at 82.5 kg.  
> **Why review** — The first load uses kg. The second says G, so the unit is uncertain.  
> **Actions** — Accept 82.5 kg · Correct · Skip

Show contradictions between listed and performed work side by side. For Dec 8 show the reported squat rep and the insufficient-depth note, then preview a partial with no completed rep. For the Jul 13 bench entry, show the six sets in the header alongside the five rep results and the note about three backdowns. Let the user resolve the discrepancy. Never supply a sixth result from the note alone.

If a note reports a performed set absent from the set list, offer it separately for confirmation. On Mar 16, the user can accept the 82.5 kg unit correction and still decline the additional 100 kg single. Keep the original note either way.

For generic lift names, show the proposed exercise and dated preference. Let the lifter confirm compatible matches together, handle exceptions, and separately opt into **Save as personal alias**. Preview any heading split into distinct exercises with the original set order.

Show exactly what a deferred question withholds. If the Mar 16 unit remains pending, the four affected sets can still contribute confirmed reps. If the workout date remains pending, the whole incoming workout waits.

For a new block found during import, show the proposed name, observed dates, and supporting sessions. Let the user edit and confirm the proposal, match an existing block, or decline. For a one-off session such as `MAX OUT DAY`, show any suggested week or day alongside the preceding same-block workout that informed it. The user can accept just the week or leave both blank without losing the block assignment.

For all four tabs show **Previously deleted** matches unselected. Only an individual **Import as a new record** choice can include one in the final save. Explain at deletion that a minimal matching fingerprint remains.

For a possible update to an existing entry, compare the saved and incoming values side by side. Highlight changed notes as well as quantities. Offer **Keep existing**, **Update**, and **Keep both** where valid. An unchanged entry keeps its previous decisions and corrections without another prompt.

### Resume or resolve

Keep two separate paths within Upload. Show progress for unfinished imports and a count of outstanding questions for saved imports.

- **Resume import** returns to the current review item or summary before saving. Restore the user's decisions even after closing the browser or restarting the host.
- **Unresolved items** opens [deferred questions from saved imports](../03-data-entry-and-integrity/Entry-Import-and-Review.md#resolving-items-after-import). Let the lifter narrow the list by upload and record type. Show the excerpt, issue, proposed change, and any existing value. **Approve** applies the validated change. **Edit** revises it for approval. **Decline** closes it without changing history. Return to the list with the outstanding count updated after a decision.

Keep Chat and Trends usable throughout review. Upload messages concern data quality and progress only. No performance commentary appears unless requested.

## 3. Trends and source corrections

### Explore the record

Choose a record type, measure, and date range. Offer relevant filters such as exercise, body site, block, or phase. Display the actual dates alongside named periods so repeated block names are distinguishable. A phase such as the June 19–July 17 mini cut can span parts of several blocks without changing workout assignments.

Show overall records first, with equipment beside each result. Offer [equipment filters](../04-analysis-and-conversation/Training-Analytics.md#equipment-context-and-filters), set purpose, and RPE. Label filtered bests and distinguish reported effort from assumptions. Show observed singles, unadjusted e1RM and RPE-adjusted e1RM as independent series alongside rep records. Leave unknown points blank and keep lower estimates visible. Opening an estimate shows the performed set, RPE when available, adjustment, formula, and result.

In the phase picker, enter a name and start date with optional notes and end date. Allow overlapping phases. Show an open phase as ongoing through today. To compare two periods, keep the measure and units consistent, label both periods with dates, and show each period's coverage. A point in either period should lead back to the contributing records.

Show the measure, units, active filters, and coverage with the chart. Distinguish missing results from zero. If nothing matches, show which filters are active and let the user clear them. If the user has no records of that type, link to the corresponding Upload tab.

Provide a list of the chart's source records that works without hovering or using a mouse. A single point opens its source entry. A point summarizing multiple records reveals the contributors first. Include enough detail to distinguish two sessions on one date, such as the Dec 18 bike ride and unprogrammed upper session.

### Correct a value

1. Select the point or list entry. Inspect the date, current value, original value and unit, source text when available, and previous corrections.
2. Choose **Edit** on the individual record. For a workout, identify the exercise and set. For a calculated result, open the contributing fields. Never overwrite an aggregate directly.
3. Change the field and verify the unit. **Cancel** leaves the record unchanged. **Save** validates the entry. If saving fails, keep the edit available and leave the chart on the last saved data.
4. On success, refresh the affected chart, list, and profile while preserving the filters. If a date change moves the record outside the selected interval, explain why it disappeared and offer to open the corrected entry.

For example, correcting the latest weigh-in from **2,000 lb** to **200 lb** updates the point and chart scale, the profile weight, and the evidence used for the next chat answer. The original entry remains inspectable. Importing an older weigh-in later leaves the current weight unchanged.

### Edit a saved workout

Allow adding or removing exercises and sets, reordering them, and editing supersets, circuits, and rounds. Preview the resulting workout before saving. If a date correction moves the workout outside its block, show the [assignment choices](../02-training-records-and-their-meaning/Training-Blocks-and-Phases.md#editing-boundaries-and-resolving-overlaps) before changing the dates. Keep explicitly unprogrammed workouts unassigned.

### Restore a value or delete an entry

In correction history, **Restore this value** shows the previous value and unit alongside the current value. Preview and validate the change, then save it as a new correction. Preserve unrelated edits.

Offer **Delete permanently** only on an individual source record. Identify the workout, weigh-in, circumference, or daily nutrition summary and explain which dependent entries and correction history will disappear. Warn that deletion cannot be undone. Require explicit confirmation and offer **Cancel**. On success, refresh affected results and return to the filtered list. A citation to a [deleted record](../03-data-entry-and-integrity/Application-Services.md#permanently-delete-a-record) explains that the source is unavailable.

### Resolve a conflicting edit

If another tab or device changed the record, pause before saving, restoring, or deleting. Show **When opened**, **Currently saved**, and **Your edit** side by side for the affected fields. Keep the draft available even when the edits affect separate fields. Let the lifter review and resubmit against the current record or discard their changes. If the record was deleted, explain why the action can no longer be applied.

## 4. Chat alongside the data

The panel and full-screen Chat are two views of one conversation. The panel is available on Upload, Trends, and Profile. On a narrow window, let it temporarily cover the page while keeping a clear way back.

Use [automatic routing](../04-analysis-and-conversation/Assistant-Workflows.md#automatic-routing) without a mode selector. A read-only status view shows the installation’s active operator and analyst providers and models. The MVP uses configured models without a separate data-sharing prompt per message or upload. Per-user sharing controls in Profile are a future feature.

| Action | Expected result |
| --- | --- |
| Open or hide the panel | Keep the page in place. Reopening restores the active conversation, reading position, and unsent text. |
| Navigate with the panel open | Keep the same conversation alongside the new page. Navigation alone sends no message. |
| Expand to full screen | Preserve the draft, conversation, and any answer in progress. Do not resubmit the request. |
| Return to the panel | Restore the previous page with its selected record, filters, or pending review intact. |
| Start a new conversation or reopen an earlier one | Make the active conversation clear. Keep drafts associated with their own conversation. |

### Ask about a selection

Choosing **Ask about this** on a chart or entry opens the panel and adds a removable reference to the draft, such as **Bench press · Dec 15 · Mock meet**. For a chart, show the measure, interval, and filters. Changing pages does not silently replace the reference. The user can inspect it, remove it, or send a question. An ordinary chat question can still draw on saved history without an attachment.

For example, the lifter selects the Dec 15 bench entry and asks, “Which attempts did I complete?” The answer identifies 250 lb as completed, 265 lb as missed, and 275 lb as recorded `N/A`. A dated link opens the bench sets and original note. Returning to Chat restores the answer.

### Search and manage memories

Open **Search** inside Chat without sending a message. Search by meaning or keyword across **Training notes**, **Conversations**, and **Saved memories**. Filter by source, exercise, and date. Show dated excerpts with links to the relevant note, exchange, or memory. Preserve the query, filters, and unsent chat draft when returning from a result.

- Under **Saved memories**, show the statement, its origin, scope, and evidence. Explicit preferences and decisions are saved automatically. Offer **Remember** on assistant interpretations and keep their inference labels visible.
- Correcting an expression applies to that occurrence. Offer **Remember this meaning** for reuse in similar contexts. Let the lifter edit or remove the saved meaning.
- Let the lifter pin, change, or unpin an exercise setup or cue. When the latest recorded setup differs, label the preferred and last recorded settings separately with dates.
- Mark affected conclusions **Needs review**. When the user revisits one, show the original interpretation and current analysis. Require confirmation before replacing the saved conclusion.
- **Forget** removes a conclusion from future assistant context, including the current conversation. The original exchange remains readable.

To [delete a conversation](../04-analysis-and-conversation/Search-and-Memory.md#delete-a-conversation), preview the affected messages, summaries, and memories. Distinguish memories that will disappear from those with independent support. Explain that training records remain. Offer **Cancel** and **Delete permanently**.

### Inspect an answer or revisit a decision

- Lead with the direct answer, dated sources, and important gaps. Offer **Show evidence** for contributing sets, filters, exclusions, and relevant notes. Show the full breakdown immediately when requested.
- Show the [interpreted dates](../04-analysis-and-conversation/Assistant-Workflows.md#interpret-dates-and-training-periods) and incomplete coverage. “This past year” covers a rolling 12 months even when the visible chart shows a shorter period. Retain compatible filters for a clear follow-up and explain any that no longer apply.
- Link personal claims to their supporting records. Make recorded facts, calculations, inferences, hypotheses, and general training knowledge distinguishable. Opening a source from Chat gives access to the same record and correction flow as Trends.
- Let the user find an earlier discussion, inspect a remembered conclusion, and correct or delete it. Make clear whether an action affects a conclusion or a training record. A suggestion to change accessories is separate from a user decision and from logged follow-through.
- After a disconnect, rejoin the active request or show the saved reply. If generation stopped, keep the question visible and wait for **Retry**. A pending or failed response must leave the rest of the app usable.
- If relevant evidence changes while Chat is answering, label the reply **Potentially outdated** and offer **Run again**. Wait for the user to request a fresh answer.

**Optional chat edits.** If single-value corrections ship, preview the exact dated record, field, old value, new value, and units. Require confirmation and support cancellation. Resolve ambiguity before offering a change. The user can always reach the source editor from a record link.

## 5. Profile and display units

Profile lets the user revisit signup answers, including the required date of birth and automatically calculated age, lifting experience, years per sport, weight class, competition lifts, and general notes. Keep the optional drug history separate from the current-use description. Show the latter only when **Currently on cycle** is Yes.

Label the fields **Torso length (sitting height)**, **Femur length**, and **Wingspan**. Show the [measurement instructions](../02-training-records-and-their-meaning/Profile-and-Body-Tracking.md#body-proportions) beside each input. For torso length, explicitly show the seat surface and top of the head as the endpoints. Recommend measurements first and show the category calculated relative to standing height. Reveal the **Short / Average / Long** dropdown only when the user indicates that the specific measurement is unavailable. Allow each proportion to be skipped.

In **Profile → Advanced → Body proportion thresholds**, show the [default and custom ranges](../03-data-entry-and-integrity/Data-Model-and-Units.md#advanced-profile-overrides). Let the user preview and save changes or reset each range independently. Mark customized categories and preserve self-reported answers.

Show current weight with the date, time when known, and a link to the latest weigh-in. If none exists, offer **Add weigh-in**. Correct weight at its source so Profile and Trends agree.

Let each account change **Default import weight unit** between lb and kg. The owner starts with lb. This setting affects subsequent text uploads only. The **Imperial / Metric** preference applies across charts, record summaries, profile values, and new chat answers. Keep a unit label visible wherever a value could be ambiguous. Use the same [display precision](../03-data-entry-and-integrity/Data-Model-and-Units.md#quantities-and-units) across pages.

| Situation | Expected display |
| --- | --- |
| Log 90 kg with imperial display | Accept kg in the field. Display approximately 198.4 lb in the chart and keep 90 kg visible in the original entry. |
| Switch to metric while exploring a chart | Update axes, point details, and summaries together. Preserve filters and the selected record. Repeated switching introduces no rounding drift. |
| Switch units during an edit | Preserve the quantity and unit already being entered. Never reinterpret a typed 90 kg as 90 lb. |
| Review text or an older reply | Preserve original wording and explicit units. Use the current preference for new explanations. Energy stays in kcal and macros stay in grams. |

## 6. Walkthroughs for review

These checks exercise the interactions across pages. The [MVP acceptance criteria](MVP-Scope.md#8-release-acceptance-criteria) cover the underlying record and analysis outcomes.

| Start | Walkthrough | Passing result |
| --- | --- | --- |
| Upload | Save the Dec 7 Arsenal row first. Import the 2026 file as Workouts, pause on the Mar 16 unit, ask about that row in Chat, and return. | The same review item remains open. No unrelated monthly weights or measurements enter the review. Chat cites only the saved Dec 7 session. On a fresh account it reports no saved match. |
| Trends | Use only the keyboard to open a date with two sessions, inspect the bike ride, then return to the chart. | The ride shows 29:30 with unknown distance. The separate upper session remains selectable and focus returns to the initiating control. |
| Trends and Chat | Draft a question, expand the panel, open a cited session, and return. | The user sees the same conversation and draft. The chart selection and filters survive the round trip. |
| Profile | Follow the current weight to its record, cancel an edit, then save a correction and switch units. | Cancellation changes nothing. The saved correction appears consistently in Profile, Trends, and a fresh answer. The original value remains accessible. |

Use visible keyboard focus, text labels for errors and statuses, and cues beyond color alone. Make the same actions available through the chart's record list. Keep errors separate from empty results so that a failed load never appears to mean there is no training history.

## 7. Related decisions

See [Entry, import, and review](../03-data-entry-and-integrity/Entry-Import-and-Review.md) for bypassed values, duplicate uploads, and recovery after a restart. [Training analytics](../04-analysis-and-conversation/Training-Analytics.md) defines the shared measures for Trends and Chat. [Search and memory](../04-analysis-and-conversation/Search-and-Memory.md) explains how earlier conclusions change after corrections.
