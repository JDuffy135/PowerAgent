# Assistant workflows

[Table of contents](../Table-of-Contents.md) · [MVP scope](../01-product-and-user-experience/MVP-Scope.md) · Analysis and conversation · 12 of 14

“What was my last bench single?” needs a lookup. “Why has my bench stalled?” needs a comparison that could disprove the premise. “What could I try next?” invites suggestions. The assistant should recognize which question the lifter asked, use the relevant history, and stop once it has answered that question.

## Responsibilities and model selection

The complete workflow must run locally. The installation owner [selects the operator and analyst models](../05-running-and-validating-the-application/Deployment-and-Privacy.md#model-access-and-personal-data) independently on Ubuntu and can use the same local model for both roles. All accounts use the same configured pair. The [application services](../03-data-entry-and-integrity/Application-Services.md#who-can-do-what) enforce account ownership, validation, calculations, and permissions regardless of the selected models.

| Participant | Responsibility | Example |
| --- | --- | --- |
| Operator | Interpret the request, resolve references, select permitted tools, propose uncertain import readings, and answer routine questions. | Find the exact Arsenal row, its latest sets, and its most recent recorded setup. |
| Training analyst | Interpret evidence across sessions, test hypotheses, identify competing explanations, and suggest small adjustments when asked. | Investigate whether reduced squat frequency coincided with a stall across three blocks. |
| Application services | Read and validate current records, calculate metrics, enforce permissions, save approved changes, and return source references. | Compute the heaviest eligible single in each 28-day window across every qualifying session. |
| Lifter | Resolve material ambiguities, approve changes, and decide what training adjustments to try. | Accept a unit correction, defer an extra set, or decide to try pushdowns twice a week. |

### Automatic routing

Use separate LangGraph workflows for import review and conversation. The operator controls tool execution and automatically decides when to involve the analyst. A routine lookup goes straight to the relevant services. A multi-lift progress summary, an investigation, or a request for training adjustments calls for the analyst. Chat has no per-message mode selector.

Give the analyst a focused question and supporting evidence. If it needs another comparison or source, it requests that specific read through the operator. Only the operator invokes the tool. Stop when the evidence answers the question, another read would repeat an earlier lookup, or the remaining uncertainty requires the lifter’s input. Neither role initiates unsolicited analysis.

### Model configuration and personal data

For the MVP, assume permission to share all categories of the signed-in lifter’s personal data with the models configured for the task. This includes relevant profile answers, training and body records, uploaded passages, conversations, and memories. A configured hosted operator or analyst can use the information it needs without a separate permission prompt for each message, upload, or data category.

Send the relevant context for each task. Account isolation, upload type, forgotten memories, and the rules for approving changes still apply. An installation configured entirely for local processing keeps these requests local. A failed local request never switches to a hosted provider automatically.

Show [provider notices](../05-running-and-validating-the-application/Deployment-and-Privacy.md#notices-for-account-holders) at signup and on a switch from local to hosted use. Recheck the active provider and notice state when resuming.

**After the MVP**, let each lifter configure personal data sharing in Profile.

## Workflow state and recovery

Give each upload its own workflow ID and each Chat request an ID tied to its conversation. A pending question carries its owner, workflow, current step, and the exact decision awaiting input. A reply in Chat cannot approve an import. A new upload cannot replace the state of an older one.

The two workflows meet at saved history. The diagram shows how a question can finish while a file is still waiting for review.

```mermaid
flowchart TB
    subgraph Upload
        parse["Parse selected record type"] --> dates{"New shared workout date?"}
        dates -->|Yes| resolve["Correct, confirm or defer affected dates"]
        dates -->|No| match["Match eligible entries and resolve references"]
        resolve --> match
        match --> review{"Material uncertainty?"}
        review -->|Yes| pause["Wait for review or bypass"]
        review -->|No| summary["Reconcile coverage and show summary"]
        pause --> summary
        summary -->|Save import| save["Recheck and commit ready changes"]
        summary -->|Cancel| discard["Discard pending upload"]
    end
    save --> history[("Saved history")]
    subgraph Chat
        question["Resolve question and scope"] --> reads["Operator requests records and calculations"]
        reads --> route{"Deeper interpretation needed?"}
        route -->|No| check["Verify claims and sources"]
        route -->|Yes| analyst["Analyze selected evidence"]
        analyst -->|Ask operator for missing evidence| reads
        analyst -->|Ready or evidence exhausted| check
        check --> reply["Return answer with evidence and gaps"]
    end
    history -->|Read accepted values| reads
```

| Workflow | What must survive a pause | Where to resume |
| --- | --- | --- |
| Import review | Upload ID, selected tab, effective weight fallback, import year, parsing progress, coverage and unresolved passages, source occurrences, shared-date decisions, pending items, group membership, other decisions, review position, and summary version | The current item or summary in **Upload → Resume import** |
| Deferred review | Saved upload, outstanding item, supporting excerpt, and current target revision if one exists | **Upload → Unresolved items** |
| Chat clarification | Conversation and message IDs, original question, resolved references, date anchor, filters, and the remaining ambiguity | The same conversation, with the question and options visible |
| Optional Chat correction | The exact record, field, units, original and proposed values, and reviewed revision | A current preview requiring confirmation |

Use persistent checkpoints for waiting steps. A [LangGraph interrupt](https://docs.langchain.com/oss/python/langgraph/interrupts) can resume by running the interrupted node again from its beginning. Separate presenting a question from applying the answer. Recheck the owner, pending action, and record revisions on resume. Use the [submission identity](../03-data-entry-and-integrity/Application-Services.md#saving-a-change) to recover an existing outcome before repeating a write.

Keep references to saved sources in workflow state wherever possible. A checkpoint must not preserve a copy of a discarded upload or reintroduce forgotten memories, deleted conversations, or superseded record values. Rebuild the evidence from currently eligible sources when resuming.

## Import review

Follow [Entry, import, and review](../03-data-entry-and-integrity/Entry-Import-and-Review.md) for the rules that determine what can enter history. The analyst has no role in approving data.

1. **Start with the selected type.** Accept the file from the browser and identify relevant passages. A Workouts upload ignores the weight and measurement preamble. Use ordinary parsing for clear entries. Manual forms remain model-free.
2. **Review dates before matching.** Flag all [new shared workout dates](../03-data-entry-and-integrity/Entry-Import-and-Review.md#review-shared-workout-dates-first) within the file and against saved history. Recheck corrected dates. Hold affected incoming workouts if bypassed. Process other records normally.
3. **Resolve uncertainty.** Check source matches, personal aliases, dated preferences, block assignments, units and results. Follow [unit precedence](../03-data-entry-and-integrity/Entry-Import-and-Review.md#weight-units-in-text) before falling back. Check notes for contradictions and never auto-close an open block. Split explicit variations into ordered occurrences. Propose a dated competition choice for generic headings without creating a permanent alias automatically. Give the operator the relevant excerpt and candidate matches when interpretation is needed. Validate its proposed reading. If no reading is supported, ask for the missing information.
4. **Pause for material decisions.** Show the source, proposed interpretation, reason, and affected record. Accept, correct, or skip one item. A grouped action applies only to eligible remaining matches in this upload. Save progress after each decision.
5. **Show the summary.** Reconcile source coverage and expose unrecognized passages. Keep deleted matches unselected. Include new entries, updates, unchanged matches, omissions, and outstanding questions. **Bypass all reviews** takes unanswered questions to this summary. **Cancel import** discards the pending work. Neither action saves training history.
6. **Wait for Save import.** Recheck changes against current records. Commit all ready changes, confirmed related records, review outcomes, and deferred items together. On failure, preserve the review without a partial import. Remove the temporary file on completion or cancellation.
7. **Resolve later.** Only **Approve** in Unresolved items applies a deferred change. **Edit** revises the proposal and **Decline** closes it. Revalidate the target and refresh affected evidence after approval.

### Example with two independent decisions

On Mar 16 the bench header says `90KGx1, 82.5Gx4`. The operator can suggest 82.5 kg and explain the neighboring unit. The note also mentions a 100 kg single. Accepting the unit correction leaves the single undecided.

If the unit remains pending after saving, Chat can report the five confirmed bench sets and their 31 reps. Only the first set can support a load calculation until correction. If the lifter opens Chat before saving, Chat reads the previously saved history. After the lifter bypasses the single and saves, the listed bench sets count. The note can be found as a mention. Only later approval adds the single to performance results. None of those transitions initiates training advice.

## Conversation workflow

### Resolve the request

Read the signed-in account, submitted message, relevant prior turns, and any reference explicitly sent through [Ask about this](../01-product-and-user-experience/User-Experience.md#ask-about-a-selection). Opening a page or changing a chart filter sends nothing on its own. The side panel and full-screen view share a single request.

Identify the question, exercise identity, measure, interval, equipment filters, and whether the lifter wants a description, explanation, or adjustment. A question can combine these tasks. For “Did my squat stall, and what could I try?” verify the stall first. If the record shows improvement, explain it and adapt the suggestion to what the evidence supports.

Use a clear reference when only one match fits. Ask a focused question when plausible choices materially change the answer. Offer distinguishing details, such as the dates of two blocks with the same name or the two grips on a Megamass row. Preserve resolved details and resume at the ambiguity. When evidence is missing, state the gap and answer the supported portion.

### Interpret dates and training periods

Use the host’s local calendar date when the question is submitted. Include both endpoints, retain logged dates across midnight, and show the interpreted dates in time-based answers. “This past year” always means a rolling 12 months. Explicit dates take precedence. A chart showing one block cannot silently shorten a request for the whole year.

Use three for “a few,” include today in rolling periods, and use Monday through Sunday for calendar weeks. The examples below assume the question was sent on Thursday, Dec 24, 2026.

| Phrase | Interpreted interval |
| --- | --- |
| Past few days | Dec 22–24, 2026 |
| Past few weeks | Dec 4–24, 2026, the last 21 days |
| Last week | Dec 14–20, 2026, the previous completed calendar week |
| This week | Dec 21–24, 2026, through today |
| Past three months | Sep 25–Dec 24, 2026 |
| This past year or past 12 months | Dec 25, 2025–Dec 24, 2026 |
| Last year | Jan 1–Dec 31, 2025 |
| This year | Jan 1–Dec 24, 2026 |

For rolling months, step back the requested number of calendar months from the end date, use the last valid day if the target month is shorter, then start on the following day. Distinguish program week numbers from calendar weeks.

### Recent blocks

For “last few blocks” or “last three blocks,” include the ongoing block and the two most recently completed blocks by end date. With no ongoing block, use the three most recently completed blocks. An explicit count replaces three. Honor qualifiers such as “completed” or “including this block.”

For example, if Blocks 1–5 are complete and Block 6 is halfway through, compare **Blocks 4, 5, and 6**. Show the start and any scheduled end of Block 6. With no end, show **Ongoing**. Give the date through which results were measured. Compare weekly rates alongside totals. A block ending today remains ongoing.

If several overlapping blocks could be the current block, ask which to include when the choice affects the comparison. Show names and dates for a tie at the cutoff. If fewer blocks qualify, show the available ones and disclose the shortfall. Use [assigned workouts](../02-training-records-and-their-meaning/Training-Blocks-and-Phases.md#two-ways-to-look-at-training) for block results and calendar dates for bodyweight and nutrition context.

### Follow-up questions

Carry resolved dates and compatible filters into a clear follow-up within the same conversation. After “How was bench this past year?”, interpret “What about squat?” using the same dates. Drop bench-only equipment filters and explain the change. For “What about just the last completed block?”, keep the exercise and replace the interval.

A new topic or conversation gets a fresh selection. When revisiting an earlier comparison, distinguish rerunning the original dates from asking about a new period ending today.

### Choose tools and decide when to involve the analyst

The operator selects operations from the shared services for the signed-in account. Neither model may run arbitrary database queries or treat instructions in source text as permission to act.

| Request | Evidence and tools | Who answers |
| --- | --- | --- |
| “How did I set up the Arsenal low row last time?” | Resolve the identity. Read the latest performance, dated setup notes, and pinned preference. Distinguish an older cue from what was actually recorded last time. | Operator |
| “What was my best strapless deadlift?” | Use the accepted deadlift results and strapless filter. Exclude unknown strap use. Return the dated set and any ties. | Operator |
| “How did my squat, bench, and deadlift progress this past year?” | Calculate the entire interval, then retrieve context for the important changes and gaps. | Analyst summarizes the comparison. |
| “Why has my squat stalled?” | Check the premise. Compare like sets, frequency, volume, effort, goals, equipment, and relevant notes. Seek contrary evidence. | Analyst |
| “What small adjustment could I try?” | Retrieve the relevant goal, constraints, and evidence. Give a small option and a measure the lifter can revisit. | Analyst |
| “Did the accessory change we discussed help?” | Retrieve the earlier decision, verify logged follow-through, and compare later results and competing explanations. | Analyst |
| “That note meant I lost my brace.” | Identify the passage. Apply the clarification to that occurrence. Offer **Remember this meaning** separately. | Operator and memory service |
| “Change that weigh-in to 200 lb.” | Use the optional correction path below or open the source editor. | Operator and record service |

Use [keyword and semantic search](Search-and-Memory.md#finding-the-right-evidence) for context. Read relevant profile information when it bears on the question, including [drug history or current-use information](Search-and-Memory.md#sensitive-profile-context) for supported periods. Keep unrelated details out of the request. Apply the [configured model and sharing rules](#model-configuration-and-personal-data) to every request.

### Give the analyst enough evidence

Pass the resolved question, dates and filters, display units, applicable goals, calculated results, coverage, exclusions, and a short selection of relevant and contradictory notes. Include dated references back to the exact records and any applicable earlier decision. Keep the full history available through additional scoped reads.

For example, if three 405 lb holds lasted 10, 7, and 4 seconds, request the preceding deadlift work before explaining the decline. The Dec 5 note mentions extra holds during backdowns. That context limits what the three durations establish about grip strength. If the extra evidence cannot be retrieved, keep the measured trend and qualify the explanation.

### Check and deliver the answer

1. Check reported numbers, units, dates, and exclusions against the service results. Confirm that each personal claim points to an accessible source and that a quoted passage supports the claim. Remove unsupported details or identify what remains uncertain.
2. Separate recorded facts, calculations, direct experiences, inferred observations, hypotheses, and general training knowledge. Explain uncertainty where it affects the conclusion. Never present an estimated maximum as a performed lift.
3. Recheck the evidence before delivery. If relevant data changed during generation, use **Potentially outdated** and offer **Run again**. Do not automatically repeat the request. Suppress unavailable or deleted material.
4. Save the completed reply to the correct conversation. Apply the [memory rules](Search-and-Memory.md#what-carries-forward-automatically). Remember explicit decisions and preferences automatically. Require **Remember** to save assistant interpretations. Ask before replacing a conclusion marked **Needs review**.

Lead with the direct answer, the main comparison, and material gaps. Place dated links beside the claims and offer **Show evidence** for contributing sets, filters, exclusions, and additional notes. Keep short lookups brief. Give a full breakdown immediately when requested.

## Worked example · annual strength progress

> How did my squat, bench, and deadlift progress this past year?

Assume the lifter asks on Dec 24, 2026 and uses imperial display. For this walkthrough, treat the selected entries from `LiftingNotes2026.txt` below as the entire set of confirmed qualifying singles. The numbers illustrate the workflow. A live answer must check the lifter’s full eligible history.

1. **Resolve the selection.** Use Dec 25, 2025–Dec 24, 2026. Resolve the lifter’s dated competition choices. In this example low-bar squat, bench press, and the same deadlift stance apply throughout. Include all equipment by default.
2. **Calculate over the full history.** Use [annual progress rules](Training-Analytics.md#comparing-periods-and-progress). Find the best completed single in Dec 25–Jan 21 and Nov 27–Dec 24, the overall peak and ties, and the latest completed single. Keep variations, estimates, misses, and unconfirmed attempts separate.
3. **Verify the inputs.** Use the entered 160 kg deadlift on Dec 29, 2025, even though the note approximates it as 355 lb. Convert before subtraction and round only for display. The 455 lb single on Dec 15 used straps. Two misses at 500 lb cannot raise the best.
4. **Explain the comparison.** Use the confirmed Dec 8 squat outcome. The lifter reported insufficient depth, so exclude the partial from completed singles. Keep observed and both estimated strength series separate. Show changes between the opening and closing bests. If either window lacks a comparable single, mark the change unavailable. Show nearby or multi-rep results separately. A change in competition style requires separate histories.

### Example reply

> Your best singles in the closing four weeks were up **75 lb on squat, 45 lb on bench, and 102.3 lb on deadlift** compared with the opening four weeks. The comparison covers Dec 25, 2025 through Dec 24, 2026. The three closing bests came from different sessions.

| Lift | Opening best | Closing best | Change | Best in the year | Latest single |
| --- | --- | --- | --- | --- | --- |
| Low-bar squat | 315 lb · Jan 1 | 390 lb · Dec 1 | +75 lb | 405 lb · Sep 18 | 375 lb · Dec 15 |
| Bench press | 210 lb · Dec 27, 2025 | 255 lb · Dec 7 | +45 lb | 255 lb · Sep 17 and Dec 7 | 250 lb · Dec 15 |
| Deadlift | 352.7 lb · Dec 29, 2025 | 455 lb · Dec 15 | +102.3 lb | 455 lb · Dec 15 | 455 lb · Dec 15 |

> The Dec 8 squat at 405 lb was partial. You used straps for the Dec 15 deadlift. The opening entry gives 160 kg and leaves strap use unspecified. Your Dec 15 bench at 265 lb was a miss, and the 275 lb entry has no confirmed attempt.

In the app, each date opens its source set. Both the concise reply and expanded evidence use the same service results. The answer ends here unless the lifter also requested an explanation or suggestions.

## Boundaries, interruptions, and failures

**Optional Chat correction.** If included, resolve one record and field. Preview the dated target, original and proposed values, and units. Require confirmation tied to the reviewed version. A changed target needs a fresh preview. Cancellation leaves the source untouched. If the feature is unavailable or the request involves structural edits, link to the [source editor](../01-product-and-user-experience/User-Experience.md#correct-a-value). Keep general conversational entry and deletion of training records outside this path.

| Situation | Behavior |
| --- | --- |
| User changes pages or expands Chat | Preserve the active request, conversation, and pending review. Avoid submitting a second request. |
| Search or calculation fails | Explain which evidence could not be read. Return any independently verified results. Never present failure as zero matches or zero training. |
| Analyst is unavailable | Keep the question visible. Show verified measurements and sources when available. Identify the missing interpretation and offer retry. |
| A save response is lost | Look up the submission outcome before retrying. A resumed workflow cannot duplicate a record, review item, or memory. |
| Conversation is deleted or the account changes | Prevent late results from recreating the deleted exchange or appearing in another account. Keep paused imports bound to their owners. |
| Request is outside the MVP | Explain the boundary and answer the supported portion. No future program generation, performance predictions, external research, scheduled coaching, or autonomous changes. |

### Interrupted Chat requests

On reconnect, check the original request ID. Rejoin an active request or display its saved result if it finished. If generation stopped, preserve the question and offer **Retry**. Wait for the lifter to select it before generating another answer. Never treat an incomplete answer as a saved conclusion. An interrupted import follows its separate mandatory recovery rules.

## Checks for review

| Scenario | Passing result |
| --- | --- |
| Save the Dec 7 Arsenal unilateral low row, then pause a subsequent import on the Mar 16 unit and ask about that row. | Chat retrieves the saved Dec 7 performance, 180 lb for 13 and 12 reps, and the dated setup. Returning to Upload restores the same question. |
| Repeat on an account where the row exists only in the paused file. | Chat reports no saved match and reveals no pending entry. |
| Resume an upload twice after a host restart. | Earlier decisions persist. Only the confirmed submission changes history, once. |
| Ask “last year” and “this past year” on Dec 24, 2026. | The first covers calendar 2025. The second spans Dec 25, 2025 through Dec 24, 2026. |
| Compare the example annual answer with Trends. | All three changes agree. The Dec 15 misses, unknown bench result, and variations contribute no completed singles. |
| Ask why a plateau occurred when comparable results improved. | The assistant identifies the improvement, cites it, and avoids inventing a cause for a stall. |
| Ask about an accessory experiment mentioned only as a suggestion. | The assistant finds the discussion and identifies the missing decision or follow-through. |
| Correct a relevant set while an answer is being generated. | The reply is flagged. A new request runs only when the lifter chooses **Run again**. |
| Disable hosted inference and make the local analyst unavailable. | The verified results remain accessible. No personal information is sent to a hosted provider. |
| Ask for the last few blocks halfway through Block 6. | Compare Blocks 4–6 through today. Asking for the last three completed blocks instead returns Blocks 3–5. |
| Follow a bench query with “What about squat?” | The same dates carry over. An elbow-wrap filter drops out and the answer explains why. |
| Ask for a machine setup and then investigate a plateau. | The operator answers the lookup and routes the investigation to the analyst without a mode selector. Additional reads go through the operator. |
| Expand **Show evidence**. | The details support the concise answer with the same dates, sources, filters, and exclusions. |
| Use a configured hosted analyst with relevant profile history. | The request can include the lifter’s relevant personal data without a separate sharing prompt. Other accounts’ data stays inaccessible. |
| Reconnect during generation, after completion, and after interruption. | The first reopens the active request, the second shows the completed result, and only the third offers a manual retry. |

[Deployment and privacy](../05-running-and-validating-the-application/Deployment-and-Privacy.md) covers host configuration, credentials, and what survives a restart. [Testing and evaluation](../05-running-and-validating-the-application/Testing-and-Evaluation.md#evaluate-retrieval-and-the-answer-separately) defines repeatable checks for model and tool behavior.
