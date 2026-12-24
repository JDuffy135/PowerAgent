# Profile and body tracking

[Table of contents](../../Table-of-Contents.md) · [MVP scope](../01-product-and-user-experience/MVP-Scope.md) · Training records and their meaning · 6 of 14

Profile describes the lifter. Bodyweight, circumference, and nutrition each have a dated history. Profile reads the latest weigh-in from that history so a correction only needs to happen once. Examples below use `LiftingNotes2026.txt` and illustrative nutrition data.

## Account setup

Each login has its own profile and body history. At first login, the lifter must supply all five required inputs to complete profile setup. Prompt for the optional sections during signup, allow the lifter to skip any of them, and make them available later from [Profile](../01-product-and-user-experience/User-Experience.md#5-profile-and-display-units).

| Required input | Behavior |
| --- | --- |
| Date of birth | Store the required birth date in the backend. Calculate **age** in completed years from that date and the current date whenever Profile is read. Age updates automatically on each birthday. The user enters only their birth date. |
| Gender | Record the user's answer. Never infer it from training records. |
| Height | Accept a length with its unit. Use this height when classifying measured body proportions. |
| Bodyweight | Create the first weigh-in, defaulting its date to the signup date. Allow the lifter to correct the date if the measurement was taken earlier. |
| Preferred units | Select imperial or metric for display throughout the app. Allow individual measurements in either system. |

### Import weight unit

Keep a separate **Default import weight unit** in Profile. Initialize it to lb for the owner’s account. Let each account select lb or kg independently. Use lb as the initial fallback when no choice has been made. This setting adds no required signup field. It is the final fallback after source evidence, any confirmed exercise preference and the upload override for [unmarked physical weights in text](../03-data-entry-and-integrity/Entry-Import-and-Review.md#weight-units-in-text), including loads and dedicated weigh-ins. Changing display units has no effect on it. An override for one upload leaves the account default unchanged.

Weigh-ins, circumference and nutrition use the ordinary calendar date. The early-morning workout default has no effect on them.

### Optional background and competition preferences

| Field | Behavior |
| --- | --- |
| Lifting experience | Ask how many years the lifter has spent seriously training in the gym. Keep this self-reported value independent of birth date and imported training history. |
| Sports history | Let the lifter select multiple sports and enter years practiced for each. Preserve each duration separately, including when sports overlapped. |
| Current competition weight class | Record the class and its unit as provided. A change in scale weight does not change the declared class. |
| Competition squat and deadlift | Ask for low-bar or high-bar squat and conventional or sumo deadlift. Together with bench press these determine the [initial competition lifts](Exercise-Library.md#competition-lifts-and-intended-transfer). Skipping a choice leaves it pending. Initial choices cover historical imports. For later switches preview the outgoing role and affected links under the [dated competition rules](Exercise-Library.md#competition-lifts-and-intended-transfer). |
| General notes | Keep the lifter's own description of background, preferences, and other context. |

### Optional performance-enhancing drug history

Present the following questions independently. A skipped yes/no question stays unanswered (`null`). Never preselect **No** or infer an answer from performance or other profile fields.

| Prompt | Behavior |
| --- | --- |
| Lifetime natural? | Save an explicit Yes or No as true or false. |
| Currently on cycle? | Save an explicit Yes or No as true or false. Show an optional text box for the specific performance-enhancing drugs currently taken only when the answer is Yes. |
| Previous experience with performance-enhancing drugs | Offer a separate long-form `drug_history` field regardless of current cycle status. |

If current cycle status changes to No or is cleared, hide the current-use box and stop treating its contents as current. Leave the separate history unchanged. These answers follow the same [MVP sharing rules](../04-analysis-and-conversation/Assistant-Workflows.md#model-configuration-and-personal-data) as other profile data. Individual sharing controls in Profile are planned after the MVP.

Chat may use these answers [when relevant to a training question](../04-analysis-and-conversation/Search-and-Memory.md#sensitive-profile-context), even when the lifter does not explicitly mention drug use. Use historical context only for periods the supplied information supports. Current status alone cannot establish earlier use.

## Body proportions

Prompt separately for each measurement. Show the length input, unit, and instructions first.

- **Torso length (sitting height).** Sit upright and measure from the seat surface to the top of the head.
- **Femur length.** Measure from the bony point on the outside of the hip to the knee joint on the same side.
- **Wingspan.** Stretch both arms out to the sides and measure between the tips of the middle fingers.

For each proportion, support three paths.

1. **Measurement supplied.** Compare the measured length with standing height in the same units. Automatically assign **short**, **average**, or **long** using the rule for that proportion. Retain the measurement, display the derived category, and recalculate it when height or length changes.
2. **Measurement unavailable.** Only after the lifter selects **I don't have this measurement**, reveal the short, average, or long dropdown. Identify the answer as self-reported. A height edit leaves this selection intact.
3. **Skipped.** Leave the proportion unknown. Do not assign average by default.

A lifter can measure wingspan, select a category for femur length, and skip torso length. A later measurement replaces the manual classification with a derived one. Changing display units alone must leave the classification unchanged.

Use the same [measurement instructions and reference ranges](../03-data-entry-and-integrity/Data-Model-and-Units.md#measurement-landmarks-and-default-thresholds) during setup and later edits. In **Profile → Advanced → Body proportion thresholds**, the lifter can preview, override, and reset each range independently. Apply changes only to that account's measured proportions. Keep self-reported categories and source measurements intact.

## Recording and correcting history

Use the [Upload workflow](../01-product-and-user-experience/User-Experience.md#2-upload) to enter one record manually or import plain text on the selected tab. Each record can include notes. Forms validate the supplied fields without model inference. A mixed file can be reused on different tabs.

| Tab | Required information | What to retain |
| --- | --- | --- |
| Bodyweight | Date and weight | Optional time, the supplied weight, unit, and any context such as “before eating or drinking.” |
| Limb Measurements | Date, body site, and circumference | The supplied value, unit, side, flexed or relaxed state, and any indication that it was approximate. |
| Nutrition | Date and either calories or all three macros | Each supplied quantity and whether the calorie value was supplied or calculated. |

On a Workouts upload, a weigh-in embedded in an exercise note stays in the note. It creates no separate bodyweight record. On a Bodyweight upload, the same file cannot create workouts, nutrition entries, measurements, or phases.

Accept units per quantity. Keep original quantities, units, source excerpts, and corrections available for inspection. Use pounds for canonical weights and inches for canonical lengths and circumferences. Convert for display and round only for presentation. A unit toggle must never change a recorded measurement. Calories remain in kcal and macros in grams.

The [source editor](../03-data-entry-and-integrity/Application-Services.md#editing-and-deleting-saved-records) can restore an earlier field value as a new correction or permanently delete a dated entry after confirmation. Deleting a measurement reported for both sides removes the shared observation. Separately recorded left and right observations remain independently editable and deletable.

## Bodyweight

### Current weight

Allow multiple weigh-ins per date with an optional time. Show the latest reading in Profile with its date, time when known, and a link to [correct the source](../01-product-and-user-experience/User-Experience.md#correct-a-value). If there are no readings, offer **Add weigh-in**.

Use the latest date, then the latest known reading on that date. For example, a 152.4 lb evening reading follows a 149.2 lb morning reading. Both remain in Trends. When times are missing or tied and the order is ambiguous, ask which reading came last. Do not infer chronology from file order or edit time. Reevaluate current weight after imports, corrections, restorations, and deletions. Deleting the latest weigh-in reveals the latest remaining reading or **Add weigh-in** if none remain.

For example, import a June 17 weigh-in after a July 17 weigh-in. July 17 remains current. If the July date is corrected to June 16 and these are the only two entries, Profile now shows June 17. Both points remain available in Trends.

### Bodyweight imports

Extract only explicit, confirmed bodyweight entries. Ignore workout narratives entirely for this purpose, even when the lifter names a precise value and date. Do not offer those mentions as proposed weigh-ins.

For a confirmed reading with a known month and year but no day, use the **first day of that month** if there is no weigh-in on that date. Retain the source's month-level precision and mark the day as defaulted so the user can inspect it. The saved entry participates in Trends and current-weight selection.

An explicitly dated first-of-month reading takes priority over a month-only entry in the same file, regardless of row order. If any reading already occupies the first day, skip the month-only entry. Do not overwrite, append another reading, or shift it to a later day. This exception does not restrict multiple explicitly dated weigh-ins. If the month or year cannot be established, request clarification before assigning a date.

| Source in the 2026 log | Bodyweight import result |
| --- | --- |
| `JAN: 138.4` in the monthly weight section | Use Jan 1, 2026 for 138.4 lb if that date is free. Reimporting the same monthly entry adds nothing. |
| `JUL: 147.2 (-2.8)` | Apply the July 1 rule to 147.2 lb. The change of −2.8 lb is not another reading. |
| Comments about a peak weight and the mini cut's approximate start and end weights | Do not turn commentary or estimates into additional entries. |
| June 17 workout note reporting 150.6 lb that morning | Ignore the weight during extraction. Keep the original note when importing workouts. |
| Dec 15 meet reflection mentioning yesterday's 148 lb and today's guessed weight | Ignore both. Neither appears as a dedicated bodyweight entry. |
| Initial July goal of 151–154 lb | Ignore the target range. |

## Limb and body measurements

The **Limb Measurements** tab tracks circumference by date and site. A lifter may also create and reuse custom sites. A femur length belongs under body proportions, while a thigh circumference belongs here.

| Region | Predefined sites |
| --- | --- |
| Upper body | Neck, shoulders, chest, upper arms, forearms, wrists |
| Midsection | Waist, hips |
| Lower body | Thighs, calves, ankles |

For applicable sites, allow independent left and right values on the same date. Track **flexed** and **relaxed** measurements separately for each site and side. Leave unspecified conditions unknown. In Trends, compare like measurements and identify missing context instead of silently treating unspecified readings as relaxed.

Retain whether the lifter specified left, right, both sides, or no side. A single measurement reported for both arms is evidence of one shared reading. It does not establish two independently measured values.

| Site as logged | Jan 14, 2026 | Mar 27, 2026 | Detail to preserve |
| --- | --- | --- | --- |
| Arms | 14.125 in | 15 in | Both sides on both dates |
| Chest | ~37 in | ~38 in | Both approximate |
| Legs | ~22.125 in | ~23.5 in | Approximate, no side specified |
| Waist | ~30 in | ~32 in | Both approximate |

Retain the source label when its anatomical meaning is unclear. “Legs” alone does not specify where the tape was placed. Ask before mapping it to thighs or calves, or let the lifter keep a custom site. A site missing on one date remains a gap.

For these two dates, the recorded arm circumference increased by 0.875 in. The waist readings suggest an increase of about 2 in. Preserve that difference in precision in charts and replies. Circumference alone cannot tell the lifter how much of a change came from muscle gain.

## Nutrition

Record **one daily nutrition summary per date**. If a new entry conflicts with an existing total, show both and let the lifter keep or correct the existing summary. Never add two daily summaries together. The MVP does not track individual meals.

The available quantities are `calories_consumed` in kcal and `protein_grams`, `carb_grams`, and `fat_grams` in grams. Keep missing values distinct from explicit zeros.

When calories are absent and all three macros are supplied, calculate and label the result **Estimated**.

`estimated kcal = 4 × protein_grams + 4 × carb_grams + 9 × fat_grams`

| Entered calories | Protein / carbs / fat in grams | Result |
| --- | --- | --- |
| 2,200 kcal | All blank | Keep 2,200 kcal. Macros remain unknown. |
| 2,200 kcal | 150 / 250 / 60 | Keep 2,200 kcal and all three macros even though the formula yields 2,140 kcal. |
| Blank | 150 / 250 / 60 | Show 2,140 kcal as estimated. |
| Blank | 150 / 250 / 0 | Show 1,600 kcal as estimated. Zero fat is supplied. |
| Blank | 150 / 250 / blank | Request calories or fat grams before treating the record as complete. |

When a macro changes, refresh a calculated estimate. If the lifter supplied calories, retain that value. If the lifter clears supplied calories while all three macros remain, switch to the labeled estimate. Never infer intake from a qualitative note such as “ate extra carbs.”

## Trends and comparisons

Use the dates of the underlying records to compare [training blocks and phases](Training-Blocks-and-Phases.md#comparing-periods). Body records need no program week, day, or block assignment. A retrospective answer should cite weigh-ins from the period being discussed. Today's profile weight is not a substitute for a missing historical measurement.

For the June 19–July 17 mini cut, a confirmed July monthly reading may appear on July 1 with its defaulted date identified. The approximate endpoint weights in commentary do not supply two more chart points. Show gaps between readings and make the original units and notes accessible from the results.

## Checks for review

| Scenario | Passing result |
| --- | --- |
| Attempt first-time setup with a missing, invalid, or future date of birth. | Setup stays incomplete until the lifter supplies a valid birth date. |
| Complete first-time setup with just the five required inputs. | Age and the initial weigh-in appear in Profile. Unanswered optional fields remain unknown. No unanswered drug question becomes false. |
| Enter a birth date, four years of lifting, and two sports practiced for different lengths of time. | A birthday changes only the derived age. Each experience value remains independent. |
| Select Yes for current cycle, enter a description, then select No. | The current-use field disappears. Its content no longer describes current use. The separate history stays intact. |
| Enter one measured proportion, one self-assessed category, and leave the third blank. | Only the measured category is recalculated after a height edit. |
| Import a January summary when Jan 1 already has a reading. | The existing entry is unchanged. No additional January point appears. |
| Record unequal left and right flexed arm measurements, then enter a relaxed left measurement. | The three observations are independently retrievable with their site, side, and condition. |
| Correct a daily macro total with estimated calories. | The estimate refreshes on the same date. A separately supplied calorie value would remain unchanged. |
