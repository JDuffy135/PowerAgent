# Exercise library

[Table of contents](../../Table-of-Contents.md) · [MVP scope](../01-product-and-user-experience/MVP-Scope.md) · Training records and their meaning · 3 of 14

The library answers two questions independently. What movement did the lifter perform? What purpose did it serve at that point in their training?

## Exercise identity and history

Each exercise has a stable identity, an editable display name, and a list of aliases. Renaming an exercise preserves its history. Keep the original wording of every logged entry so the lifter can check how a name was interpreted.

Different machines have separate exercise histories. Different grips on the same machine also have separate histories. Show the manufacturer, machine, grip, and unilateral or bilateral execution where needed to tell entries apart. Let the user supply a distinguishing label when two machines share a name.

| Example from the training log | How the library handles it |
| --- | --- |
| `LOW BAR SQUAT` and `LOW BAR SQUATS` | Both names can identify one exercise. The plural spelling preserves the same history. |
| Low-bar squat and paused low-bar squat | Keep separate exercises. The deliberate pause defines a distinct variation. |
| Megamass T-bar high rows and Megamass T-bar 45-degree handle rows | Keep separate entries for the two grips on the same machine. A request for the last high-row session retrieves that grip's performance and cues. |
| Chest pad moved from position 2 to 3 for high rows | Keep the change in the dated high-row notes. Retain the earlier setting for recall and leave the other grip's setup untouched. |
| A generic `REVERSE PEC DECK` entry and an M-Torture reverse pec deck | A missing machine name leaves the identity uncertain. If the context cannot resolve it, ask during import review before assigning the generic entry to a specific machine. |

Keep load meaning visible alongside the exercise. A total load, load per hand, load per side, added weight, and assistance have different meanings. Preserve the convention recorded for each performance. For example, zero added weight on a pull-up still describes a bodyweight effort.

A bodyweight movement and its weighted version share one identity when grip, equipment, and execution match. Normal-grip pull-ups with 0, 45, and 90 lb added belong together. A neutral grip has its own history. Preserve assistance as a distinct resistance convention and exclude assisted sets from added-load rankings. A missing grip or amount remains unknown until resolved.

Wearing straps, a belt, or elbow wraps changes the context of a set within the same exercise. Keep one overall ranking with [equipment filters](../04-analysis-and-conversation/Training-Analytics.md#equipment-context-and-filters). Different machines and grips retain their separate exercise identities.

Use the exercise's [resistance convention](../03-data-entry-and-integrity/Data-Model-and-Units.md#resistance-and-load-conventions) to guide entry. Weighted bodyweight exercises default to added load. Support equipment settings and bands, and allow a fixed-resistance exercise such as finger extensions to require no setting. Preserve the actual convention on each logged set.

The MVP does not group exercises into families or suggest related machines and grips. Revisit that possibility in a future semantic search discussion. The links to competition lifts described below serve a separate purpose.

Let the lifter [pin a preferred setup or technique cue](../04-analysis-and-conversation/Search-and-Memory.md#preferred-setup) to an exercise identity. A new machine setting in a workout changes that session’s history only. Keep the pin separate from the most recent recorded setup and from other machines or grips.

## Starter library

Give each new account a small, editable library. Limit the starter template to **two or three exercises per muscle group** across the 18 groups below. This limit applies only to initial coverage. The lifter can add any number of exercises, change assignments, and override suggested roles. Keep the template easy to revise separately from account data. Later template changes must leave existing personal libraries intact.

The following **proposed starter list** uses two examples per group. Each exercise appears once for seeding. Its placement suggests a primary target. Additional primary and secondary assignments are independent, as are exercise type and competition status.

| Muscle group | First exercise | Second exercise |
| --- | --- | --- |
| Pecs | Bench press | Incline dumbbell press |
| Front delts | Standing overhead press | Dumbbell front raise |
| Side delts | Dumbbell lateral raise | Cable lateral raise |
| Rear delts | Bent-over dumbbell reverse fly | Cable reverse fly |
| Rotator cuff | Band external rotation | Cable external rotation |
| Lats | Normal-grip pull-up | Wide-grip lat pulldown |
| Upper back | Barbell row | Chest-supported dumbbell row |
| Spinal erectors | Conventional deadlift | 45-degree back extension |
| Biceps | Dumbbell curl | Straight-bar cable curl |
| Triceps | Rope pushdown | Overhead cable triceps extension |
| Forearms | Mixed-grip barbell hold | Wrist curl |
| Core | Plank | Cable crunch |
| Quads | High-bar squat | Low-bar squat |
| Hamstrings | Romanian deadlift | Lying leg curl |
| Glutes | Sumo deadlift | Barbell hip thrust |
| Adductors | Copenhagen plank | Seated hip adduction |
| Abductors | Side-lying hip abduction | Seated hip abduction |
| Calves | Standing calf raise | Seated calf raise |

Suggest editable roles and muscle targets. For example, a mixed-grip hold can start as general strength. Apply the [competition choices](#competition-lifts-and-intended-transfer) before suggesting roles for the other squat and deadlift styles. A generic machine template must never combine histories of different equipment or grips.

## Import weight preference

Let the lifter set, change or clear an optional default weight unit for this specific exercise in their library. For example, a particular preacher curl machine may use kg in a log otherwise written in lb. Apply this preference only to eligible unmarked physical weights after resolving the identity. Keep other machines and grips independent. A correction to one set never creates a preference. Show explicit confirmation before saving a reusable default. See [weight units in text](../03-data-entry-and-integrity/Entry-Import-and-Review.md#weight-units-in-text).

## Finding and editing an exercise

Open **Exercise library** from the [workout form](../01-product-and-user-experience/User-Experience.md#enter-one-record). Search by display name or alias. Show identifying equipment and grip details in the results so the lifter can select the right entry without opening every history.

If a movement is missing, let the user create it and return to the workout with entered sets intact. A manual entry must work without model inference. During text import, show the source excerpt and suggested match when the identity is ambiguous. Let the user select an existing exercise or create a separate one. Assigning one ambiguous occurrence to a machine does not automatically make that wording a permanent alias.

The lifter can edit names, aliases, equipment details, type, muscle targets, and intended competition lift links. Suggestions must respect saved user choices. When a single session was assigned to the wrong exercise, correct that session's selection without renaming the exercise for every other session.

### Generic competition lift names

For an ambiguous heading such as `DEADLIFTS`, propose the lifter’s competition deadlift **on the workout date** and show the supporting preference. Ask once for compatible occurrences in this upload. Let the lifter review exceptions first, then confirm the remaining matches together. Offer **Save as personal alias** separately. A one-time match creates no permanent rule. If there is no applicable preference, ask for the identity without guessing a stance.

An alias points to one exercise. Explicit variations, equipment, grip, or contrary source evidence take precedence over a generic match. If a dated preference changes and conflicts with a saved alias, request review before applying it to new entries. Keep previous confirmed matches intact.

## Exercise types

An exercise can have **at most one primary type** at a time. Allow a confirmed exercise identity with its type, muscle assignments, or both still unclassified. Keep unclassified fields visible for later completion. They are outside the six types. Saving confirmed sets does not require accepting suggestions. Until classification, omit those sets only from calculations that need the missing information. The lifter's intent determines the type. The assistant can suggest a classification for an unfamiliar exercise, and the lifter can override it.

| Type | Primary purpose | Examples |
| --- | --- | --- |
| Competition lift | Maximize absolute one-rep strength in a priority movement. | Low-bar squat, bench press, conventional deadlift |
| Variation | Train a closely related compound movement that targets much of the same musculature. | Spoto press, deficit deadlift, opposite-stance deadlift |
| Accessory | Support a competition lift through shared muscles using a less specific movement. | Pushdowns for bench, leg curls for deadlift, adductor work for squat |
| General hypertrophy | Build muscle with little intended transfer to current competition lifts. | Rear-delt raises, calf raises |
| General strength | Develop a broader quality such as grip strength, core strength, or explosiveness. | Barbell holds for grip strength |
| Movement health | Prioritize movement quality or injury prevention. | External rotations, Pallof presses, band pull-aparts |

A secondary benefit does not determine the type. For example, a lifter who does face pulls primarily to grow their rear delts can choose general hypertrophy even if they also value the movement for shoulder health.

## Competition lifts and intended transfer

At [initial signup](Profile-and-Body-Tracking.md#account-setup), ask which squat and deadlift the lifter uses in competition. Each question allows one selection. Bench press is included automatically. With both answers, the initial competition list contains **exactly three exercises**.

| Squat choice | Deadlift choice | Initial competition lifts |
| --- | --- | --- |
| Low bar | Conventional | Low-bar squat, bench press, conventional deadlift |
| Low bar | Sumo | Low-bar squat, bench press, sumo deadlift |
| High bar | Conventional | High-bar squat, bench press, conventional deadlift |
| High bar | Sumo | High-bar squat, bench press, sumo deadlift |

If the lifter skips either question, leave that choice pending in Profile. Include bench press and any explicitly selected lift. Never guess the missing preference or designate both alternatives. The unselected movements remain available to log as distinct exercises outside the initial competition list.

Initial selections apply across all recorded history, including workouts imported later that predate signup. Use the same baseline when first filling a skipped choice. Preserve explicit dated changes and let the lifter correct historical roles.

Three is the initial set size after setup. The lifter can later add priorities such as overhead press or weighted pull-ups. When changing a competition preference, show the outgoing and incoming lifts and apply the [dated role change or historical correction](#changing-a-role-or-correcting-a-mistake) chosen by the lifter. Preserve separately added priorities.

When switching preferences, propose **Variation** for the outgoing exercise and **Competition lift** for the incoming one. Preview the effective dates, any alias conflicts, and affected variation and accessory links, including the incoming exercise’s former links. Let the lifter override the proposed role and keep, redirect, or end each affected link as applicable. Link changes require confirmation. Preserve other targets and earlier periods for dated switches.

Let the lifter select one or more competition lifts that a variation or accessory is intended to support. For example, the lifter can link a leg curl to both low-bar squat and conventional deadlift. It remains one accessory with one performance history. The links express the lifter's goals. They do not establish that the exercise improved either lift.

## Changing a role or correcting a mistake

Exercise type, primary and secondary muscle assignments, and links to competition lifts each support the two choices below. Preview the old and new values, the dates affected, and the settings selected. Changing one setting preserves the others.

- **Change from a date.** Apply the new values starting on the chosen date. Earlier sessions retain their previous classification. Use the workout's logged date, including for records imported later. Preserve subsequent dated changes.
- **Correct all history.** If the original classification was wrong throughout, let the user explicitly apply the selected corrections to every date. Show any dated changes this would replace.

For example, suppose sumo deadlift supported conventional deadlift until July 1, when sumo became the competition lift. A June 30 session still shows sumo as a variation, even if imported in August. A July 1 session shows it as a competition lift. Both remain in the same exercise history. Neither action changes the original wording, loads, or rep results.

## Primary and secondary muscle groups

The MVP uses a fixed list of 18 muscle groups. The lifter edits which groups an exercise targets. The group names are shared across the library and cannot be added, renamed, or removed by the user.

| Region | Selectable muscle groups |
| --- | --- |
| Chest | Pecs |
| Shoulders | Front delts, side delts, rear delts, rotator cuff |
| Back | Lats, upper back, spinal erectors |
| Arms | Biceps, triceps, forearms |
| Core | Core |
| Lower body | Quads, hamstrings, glutes, adductors, abductors, calves |

Regions organize the picker. Only the individual muscle groups are selectable. Use the same list for manual entry, import suggestions, and edits. Keep the original wording of imported notes even when it differs from the library labels.

The user identifies the muscles they primarily target and those they consider secondary contributors. Each list can contain multiple groups. A group belongs in only one list for a given classification. The lifter can adjust suggested targets to reflect their stance, technique, proportions, and goals.

For example, the lifter might mark quads, adductors, and glutes as primary for a low-bar squat and spinal erectors, upper back, core, and hamstrings as secondary. That example does not prescribe the targets of every squat variation. [Muscle volume](../04-analysis-and-conversation/Training-Analytics.md#muscle-volume) reports primary and secondary sets separately using the assignments on the workout date.

## Checks for review

| Scenario | Expected result |
| --- | --- |
| Inspect a new account, then add exercises and revise the template. | All 18 groups start with two or three choices each. The lifter can exceed that limit and keeps personal edits. |
| Confirm generic deadlifts once, then import an explicit deficit variation. | Only compatible occurrences use the match. The variation stays separate. Reuse across uploads requires a saved alias. |
| Log normal-grip pull-ups at 0 and 45 lb added and a neutral-grip set. | Two performances share the normal-grip history. The neutral-grip set remains separate. |
| Complete each of the four signup combinations above. | Each list contains bench press, exactly one squat, and exactly one deadlift. Neither alternate appears as a competition lift. |
| Skip both choices, then select high bar and sumo in Profile. | The account opens with bench press and two pending choices. Completing both selections yields exactly three competition lifts. |
| Search for a saved alias after renaming low-bar squat. | The alias finds the renamed exercise and its earlier sessions. Paused low-bar squats remain separate. |
| Change the chest pad setting for Megamass high rows. | The next setup lookup for high rows returns the updated setting. The 45-degree handle row retains its own setting and performance history. |
| Link one accessory to two competition lifts. | Both links appear on the same accessory. Editing one link leaves the other intact. |
| Change sumo deadlift to a competition lift effective July 1, then import a June session. | The June session retains its variation role. A separate **Correct all history** action previews the affected dates before applying the corrected role to both periods. |
| Move upper back from secondary to primary for one exercise. | Upper back appears once, under primary. Other exercises retain their assignments, and later suggestions respect the edit. |
| Inspect the muscle picker in manual entry and import review. | Both offer the same 18 groups, including pecs and abductors. Neither offers custom groups. |
