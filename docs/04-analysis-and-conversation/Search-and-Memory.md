# Search and memory

[Table of contents](../../Table-of-Contents.md) · [MVP scope](../01-product-and-user-experience/MVP-Scope.md) · Analysis and conversation · 11 of 14

“How did I set up the Arsenal low row last time?” calls for a dated exercise entry. “Did the accessory change we discussed help my bench?” calls for the earlier decision, evidence of what the lifter actually did, and a fresh comparison. Both answers should let the lifter inspect the evidence and correct a mistake where it originated.

## What the assistant can remember

Support five kinds of recall across conversations. Several can refer to the same source. Keep one authoritative record of each performance and link to it whenever it is used.

| Kind | Example question | Evidence to retrieve |
| --- | --- | --- |
| Recorded facts | “What did I bench on Dec 15?” | Current accepted sets, attempt outcomes, and the original session for context |
| Experiences | “When did I feel tired going into training?” | Dated reports, possible interpretations of personal wording, explicit denials, and relevant counterexamples |
| Setup and technique | “Where did I set the chest pad?” | The specific machine and grip, settings, cues, changes, and the dates they were recorded |
| Preferences | “Which deadlift was I prioritizing then?” | Dated exercise roles, profile choices, and relevant statements about the lifter’s goals |
| Past analysis | “What did we decide about my bench accessories?” | The original exchange, hypothesis, suggestion, user decision, and subsequent evidence |

Use the source appropriate to the question. A conversation records what someone said. A workout establishes what was logged. A saved preference explains intent. A calculation describes a particular selection of records. An assistant’s prior explanation remains an interpretation even when repeated in several conversations.

## Finding the right evidence

### Select eligible sources

Apply [account ownership](../03-data-entry-and-integrity/Data-Model-and-Units.md#ownership-and-identity) before retrieving or ranking results. Keep each account’s notes, conversations, interpretations, personal expressions, and cached results separate. Recheck access when opening a link or returning a delayed result. An identical file uploaded by another account supplies no evidence for this one.

For [partly resolved imports](../03-data-entry-and-integrity/Entry-Import-and-Review.md#partially-resolved-workouts), retrieve only saved portions as facts. The source may show an uncertain unit. Report confirmed reps independently and never convert the unresolved amount. A corrected date controls filtering and recency even if the original heading shows another date.

Use accepted workouts and notes, exercise identities and aliases, block goals and notes, phases, relevant profile and body records, sent messages, completed replies, and eligible memories. Respect the [import boundaries](../03-data-entry-and-integrity/Application-Services.md#import-and-review-boundaries). Draft messages, temporary files, paused reviews, and unresolved proposals stay outside the searchable training history.

Use a note that disputes a structured result as evidence of uncertainty until reviewed. Never treat an unrecognized passage or pending interpretation as a confirmed performance. A saved note may mention an unconfirmed result. For example, the Mar 16 note can match a search for “100 kg single.” Until the lifter approves the extra set, describe it as a mention and exclude it from completed bench results. A bodyweight mentioned in a workout likewise cannot supply a missing weigh-in.

### Match the question to the search

| Request | How to find the answer |
| --- | --- |
| A named exercise, machine, quoted phrase, or block | Match names, aliases, and wording. Show dates for repeated block names. Clarify when multiple machine or grip identities fit. |
| A similar experience expressed in other words | Combine keyword and semantic matches. Read the surrounding passage before interpreting it. Include relevant examples that challenge the proposed explanation. |
| The most recent performance or cue | Resolve the exercise first, then order qualifying entries by the logged date and known time. File order, upload time, and text similarity cannot establish recency. |
| A maximum, total, frequency, or progression | Use [Training analytics](Training-Analytics.md#one-calculation-for-trends-and-chat) across the full eligible selection. Retrieve notes to explain context and link the contributing records. |
| A prior discussion or decision | Search the lifter’s messages and assistant replies with speaker and date intact. Open the surrounding exchange to distinguish a question, suggestion, acceptance, or later reversal. |

For “every time I mentioned shoulder trouble,” examine the notes across the requested scope. Show which sources were searched and whether the result is a set of likely matches or a complete tally under a stated rule. A short ranked list cannot establish how often a symptom occurred. No matching notes means the search found no report.

### Combine and check matches

1. Resolve explicit constraints such as dates, exercise, machine, grip, block, phase, and equipment. Honor the selected record or chart when the lifter sends an [Ask about this](../01-product-and-user-experience/User-Experience.md#ask-about-a-selection) reference. A visible page alone adds no constraint.
2. Retrieve exact words and aliases alongside passages similar in meaning. For example, “fatigue” should find “falling asleep on my way to the gym.” Exact phrasing takes priority when the user asks for a quote.
3. Bring back enough context to identify the speaker, subject, date, and affected set or session. Keep the exercise heading and associated results available with the note. A reference to “last week” inside today’s note belongs to an earlier event.
4. Combine matches that refer to the same evidence. Preserve multiple passages when they make different points. A repeated cue copied forward or quoted again by Chat cannot establish multiple independent confirmations.
5. Read current source values and verify that each excerpt supports the claim. Show a short passage, date, identifying details, and a link to the record or message. When two interpretations remain plausible, explain the ambiguity or ask a focused question.

### Search inside Chat

Offer **Search** inside [Chat](../01-product-and-user-experience/User-Experience.md#search-and-manage-memories). Let the lifter search **Training notes**, **Conversations**, and **Saved memories** together or separately, then narrow results by date and exercise. Support keyword and semantic matches without requiring a generated answer or sending a message.

Show each result’s source type, date, matching excerpt, and exercise or conversation when applicable. Identify whether the date refers to training or discussion. Opening a result goes to the specific entry, message, or memory with its evidence. Returning restores the query and filters. Distinguish an empty result from a failed or incomplete search.

## Personal language and experience

Check what the wording describes, whether the lifter affirmed or denied it, and whether it applies to a rep, exercise, session, or longer period. Keep the lifter’s words available alongside any interpretation. The examples below come from `LiftingNotes2026.txt`.

| Source | Supported reading | Limit |
| --- | --- | --- |
| Nov 27 deadlift | The lifter explicitly reported tiredness and nearly falling asleep on the way to the gym. | The note also mentions bracing. It cannot isolate the cause of the slower single. |
| Nov 16 bench | “wasnt feeling particularly sexy” may describe low readiness. The lifter also described trouble loading the chest and back. | Fatigue is one possible reading. Do not count this as an explicit report of tiredness. |
| Nov 5 paused bench | The lifter felt fatigued despite good sleep and said the top set moved at least as well as the previous week. | Include both observations when investigating a link between fatigue and performance. |
| Sep 10 bench | “no shoulder pain at all” is an explicit denial for this exercise. | A keyword hit for “shoulder pain” must not become a positive report. |
| Dec 7 bench | The lifter described an ugly but successful 255 lb rep and said things went well afterward. | Keep the criticism attached to that rep. Neither a failed attempt nor a poor whole session follows. |
| No comment about fatigue | The experience is unknown. | Silence supplies no evidence that the lifter felt rested. |

Separate **reported**, **inferred**, and **user-corrected** interpretations in answers. If a lifter later says “I meant I couldn’t get tight, I wasn’t tired,” apply the correction to that occurrence and preserve the original note. A model’s likely interpretation cannot override the lifter’s clarification.

### Personal expressions

A clarification applies to the selected occurrence even if the lifter has made similar corrections before. Only **Remember this meaning** makes the explanation reusable in similar contexts. Keep the wording, meaning, and context editable and account-specific. Removing a saved meaning stops future generalization and leaves individual corrections intact. Even a saved meaning must respect negation and the subject of the sentence. “The rep moved sexy” and “I wasn’t feeling sexy” describe different things.

## Machine setup and technique recall

Use the exact [exercise identity](../02-training-records-and-their-meaning/Exercise-Library.md#exercise-identity-and-history). Similar wording cannot merge histories or create aliases. A saved alias can resolve a name when the dated context agrees. An unresolved proposal cannot identify a performance. Include zero and positive added loads for the same movement and grip. Preserve explicit variation names and keep different grips separate. The MVP does not need exercise families or recommendations for related machines.

For a “last time” question, distinguish the most recent performance from the most recent explicit setup instruction. If the latest session omitted settings, cite the older setting with its date and say the later setup was unrecorded. When two sessions cannot be ordered, show both candidates.

- **Dec 7 Arsenal unilateral low row.** Show zero holes visible above the chest pad selector and two below the seat selector. The lifter logged 180 lb for 13 and 12 reps. The note also calls for an explosive start and controlled negative. Keep the visible holes distinct from numbered machine settings.
- **Sep 14 Megamass T-bar high row.** The note changes the chest pad from 2 to 3 and mentions keeping 2 for another row. Preserve the change for high rows. Leave the 45-degree handle history alone unless its own evidence establishes a setting.

### Preferred setup

Let the lifter pin, edit, or unpin a preferred setup or cue for one exercise. If a later session documents a different setting, show both with dates. Answer “what did I use last time?” from the session and “what’s my preferred setup?” from the pinned choice. A one-off experiment leaves the preference intact. Changing a pin preserves the logged settings and notes.

## Conversations and remembered conclusions

Persist sent messages and replies under the owning account so a conversation can be reopened after a restart. Keep the [side panel and full-screen view](../01-product-and-user-experience/User-Experience.md#4-chat-alongside-the-data) on the same conversation. Starting a new conversation leaves prior exchanges available for relevant recall. Preserve original wording and units in older replies. Use current preferences for new answers.

Keep enough information to inspect and update a remembered conclusion.

| Information | Purpose |
| --- | --- |
| Owner, stable identity, and kind | Locate one memory and distinguish it from the underlying record or message. |
| Statement, origin, and scope | Show who said it, whether it was reported or inferred, and the exercise, time period, or situation it describes. |
| Supporting and conflicting evidence | Link the relevant messages, records, and revisions. For a comparison, preserve the measure, filters, and dates used. |
| Time and status | Distinguish when something happened from when it was discussed. Identify an active preference, earlier decision, superseded interpretation, or conclusion awaiting review. |

### What carries forward automatically

Remember explicit user preferences and decisions automatically. Keep the original statement and its scope accessible. A question, tentative idea, or assistant suggestion alone cannot establish a user decision. A remembered preference cannot change a profile field, exercise assignment, or workout.

Keep assistant hypotheses and inferred experiences available as labeled parts of their original discussions. Save an interpretation for reuse across conversations only when the lifter chooses **Remember**. Retain the inference label and supporting evidence after saving. A fresh question can still retrieve an earlier discussion as history or examine the underlying notes.

Personal expressions and pinned setups have their own controls. A one-time clarification cannot become a general rule through automatic preference capture. A preference expressed in Chat does not silently replace a pinned setup.

### Revisiting a decision

Suppose the lifter asks, “Did the accessory change we discussed help my bench?” The following is an illustrative conversation.

| Stage | Evidence | What a later answer can say |
| --- | --- | --- |
| Hypothesis | “Maybe triceps strength is limiting my bench.” | This was a possible explanation. |
| Suggestion | The assistant proposed adding pushdowns. | An option was discussed. |
| Decision | “I’ll try pushdowns twice a week next block.” | The lifter chose an experiment. |
| Follow-through | Saved workouts show which pushdowns occurred. | Report actual frequency and coverage. If none were logged, say follow-through is unverified. |
| Outcome | Comparable bench results, training volume, bodyweight, goals, and technique notes are available. | Compare the relevant periods, identify contrary evidence, and explain what remains uncertain. |

Link to the original decision and [recalculate the comparison](Training-Analytics.md#investigating-a-plateau-or-carryover) when asked. If the lifter later abandons the experiment, preserve its historical scope and stop describing it as their current plan. A change in performance alone cannot establish that the accessory caused it. No reminders, check-ins, or coaching start automatically.

## Corrections, deletion, and earlier answers

When a user challenges an answer, identify whether the problem is a recorded value, a personal interpretation, or a conclusion drawn from the evidence. Give the lifter a way to inspect the relevant source and act on that item alone.

| Action | Required effect |
| --- | --- |
| Correct a recorded value | Use the [source editor](../01-product-and-user-experience/User-Experience.md#correct-a-value). Refresh affected results and evidence. Optional single-field Chat edits retain their preview and confirmation requirements. |
| Correct a remembered conclusion | Show the existing interpretation and the correction. Use the lifter’s correction in subsequent conversations. Leave the source notes and performed results intact. |
| Delete a remembered conclusion | Remove it from active recall, search entries for saved memories, and reusable summaries. Prevent the old exchange from silently recreating it. Preserve the training records. |
| Permanently delete a source record | Follow the [deletion rules](../03-data-entry-and-integrity/Application-Services.md#permanently-delete-a-record). Remove its searchable copies, make old links unavailable, and stop using claims that depend on the missing source. A matching upload starts unselected. Only an explicit new import creates a new identity. Deletion markers are never search evidence. |
| Change evidence during a reply | Mark the reply **Potentially outdated** and offer **Run again**. Wait for the lifter to request another answer. |

Check dependencies when corrections, new records, restored fields, or deferred approvals change a period. A new best can invalidate an old comparison even when the earlier winning set was never edited. A corrected date can affect two periods. When only some evidence survives, state which parts still have support.

### When supporting evidence changes

Preserve the original conversation and flag affected saved conclusions as **Needs review**. Keep them out of current claims. On the next relevant question, identify the earlier interpretation as historical, recalculate using current sources, and show what changed. Ask before replacing a saved conclusion. If the lifter declines or leaves, keep it flagged. Leave unrelated conclusions alone. A flag alone never starts a new analysis.

For example, if a later approval makes the Mar 16 single eligible for a comparison, check whether that changes the earlier conclusion when the lifter next asks. Show the revised result even if the lifter has yet to approve replacing the saved interpretation.

### Forget a conclusion

**Forget** removes the saved conclusion while keeping the original exchange readable to the lifter. Exclude it from assistant retrieval, reusable summaries, and the history supplied when continuing that same chat. Keep a reference to the affected passage to prevent reuse without copying the forgotten conclusion into another memory. The lifter can still ask for a fresh analysis of the surviving records.

### Delete a conversation

Preview the messages and summaries to be removed, the memories that rely solely on this conversation, and any affected memories that have independent support. Require confirmation of permanent deletion. Cancellation changes nothing.

After confirmation, remove the conversation, its searchable copies and summaries, and memories supported exclusively by it. Remove links to the deleted exchange from surviving memories. A quotation or summary of the same exchange provides no independent support. Preserve training records and memories independently supported by surviving sources.

For example, deleting the only chat where the lifter chose to try pushdowns removes that remembered decision. Logged pushdown sets survive. Those sets establish that the lifter performed the exercise, but cannot establish why they chose it.

## Local retrieval and privacy

Keep the complete workflow usable locally. Use the existing SQL database for records and keyword search, with locally generated text embeddings for semantic matches. Store each embedded passage with its account, source ID, exact text version, and location in the source. Keep the text itself only in the source, and return the current source revision with each result. The index can be rebuilt from eligible sources. It has no authority to change saved history.

Update affected passages after a save, edit, approval, or deletion. Check current ownership, revision, and availability before using a match, even while an index update is pending. Rebuilding search must respect corrections and forgotten items. If semantic search is unavailable, retain exact lookups, keyword search, and calculations. Disclose reduced coverage for meaning-based questions and allow retry. Never switch to a hosted model automatically.

### Sensitive profile context

The assistant may retrieve [performance-enhancing drug history and current-use fields](../02-training-records-and-their-meaning/Profile-and-Body-Tracking.md#optional-performance-enhancing-drug-history) whenever relevant to the lifter’s training question, even if the question does not mention them explicitly. Use only the relevant information. Identify Profile as the source when it informs the answer.

For example, a question about differences between training blocks can use history that the lifter tied to those dates. A machine setup lookup has no need for it. Keep past history distinct from current status. A skipped field remains unknown. Do not infer use from a performance change, project current status onto a past period, or treat a hidden description as current after the status changes.

Under the [MVP sharing rules](Assistant-Workflows.md#model-configuration-and-personal-data), configured models may receive relevant context from all personal data categories, including these fields, without separate sharing prompts. Account isolation and the exclusions for forgotten or deleted material still apply. Per-user sharing settings in Profile are planned after the MVP.

## Checks for review

| Scenario | Passing result |
| --- | --- |
| Search for fatigue without using the word “tired.” | Nov 27 is a direct report. Nov 16 is a possible interpretation. Nov 5 provides an example of fatigue alongside maintained performance. |
| Search for shoulder pain. | Sep 10 is recognizable as a denial. A session with no comment remains unknown. |
| Recall the most recent Arsenal low row in the example log. | Dec 7 supplies the setup, 180 lb load, and 13 and 12 reps. No Megamass settings appear. |
| Ask for a year of bench results while a March note contains a pending single. | The accepted sets contribute once. The note remains discoverable and the unconfirmed single stays out of results. |
| Reopen a discussion after restarting the host. | The original exchange and dated evidence are available to its owner. A new conversation can distinguish a suggestion from follow-through. |
| Correct a fatigue interpretation, then rebuild search. | Active recall respects the correction and the original workout text survives. |
| Delete a remembered conclusion and ask about it in a fresh chat. | The assistant cannot reuse it as retained knowledge or recover it through a cached summary. The workout remains accessible. |
| Approve a previously deferred set that changes a period best. | A new answer uses the revised best even if the earlier answer never cited that set. |
| Use two accounts with identical logs and different personal meanings. | Neither account receives the other’s matches, corrections, conversation links, or personal definitions. |
| Search for Arsenal rows inside Chat with a date filter. | The lifter can open a matching note and return to the filtered results without sending a message. |
| Correct a phrase twice, then select **Remember this meaning**. | Each prior correction remains local. Only the explicit save allows reuse in a similar context. |
| Pin chest pad 3 and log a later experiment at 4. | The preferred setting stays 3. The last recorded setting is 4. Other grips retain their own settings. |
| Discuss a hypothesis and explicitly choose an experiment. | The decision is remembered automatically. The hypothesis requires **Remember** and retains its label. |
| Revisit an affected conclusion and decline its replacement. | The fresh answer uses current evidence. The prior conclusion remains flagged and the original exchange remains readable. |
| Forget a conclusion and continue the original conversation. | The lifter can read the original exchange. The assistant cannot reuse the forgotten conclusion. |
| Delete the only conversation documenting an accessory decision. | The preview identifies the decision. Confirmation removes it and the chat while preserving workouts and independently supported memories. |
| Compare blocks with relevant, dated drug history and hosted inference disabled. | The local answer can use that history without a separate request. An unrelated setup lookup omits it. No data goes to a hosted provider. |

[Assistant workflows](Assistant-Workflows.md) defines model coordination, date interpretation, and how follow-up questions reuse a selection. [Deployment and privacy](../05-running-and-validating-the-application/Deployment-and-Privacy.md#what-survives-a-restart) covers how conversations and memory controls persist across shutdowns.
