import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import { setTimeout as delay } from "node:timers/promises";
import { within, waitFor } from "@testing-library/dom";
import userEvent from "@testing-library/user-event";
import { JSDOM } from "jsdom";

const bundle = readFileSync("dist/app.js", "utf8");
const alpha = { username: "alpha", setupComplete: true, recordTypes: ["workouts"] };
const beta = { username: "beta", setupComplete: true, recordTypes: [] };
const profile = {
  today: "2026-12-24", signup_date: "2026-12-23", revision: null, setup_complete: false,
  birth_date: null, age: null, gender: null, height: null, height_display: null,
  display_units: null, import_weight_unit: "lb", background: {}, proportions: {}, thresholds: {},
  defaults: { torso: { lower: "51", upper: "54" }, femur: { lower: "23.2", upper: "24.2" },
    wingspan: { lower: "98", upper: "103" } },
  classifications: {}, proportion_displays: {}, weight_class_display: null,
  squat: null, deadlift: null, competition_lifts: [], current_weight: null, weight_ambiguous: false,
};

async function render(t, initial, profileWrite, exerciseRequest, periodRequest, workoutRequest, bodyRequest, sourceRequest,
  modelRequest, importRequest) {
  const { window } = new JSDOM(readFileSync("index.html"), {
    url: "https://localhost/", runScripts: "outside-only", pretendToBeVisual: true,
  });
  t.after(() => window.close());
  window.TextDecoder = TextDecoder;
  const doc = window.document;
  const ui = within(doc.body);
  const user = userEvent.setup({ document: doc });
  const requests = [];
  let session = initial;
  let channel;
  window.BroadcastChannel = class {
    constructor() { channel = this; }
    postMessage() {}
  };
  const bodyOptions = { today: "2026-12-24", display_units: "imperial",
    sites: [{ name: "Upper arms", bilateral: true }] };
  window.fetch = async (url, options) => {
    requests.push(url);
    if (url === "/api/imports" && !importRequest) return Response.json([]);
    if (url.startsWith("/api/imports")) return importRequest(url, options);
    if (url === "/api/profile") return Response.json({ ...profile, setup_complete: session.setupComplete });
    if (url === "/api/profile/preview") return Response.json({});
    if (url === "/api/profile/setup") return profileWrite(options, next => { session = next; });
    if (url.startsWith("/api/exercises")) return exerciseRequest(url, options);
    if (url.startsWith("/api/periods")) return periodRequest(url, options);
    if (url.startsWith("/api/workouts")) return workoutRequest(url, options);
    if (url === "/api/body-entry/form") return Response.json(bodyOptions);
    if (url.startsWith("/api/body-entry/")) return bodyRequest(url.split("/").at(-1), JSON.parse(options.body));
    if (url.startsWith("/api/sources")) return sourceRequest(url, options);
    if (url.startsWith("/api/auth/models/")) return modelRequest(url, options, next => { session = next; });
    if (url === "/api/auth/logout") {
      session = null;
      return Response.json({ ok: true });
    }
    assert.equal(url, "/api/auth/session");
    const current = await session;
    if (current instanceof Response) return current;
    return current ? Response.json(current) : Response.json({}, { status: 401 });
  };
  await delay(0);
  window.eval(bundle);
  return {
    window, doc, ui, user, requests,
    button: name => ui.getByRole("button", { name }),
    heading: name => ui.findByRole("heading", { name }),
    respondWith(next) { session = next; },
    refresh(next, switched = false) {
      session = next;
      if (switched) channel.onmessage();
      else window.dispatchEvent(new window.Event("focus"));
    },
  };
}

test("an active account sees and dismisses a hosted change while manual navigation stays available", async t => {
  const analyst = { mode: "hosted", provider: "openai", model: "synthetic-analyst" };
  const status = {
    operator: { mode: "local", provider: "ollama", model: "synthetic-operator", status: "unavailable" },
    analyst: { ...analyst, status: "credentials_missing" },
    embedding: { mode: "local", provider: "ollama", model: "synthetic-embedding", status: "unavailable" },
  };
  const app = await render(t, alpha, undefined, undefined, undefined, undefined, undefined, undefined,
    (url, options, setSession) => {
      assert.equal(options.headers["X-PowerAgent-Account"], "alpha");
      if (url.endsWith("/status")) return Response.json(status);
      assert.equal(url, "/api/auth/models/notices/new-config/dismiss");
      assert.equal(options.headers["X-PowerAgent"], "1");
      setSession(alpha);
      return Response.json({ ok: true });
    });
  await app.heading("Trends");
  assert.ok(!app.ui.queryByRole("heading", { name: "Model configuration changed" }));
  app.refresh({ ...alpha, modelNotices: [{ id: "new-config", roles: { analyst } }] });
  await app.heading("Model configuration changed");
  await app.user.click(app.button("View model status"));
  await app.heading("Model status");
  await app.ui.findByText(/synthetic-operator · Provider unavailable/);
  await app.ui.findByText(/synthetic-analyst · Provider credentials missing/);
  await app.user.click(app.button("Upload"));
  await app.heading("Upload");
  assert.ok(app.button("New workout"));
  await app.user.click(app.button("Dismiss notice"));
  await waitFor(() => assert.ok(!app.ui.queryByRole("heading", { name: "Model configuration changed" })), { container: app.doc });
  app.refresh(beta, true);
  await app.ui.findByText("B", { selector: "button" });
  assert.ok(!app.ui.queryByRole("heading", { name: "Model status" }));
  assert.ok(!app.ui.queryByRole("heading", { name: "Model configuration changed" }));
});

test("setup completion opens Upload once, returning history opens Trends", async t => {
  const weighed = { ...alpha, recordTypes: ["bodyweight"] };
  const submissions = [];
  const setup = await render(t, { ...alpha, setupComplete: false, recordTypes: [] }, (options, setSession) => {
    assert.equal(options.headers["X-PowerAgent-Account"], "alpha");
    assert.equal(options.headers["X-PowerAgent"], "1");
    submissions.push(JSON.parse(options.body));
    setSession(weighed);
    if (submissions.length === 1) throw Error("Response lost");
    return Response.json({ setup_complete: true });
  });
  await setup.heading("Profile setup");
  assert.equal(setup.ui.queryByRole("navigation"), null);
  const { ui, user } = setup;
  await ui.findByLabelText("Date of birth");
  await user.type(ui.getByLabelText("Date of birth"), "1999-07-02");
  await user.type(ui.getByLabelText("Gender"), "Synthetic response");
  await user.type(ui.getByLabelText("Height", { exact: true }), "180");
  await user.selectOptions(ui.getByLabelText("Height unit"), "cm");
  await user.type(ui.getByLabelText("Initial bodyweight", { exact: true }), "92.5");
  await user.selectOptions(ui.getByLabelText("Initial bodyweight unit"), "kg");
  await user.selectOptions(ui.getByLabelText("Preferred units"), "imperial");
  assert.equal(ui.getByLabelText("Weigh-in date").value, "2026-12-23");
  await user.click(ui.getByText("Performance-enhancing drug history", { selector: "summary" }));
  assert.ok(!ui.queryByLabelText("Drugs currently taken"));
  await user.selectOptions(ui.getByLabelText("Currently on cycle?"), "true");
  await user.type(ui.getByLabelText("Drugs currently taken"), "Synthetic current");
  await user.selectOptions(ui.getByLabelText("Currently on cycle?"), "");
  assert.ok(!ui.queryByLabelText("Drugs currently taken"));
  await user.click(ui.getByText("Body proportions", { selector: "summary" }));
  const femur = within(ui.getByRole("group", { name: "Femur length" }));
  assert.ok(!femur.queryByLabelText("Self-reported category"));
  await user.click(femur.getByRole("checkbox"));
  await user.selectOptions(femur.getByLabelText("Self-reported category"), "short");
  await user.click(ui.getByText("Competition preferences", { selector: "summary" }));
  await user.selectOptions(ui.getByLabelText("Competition squat"), "high_bar");
  await user.selectOptions(ui.getByLabelText("Competition deadlift"), "sumo");
  assert.ok(ui.getByText("High-bar squat · Bench press · Sumo deadlift"));
  await user.click(setup.button("Complete setup"));
  await ui.findByRole("alert");
  assert.equal(ui.getByLabelText("Gender").value, "Synthetic response");
  await user.click(setup.button("Complete setup"));
  await setup.heading("Upload");
  assert.equal(setup.doc.activeElement.textContent, "Upload");
  assert.deepEqual(submissions[0], submissions[1]);
  assert.equal(submissions[0].background.lifetime_natural, null);
  assert.equal(submissions[0].background.on_cycle, null);
  assert.equal(submissions[0].initial_weight.unit, "kg");
  assert.equal(submissions[0].background.current_drugs, null);
  assert.equal(submissions[0].proportions.femur.self_reported, "short");
  assert.equal(submissions[0].squat, "high_bar");
  assert.equal(submissions[0].deadlift, "sumo");
  setup.refresh(weighed);
  await delay(30);
  assert.equal(setup.button("Upload").getAttribute("aria-current"), "page");
  const returning = await render(t, weighed);
  await returning.heading("Trends");
  assert.equal(returning.ui.getByRole("combobox", { name: "Record type" }).value, "bodyweight");
  const fresh = await render(t, beta);
  await fresh.heading("Upload");
});

test("keyboard navigation, filters, Upload selections and independent Chat drafts", async t => {
  const { user, doc, heading, button, ui, requests } = await render(t, alpha);
  await heading("Trends");
  await user.tab();
  assert.ok(doc.activeElement === button("Upload"));
  await user.keyboard("{Enter}");
  await heading("Upload");
  await delay(25);
  assert.equal(doc.activeElement.textContent, "Upload");
  await user.click(button("Nutrition"));
  await user.click(button("Import text file"));
  await user.click(button("Trends"));
  await user.selectOptions(ui.getByLabelText("Date range"), "Last 28 days");
  await user.click(button("Open chat panel"));
  await user.type(ui.getByLabelText("Draft question"), "First draft");
  await user.click(button("New conversation"));
  await user.type(ui.getByLabelText("Draft question"), "Second draft");
  await user.click(button("Expand to full screen"));
  assert.equal(button("Chat").getAttribute("aria-current"), "page");
  assert.equal(ui.getByLabelText("Draft question").value, "Second draft");
  await user.selectOptions(ui.getByLabelText("Conversation"), "0");
  assert.equal(ui.getByLabelText("Draft question").value, "First draft");
  await user.click(button("Return to panel"));
  assert.equal(ui.getByLabelText("Date range").value, "Last 28 days");
  await user.click(button("Upload"));
  assert.equal(button("Nutrition").getAttribute("aria-pressed"), "true");
  assert.equal(button("Import text file").getAttribute("aria-pressed"), "true");
  assert.equal(ui.getByLabelText("Draft question").value, "First draft");
  await user.click(button("Profile"));
  assert.ok(ui.getByText("Signed in as alpha"));
  await user.keyboard("{Escape}");
  assert.ok(doc.activeElement === button("Profile"));
  await user.keyboard("{Enter}{Tab}{Enter}");
  await heading("Profile");
  await user.keyboard("{Escape}");
  await delay(30);
  assert.ok(doc.activeElement === button("Open chat panel"));
  await user.keyboard("{Enter}");
  assert.equal(ui.getByLabelText("Draft question").value, "First draft");
  assert.ok(requests.every(url => ["/api/auth/session", "/api/profile", "/api/body-entry/form", "/api/imports"].includes(url)));
});

test("loading, failure, retry and empty history stay distinct", async t => {
  const pending = Promise.withResolvers();
  const { heading, button, ui, user, respondWith } = await render(t, pending.promise);
  assert.equal((await ui.findByRole("status")).textContent, "Checking session…");
  pending.resolve(new Response(null, { status: 503 }));
  await heading("Connection lost");
  assert.ok(ui.getByRole("alert"));
  assert.doesNotMatch(ui.getByRole("main").textContent, /No records/);
  respondWith(beta);
  await user.click(button("Check session"));
  await heading("Upload");
  await user.click(button("Trends"));
  await user.selectOptions(ui.getByRole("combobox", { name: "Record type" }), "measurements");
  assert.match(ui.getByRole("status").textContent, /No limb measurements/);
  await user.click(button("Go to Upload · Limb Measurements"));
  assert.equal(button("Limb Measurements").getAttribute("aria-pressed"), "true");
});

test("session change clears private state and rejects a late response", async t => {
  const { window, user, heading, button, ui, refresh } = await render(t, alpha);
  await heading("Trends");
  await user.selectOptions(ui.getByLabelText("Date range"), "Last 12 months");
  await user.click(button("Chat"));
  await user.type(ui.getByLabelText("Draft question"), "Private draft");
  refresh(new Response(null, { status: 503 }));
  await heading("Connection lost");
  assert.ok(!ui.queryByRole("textbox"));
  refresh(alpha);
  await heading("Chat");
  assert.equal(ui.getByLabelText("Draft question").value, "Private draft");
  const stale = Promise.withResolvers();
  refresh(stale.promise);
  await user.click(button("Profile"));
  window.confirm = () => false;
  await user.click(button("Sign out"));
  assert.equal(ui.getByLabelText("Draft question").value, "Private draft");
  window.confirm = () => true;
  await user.click(button("Sign out"));
  await heading("Sign in");
  refresh(beta, true);
  await heading("Upload");
  stale.resolve(alpha);
  await delay(30);
  await user.click(button("Profile"));
  assert.ok(ui.getByText("Signed in as beta"));
  await user.click(button("Trends"));
  assert.equal(ui.getByLabelText("Date range").value, "All dates");
  await user.click(button("Chat"));
  assert.equal(ui.getByLabelText("Draft question").value, "");
  await user.type(ui.getByLabelText("Draft question"), "Another draft");
  refresh(null);
  await heading("Sign in");
  assert.ok(!window.document.querySelector("textarea"));
  assert.equal(window.localStorage.length + window.sessionStorage.length, 0);
});


test("exercise library shows grip identities and confirms a dated switch with an explicit link decision", async t => {
  const bench = { id: "bench", name: "Bench press", starter_key: "bench", type: "competition", aliases: [] };
  const sumo = { id: "sumo", name: "Sumo deadlift", starter_key: "sumo", type: "competition", aliases: [] };
  const conventional = { id: "conventional", name: "Conventional deadlift", starter_key: "conventional",
    type: "variation", aliases: [] };
  const high = { id: "high", name: "T-bar row", manufacturer: "Synthetic",
    machine: "T-bar", grip: "High", aliases: ["High row"] };
  const angled = { ...high, id: "angled", grip: "45-degree", aliases: [] };
  const writes = [];
  const { ui, user, button, heading } = await render(t, { ...alpha, recordTypes: [] }, undefined, (url, options) => {
    assert.equal(options.headers["X-PowerAgent-Account"], "alpha");
    if (url === "/api/exercises") return Response.json({
      today: "2026-12-24", exercises: [bench, sumo, conventional, high, angled],
      preferences: [{ ...sumo, slot: "deadlift" }],
    });
    const body = JSON.parse(options.body);
    writes.push({ url, body });
    if (url.endsWith("/preview")) return Response.json({
      revision: 4, from: body.effective_on, outgoing: sumo.name, incoming: conventional.name,
      redirect_targets: [bench, conventional], alias_conflicts: ["DEADLIFTS"],
      changes: [{ exercise_name: sumo.name, setting: "type", from: body.effective_on,
        before: "competition", after: "variation", workout_dates: ["2026-08-01"], replaces: [] }],
      links: [{ exercise_id: "leg-curl", target_id: "sumo", exercise_name: "Leg curl", target_name: sumo.name,
        from: body.effective_on, until: null, replaces: [] }],
    });
    return Response.json({ ok: true });
  });
  await heading("Upload");
  await user.click(button("Exercise library"));
  await heading("Exercise library");
  const search = await ui.findByLabelText("Search by name or alias");
  await user.type(search, "t-bar");
  assert.ok(button(/T-bar row.*High/));
  assert.ok(button(/T-bar row.*45-degree/));
  await user.clear(search);
  await user.type(search, "high row");
  assert.ok(button(/T-bar row.*High/));
  assert.ok(!ui.queryByRole("button", { name: /45-degree/ }));
  await user.click(button("Manage competition preferences"));
  await user.selectOptions(ui.getByLabelText("Preference to switch"), "deadlift");
  await user.selectOptions(ui.getByLabelText("Incoming competition exercise"), "conventional");
  await user.clear(ui.getByLabelText("Effective date"));
  await user.type(ui.getByLabelText("Effective date"), "2026-07-01");
  await user.click(button("Preview change"));
  assert.ok(await ui.findByText(/Aliases requiring review.*DEADLIFTS/));
  assert.ok(ui.getByText(/Workout dates.*2026-08-01/));
  await user.click(button("Confirm change"));
  assert.equal(writes.length, 1);
  await user.selectOptions(ui.getByLabelText("Leg curl → Sumo deadlift"), "conventional");
  await user.click(button("Confirm change"));
  assert.equal((await ui.findByRole("status", { name: "" })).textContent, "Exercise library saved.");
  assert.deepEqual(writes[1], {
    url: "/api/exercises/competition/confirm",
    body: { ...writes[0].body, revision: 4, links: [
      { exercise_id: "leg-curl", target_id: "sumo", action: "redirect", redirect_to: "conventional" },
    ] },
  });
});

test("retrying a new exercise reuses the same creation key", async t => {
  const exercise = { id: "new-row", name: "Cable row", aliases: [], resistance: "weight", grip: "Neutral",
    muscles: { primary: [], secondary: [] }, links: [], on: "2026-12-24" };
  const submissions = [];
  const { ui, user, button, heading } = await render(t, { ...alpha, recordTypes: [] }, undefined, (url, options) => {
    if (options.method === "POST") {
      submissions.push(JSON.parse(options.body));
      if (submissions.length === 1) return Response.json({ detail: "Save unconfirmed." }, { status: 503 });
      return Response.json({ id: exercise.id });
    }
    if (url.endsWith(exercise.id)) return Response.json(exercise);
    return Response.json({ today: "2026-12-24", exercises: [], preferences: [] });
  });
  await heading("Upload");
  await user.click(button("Exercise library"));
  await user.click(await ui.findByRole("button", { name: "Add exercise" }));
  await user.type(ui.getByLabelText("Name", { exact: true }), exercise.name);
  await user.type(ui.getByLabelText("Grip"), exercise.grip);
  await user.selectOptions(ui.getByLabelText("Resistance"), "weight");
  await user.click(button("Save exercise"));
  await ui.findByText("Save unconfirmed.");
  assert.equal(ui.getByLabelText("Grip").value, exercise.grip);
  await user.click(button("Save exercise"));
  await heading(exercise.name);
  assert.equal(submissions.length, 2);
  assert.match(submissions[0].creation_key, /^[a-f0-9-]{36}$/);
  assert.deepEqual(submissions[0], submissions[1]);
});


test("closing a block previews displaced workouts before confirming explicit unassignment", async t => {
  let block = { id: "block", revision: 1, name: "Strength", starts_on: "2026-07-01", ends_on: null,
    notes: null, goal: "Practice", status: "ongoing", first_workout: "2026-07-02", last_workout: "2026-07-16" };
  const workout = { id: "workout", revision: 4, description: "w3d4-5", logged_on: "2026-07-16",
    block_id: block.id, block_name: block.name, week: 3, days: [4, 5], explicitly_unassigned: false };
  const operations = [];
  const { ui, user, button, heading } = await render(t, { ...alpha, recordTypes: [] }, undefined, undefined,
    (url, options) => {
      assert.equal(options.headers["X-PowerAgent-Account"], "alpha");
      if (url === "/api/periods") return Response.json({ today: "2026-12-25", blocks: [block], phases: [] });
      const body = JSON.parse(options.body);
      operations.push({ url, body });
      if (url.endsWith("/preview")) return Response.json({
        ready: Boolean(body.decisions?.length), token: body.decisions?.length ? "reviewed" : "draft",
        before: block, after: { ...block, ends_on: body.ends_on }, displaced: [workout],
      });
      block = { ...block, ends_on: body.draft.ends_on, status: "completed", revision: 2 };
      return Response.json(block);
    });
  await heading("Upload");
  await user.click(button("Manage blocks"));
  await heading("Training periods");
  async function preview() {
    await user.click(await ui.findByRole("button", { name: "Strength · 2026-07-01 onward" }));
    await user.type(ui.getByLabelText("End date"), "2026-07-15");
    await user.click(button("Preview changes"));
    await ui.findByText(/These workouts would fall outside/);
    assert.ok(ui.getByText("Strength · Week 3 · Days 4, 5"));
  }
  await preview();
  await user.click(button("Cancel"));
  assert.equal(operations.length, 1);
  assert.equal(block.ends_on, null);
  await preview();
  await user.selectOptions(ui.getByLabelText("New assignment"), "unassigned");
  await user.click(button("Review assignments"));
  await ui.findByText(/w3d4-5 → Explicitly unassigned/);
  await user.click(button("Confirm save"));
  await ui.findByText("Changes saved.");
  assert.equal(operations.length, 4);
  assert.equal(operations[3].body.token, "reviewed");
  assert.deepEqual(operations[3].body.draft.decisions,
    [{ workout_id: workout.id, block_id: null, week: null, days: [] }]);
  assert.ok(await ui.findByRole("button", { name: "Strength · 2026-07-01 to 2026-07-15" }));
});

test("Trends compares overlapping phases and retains each period's workout source", async t => {
  const first = { id: "first", name: "Mini cut", starts_on: "2026-07-01", ends_on: "2026-07-20", status: "completed" };
  const second = { id: "second", name: "Meet prep", starts_on: "2026-07-15", ends_on: null, status: "ongoing" };
  const workout = { id: "workout", logged_on: "2026-07-17", description: "Synthetic session",
    block_id: "block", block_name: "Strength", week: 2, days: [3], explicitly_unassigned: false };
  const { ui, user, button, heading } = await render(t, alpha, undefined, undefined, (url, options) => {
    assert.equal(options.method, undefined);
    if (url === "/api/periods") return Response.json({ today: "2026-12-25", blocks: [], phases: [first, second] });
    const period = url.includes("first") ? first : second;
    assert.match(url, /coverage\?scope=calendar$/);
    return Response.json({ period, kind: "phases", scope: "calendar", elapsed_through: period.ends_on ?? "2026-12-25",
      training_dates: 1, program_days: 1,
      counts: { workouts: { count: 1, first: "2026-07-17", last: "2026-07-17" },
        bodyweight: { count: 0 }, nutrition: { count: 0 }, measurements: { count: 0 } },
      records: { workouts: [workout], bodyweight: [], nutrition: [], measurements: [] },
    });
  });
  await heading("Trends");
  await user.click(button("Compare training periods"));
  await heading("Training periods");
  const primary = within(await ui.findByRole("group", { name: "First period" }));
  const additional = within(ui.getByRole("group", { name: "Second period (optional)" }));
  await user.selectOptions(primary.getByLabelText("Period"), "phases/first");
  await user.selectOptions(additional.getByLabelText("Period"), "phases/second");
  await user.click(button("Show coverage"));
  await heading("Mini cut");
  await heading("Meet prep");
  assert.ok(ui.getByText(/Ongoing through today.*Elapsed through 2026-12-25/));
  for (const summary of ui.getAllByText("Workout sources", { selector: "summary" })) await user.click(summary);
  assert.equal(ui.getAllByRole("button", { name: "2026-07-17 · Synthetic session" }).length, 2);
  assert.equal(ui.getAllByText("Strength · Week 2 · Day 3").length, 2);
});


test("manual workout keeps the explicit date and circuit results through library navigation and shared-date review", async t => {
  const base = { aliases: [], resistance: "fixed", type: "strength", bodyweight: false };
  const exercises = ["Wrist roller", "Finger extensions", "Grip trainer"].map((name, index) =>
    ({ ...base, id: String(index + 1), name }));
  const operations = [];
  const { ui, user, button, heading, doc } = await render(t, { ...alpha, recordTypes: [] },
    undefined, () => Response.json({ exercises, preferences: [], today: "2026-12-25" }),
    url => {
      if (url.endsWith("/saved-workout")) return Response.json({ id: "saved-workout", revision: 3,
        description: "Existing ride", logged_on: "2026-12-23", days: [] });
      if (url.endsWith("/workouts")) return Response.json([]);
      return Response.json({ today: "2026-12-25", blocks: [], phases: [] });
    },
    (url, options) => {
      assert.equal(options.headers["X-PowerAgent-Account"], "alpha");
      if (url.startsWith("/api/workouts/form")) return Response.json({
        today: "2026-12-25", proposed_date: "2026-12-24", display_units: "imperial", blocks: [], exercises,
      });
      const draft = JSON.parse(options.body);
      operations.push({ url, draft });
      const shared = [{ id: "saved-workout", revision: 3, description: "Existing ride",
        logged_on: "2026-12-23", started_at: "18:00", activities: ["Bicycle"], durations: ["29:30"] }];
      if (url.endsWith("/preview") && !draft.shared_date_review.length)
        return Response.json({ ready: false, stage: "dates", shared });
      if (url.endsWith("/preview"))
        return Response.json({ ready: true, stage: "review", token: "confirmed", shared,
          entries: [{ kind: "circuit", members: exercises.map(item => ({ name: item.name, sets: [{}] })) }] });
      return Response.json({ id: "new-workout", logged_on: draft.draft.logged_on, description: draft.draft.description });
    });
  await heading("Upload");
  await user.click(button("New workout"));
  const date = await ui.findByLabelText("Workout date");
  assert.equal(date.value, "2026-12-24");
  await user.clear(date);
  await user.type(date, "2026-12-23");
  await user.type(ui.getByLabelText("Description"), "Synthetic circuit");
  await user.click(button("Add circuit"));
  await user.click(button("Add exercise to group"));
  const members = [...doc.querySelectorAll(".workout-activity")];
  for (const [index, card] of members.entries()) {
    const fields = within(card);
    await user.selectOptions(fields.getByLabelText("Exercise", { exact: true }), exercises[index].id);
    await user.type(fields.getByLabelText("Reported reps"), ["3", "25", "5"][index]);
    if (index === 2) {
      await user.clear(fields.getByLabelText("Round"));
      await user.type(fields.getByLabelText("Round"), "3");
    }
  }
  await user.click(within(members[1]).getByRole("button", { name: "Move member 2 up" }));
  assert.equal(doc.querySelector(".workout-activity legend").textContent, "Finger extensions");
  const first = within(doc.querySelector(".workout-activity"));
  assert.equal(first.getByLabelText("Reported reps").value, "25");
  assert.equal(first.queryByLabelText("Load"), null);
  await user.click(first.getByRole("button", { name: "Exercise library" }));
  await heading("Exercise library");
  await user.click(button("Return to workout"));
  assert.equal(ui.getByLabelText("Workout date").value, "2026-12-23");
  assert.equal(within(doc.querySelector(".workout-activity")).getByLabelText("Reported reps").value, "25");

  await user.click(button("Review workout"));
  await heading("Check workout dates");
  assert.ok(ui.getByText(/Existing ride.*2026-12-23/));
  assert.ok(ui.getByText("Bicycle · 29:30"));
  assert.equal(operations.length, 1);
  await user.click(button("Edit saved workout date"));
  await heading("Training periods");
  await heading("2026-12-23 · Existing ride");
  await user.click(button("Return to workout"));
  await user.click(button("Review workout"));
  await heading("Check workout dates");
  await user.click(button("Confirm same date"));
  await heading("Review workout");
  await user.click(button("Save workout"));
  await ui.findByText("Workout saved · 2026-12-23");
  assert.equal(operations.length, 4);
  assert.deepEqual(operations[3].draft.draft.shared_date_review, [{ id: "saved-workout", revision: 3 }]);
  assert.deepEqual(operations[3].draft.draft.entries[0].members.map(member =>
    [member.exercise_id, member.sets[0].reps, member.sets[0].round_number]), [
    ["2", "25", 1], ["1", "3", 1], ["3", "5", 3],
  ]);
});

test("manual body forms review conflicts, preserve zero and retain independent side drafts", async t => {
  const previews = [];
  const saves = [];
  const state = await render(t, alpha, undefined, undefined, undefined, undefined, (action, data) => {
    if (action === "save") {
      saves.push(data);
      return Response.json({ ids: ["synthetic-id"], current_weight_id: "synthetic-id" });
    }
    previews.push(data);
    if (data.kind === "bodyweight") return Response.json({ token: "weight-token", requires_order: true, candidates: [
      { id: "new", weight: "91.3750", unit: "kg", recorded_at: null, notes: null },
      { id: "prior-id", weight: "200", unit: "lb", recorded_at: null, notes: "Synthetic morning" },
    ] });
    if (data.kind === "measurements") return Response.json({ token: "sides-token", site: "Upper arms" });
    return Response.json({ token: "nutrition-token", requires_replacement: true,
      existing: { ...data, estimated_kcal: "2140", supplied_kcal: null, fat_g: "60" },
      incoming: { ...data, estimated_kcal: null },
    });
  });
  const { button, heading, ui, user } = state;
  await heading("Trends");
  await user.click(button("Upload"));
  await user.click(button("Nutrition"));
  assert.equal((await ui.findByLabelText("Date")).value, "2026-12-24");
  await user.type(ui.getByLabelText("Calories (kcal)"), "2200");
  await user.type(ui.getByLabelText("Protein (g)"), "150");
  await user.type(ui.getByLabelText("Fat (g)"), "0");
  await user.click(button("Review entry"));
  await heading("Saved summary");
  assert.ok(ui.getByText("2140 kcal · Estimated"));
  assert.ok(ui.getByText("2200 kcal"));
  assert.equal(previews[0].fat_g, "0");
  assert.equal(previews[0].carbohydrate_g, null);
  await user.click(button("Keep saved summary"));
  await ui.findByLabelText("Calories (kcal)");
  assert.equal(saves.length, 0);

  await user.click(button("Bodyweight"));
  await user.type(await ui.findByLabelText("Weight", { exact: true }), "91.375");
  await user.selectOptions(ui.getByLabelText("Weight unit"), "kg");
  await user.click(button("Review entry"));
  const choice = await ui.findByRole("radio", { name: /New weigh-in/ });
  assert.ok(button("Save entry").disabled);
  await user.click(choice);
  await user.click(button("Save entry"));
  await ui.findByText(/Current profile weight/);
  assert.equal(saves[0].latest, "new");

  await user.click(button("Limb Measurements"));
  await user.selectOptions(await ui.findByLabelText("Measurement site"), "Upper arms");
  await user.selectOptions(ui.getByLabelText("Side"), "independent");
  await user.type(ui.getByLabelText("Left circumference", { exact: true }), "34.5");
  await user.selectOptions(ui.getByLabelText("Left circumference unit"), "cm");
  await user.selectOptions(ui.getByLabelText("Left circumference condition"), "relaxed");
  await user.type(ui.getByLabelText("Right circumference", { exact: true }), "14.125");
  await user.selectOptions(ui.getByLabelText("Right circumference condition"), "flexed");
  await user.click(button("Nutrition"));
  await user.click(button("Limb Measurements"));
  await user.click(button("Review entry"));
  await ui.findByText(/Left · 34.5 cm · relaxed/);
  assert.ok(ui.getByText(/Right · 14.125 in · flexed/));
  assert.deepEqual(previews.at(-1).readings, [
    { side: "left", value: "34.5", unit: "cm", flexed: false, approximate: false },
    { side: "right", value: "14.125", unit: "in", flexed: true, approximate: false },
  ]);
});

test("a source correction keeps its date filter, reviews concurrent edits, restores a quantity and confirms deletion", async t => {
  const id = "7120c3e6-4f67-4ef1-b0c6-ee35ffd83f33";
  const original = { logged_on: "2026-12-24", weight: { value: "2000", unit: "lb" },
    recorded_at: null, approximate: false, notes: null };
  let values = { ...original };
  let revision = 1;
  let deleted = false;
  let concurrent = true;
  const history = [];
  const previews = [];
  const session = { ...alpha, recordTypes: ["bodyweight"] };
  const { ui, user, button, heading, window } = await render(t, session, undefined, undefined, undefined, undefined, undefined,
    (url, options) => {
      if (url.includes("?")) {
        assert.ok(url.includes("kind=bodyweight"));
        return Response.json({ records: deleted ? [] : [{ id, logged_on: values.logged_on, label: `${values.weight.value} lb` }], more: false });
      }
      const data = { id, kind: "bodyweight", revision, original, values, history, source: [],
        activities: [], original_logged_on: null, estimated_kcal: null };
      if (!options.body) return Response.json(data);
      const path = url.split("/").at(-1);
      const payload = JSON.parse(options.body);
      if (path === "preview" && concurrent) {
        history.push({ revision, recorded_at: "2026-12-24T12:00:00Z", snapshot: values });
        values = { ...values, notes: "Synthetic change from another tab" };
        revision++;
        concurrent = false;
        return Response.json({ detail: "The saved record changed." }, { status: 409 });
      }
      const change = payload.draft ?? payload;
      assert.equal(change.revision, revision);
      const restore = change.restore ? history.find(item => item.revision === change.restore.revision).snapshot.weight : null;
      const after = { ...values, ...change.fields, ...(restore && { weight: restore }) };
      if (path === "preview") {
        previews.push(change);
        return Response.json({ token: "source-token", ready: true, ...(change.action !== "delete" && { after }) });
      }
      if (change.action === "delete") {
        deleted = true;
        return Response.json({ deleted: true });
      }
      history.push({ revision, recorded_at: "2026-12-24T12:00:00Z", snapshot: values });
      values = after;
      return Response.json({ id, revision: ++revision, logged_on: values.logged_on });
    },
  );
  await heading("Trends");
  await user.selectOptions(ui.getByLabelText("Date range"), "Last 28 days");
  await user.click(button("Browse saved records"));
  await user.click(await ui.findByRole("link", { name: "2026-12-24 · 2000 lb" }));
  assert.equal(window.location.hash, `#source/bodyweight/${id}`);
  await user.click(await ui.findByRole("button", { name: "Edit", exact: true }));
  const weight = ui.getByRole("spinbutton", { name: "Weight", exact: true });
  await user.clear(weight);
  await user.type(weight, "200");
  await user.click(button("Preview change"));
  await heading("Review concurrent changes");
  assert.ok(ui.getByRole("columnheader", { name: "When opened" }));
  assert.ok(ui.getByRole("columnheader", { name: "Currently saved" }));
  assert.ok(ui.getByRole("columnheader", { name: "Your edit" }));
  await user.click(button("Review against latest revision"));
  await user.click(button("Preview change"));
  await heading("Proposed record");
  await user.click(button("Save correction"));
  await ui.findByText("Correction saved.");
  assert.equal(ui.getByLabelText("Date range").value, "Last 28 days");
  assert.deepEqual(previews[0].fields, { weight: { value: "200", unit: "lb" } });
  assert.equal(values.notes, "Synthetic change from another tab");
  await user.click(button("Open corrected record"));
  await user.click(await ui.findByText("Correction history", { selector: "summary" }));
  await user.click(button("Restore this value · Weight"));
  await user.click(button("Preview change"));
  await user.click(await ui.findByRole("button", { name: "Confirm restoration" }));
  await ui.findByRole("link", { name: "2026-12-24 · 2000 lb" });

  await user.click(button("Open corrected record"));
  await user.click(await ui.findByRole("button", { name: "Delete permanently" }));
  await user.click(button("Preview deletion"));
  await ui.findByRole("button", { name: "Delete permanently" });
  await user.click(button("Cancel"));
  assert.equal(deleted, false);
  await user.click(button("Delete permanently"));
  await user.click(button("Preview deletion"));
  await user.click(await ui.findByRole("button", { name: "Delete permanently" }));
  await ui.findByText("Source permanently deleted.");
  assert.equal(deleted, true);
});

test("the saved-workout editor hydrates a group and submits surviving exercise and set IDs in the new order", async t => {
  const id = "1457c3e6-4f67-4ef1-b0c6-ee35ffd83f33";
  const exercises = ["Wrist roller", "Grip trainer"].map((name, index) =>
    ({ id: String(index + 1), name, resistance: "fixed", aliases: [], type: "strength", bodyweight: false }));
  const stored = { logged_on: "2026-12-24", description: "Saved circuit", notes: "Synthetic session note",
    approximate_date: false, week: 2, days: [4, 5], block_id: "block", assignment: "assign",
    entries: [{ id: "group", kind: "circuit", members: exercises.map((item, index) => ({
      id: `member-${index}`, kind: "exercise", exercise_id: item.id, skipped: false,
      sets: [{ id: `set-${index}`, resistance: "fixed", round_number: 1, reps: String(10 + index), notes: "Recorded set" }],
    })) }],
  };
  const submitted = [];
  const { ui, user, button, heading, doc } = await render(t, alpha, undefined, undefined, undefined,
    url => Response.json(url.startsWith("/api/workouts/form") ? {
      today: "2026-12-25", proposed_date: "2026-12-25", display_units: "imperial",
      blocks: [{ id: "block", name: "Synthetic block", starts_on: "2026-12-10", ends_on: "2026-12-23" }], exercises,
    } : { id, logged_on: stored.logged_on, description: stored.description, activities: [], notes: stored.notes }),
    undefined, (url, options) => {
      if (url.includes("?")) return Response.json({ records: [{ id, logged_on: stored.logged_on, label: stored.description }], more: false });
      if (url.endsWith("/preview")) {
        submitted.push(JSON.parse(options.body).workout);
        return Response.json({ ready: true, stage: "review", token: "workout-correction", entries: [] });
      }
      return Response.json({ id, kind: "workouts", revision: 5, original: stored, values: stored,
        history: [], source: [], activities: [], original_logged_on: null, estimated_kcal: null });
    });
  await heading("Trends");
  await user.click(button("Browse saved records"));
  await user.click(await ui.findByRole("link", { name: "2026-12-24 · Saved circuit" }));
  await user.click(await ui.findByRole("button", { name: "Edit", exact: true }));
  await ui.findByLabelText("Workout date");
  await user.selectOptions(ui.getByLabelText("Training block"), "auto");
  assert.equal(ui.getByLabelText("Program week").value, "2");
  await user.selectOptions(ui.getByLabelText("Group type"), "superset");
  const second = within(doc.querySelectorAll(".workout-activity")[1]);
  await user.click(second.getByRole("button", { name: "Move member 2 up" }));
  await user.click(button("Review workout"));
  await heading("Review workout");
  assert.equal(submitted[0].entries[0].id, "group");
  assert.equal(submitted[0].entries[0].kind, "superset");
  assert.equal(submitted[0].week, 2);
  assert.deepEqual(submitted[0].days, [4, 5]);
  assert.deepEqual(submitted[0].entries[0].members.map(member => [member.id, member.sets[0].id, member.sets[0].reps]),
    [["member-1", "set-1", "11"], ["member-0", "set-0", "10"]]);
});

test("text preview rejects a short read and shows reconciled coverage for the selected type", async t => {
  const calls = [];
  const app = await render(t, beta, ...Array(7), (url, options) => {
    if (url === "/api/imports") return Response.json([]);
    calls.push(JSON.parse(options.body));
    return Response.json({ records: [], questions: [], passages: [
      { id: "1.1", line: 1, column: 1, excerpt: "Synthetic fragment", disposition: "unrecognized" }],
      coverage: { lines: 1, passages: 1, counts: { unrecognized: 1, outside: 0 } } });
  });
  const { user, ui, button, window } = app;
  await app.heading("Upload");
  await user.click(button("Import text file"));
  const file = new window.File(["Synthetic fragment"], "sample.txt", { type: "text/plain" });
  file.arrayBuffer = async () => new ArrayBuffer(1);
  await user.upload(ui.getByLabelText("Text file"), file);
  await user.click(button("Preview text file"));
  await ui.findByText(/Incomplete coverage/);
  assert.equal(calls.length, 0);
  file.arrayBuffer = async () => new TextEncoder().encode("Synthetic fragment").buffer;
  await user.click(button("Preview text file"));
  await ui.findByText(/Coverage report/);
  assert.equal(calls[0].kind, "workouts");
  assert.ok(ui.getByText("Unrecognized · 1"));
  assert.ok(ui.getByText("Synthetic fragment"));
});

test("an import resumes without the file, saves from the summary and recovers a lost response", async t => {
  let review = {
    id: "upload-id", kind: "workouts", revision: 1, token: "first", position: 0,
    records: [], questions: [], moves: [], summary: false, review_units: true, library: [], blocks: [],
    passages: [], coverage: { counts: {}, lines: 0, passages: 0 },
    totals: { new: 2, update: 0, omitted: 0, unchanged: 0, withheld: 0, unresolved: 0 },
  };
  let writes = 0;
  const app = await render(t, beta, ...Array(7), (url, options) => {
    if (url === "/api/imports") return Response.json([
      { kind: "workouts", id: review.id, started: "2024-01-01", saved: !!review.receipt },
    ]);
    assert.equal(options.headers["X-PowerAgent-Account"], "beta");
    if (url.endsWith("/preview")) {
      assert.equal(JSON.parse(options.body).stage, true);
      return Response.json(review);
    }
    assert.equal(url, "/api/imports/upload-id");
    if (options.body) {
      const command = JSON.parse(options.body);
      assert.equal(command.revision, review.revision);
      if (command.action === "save") {
        assert.ok(review.summary);
        writes++;
        review = { ...review, receipt: { totals: review.totals }, summary: false, revision: 3 };
        throw Error("Synthetic interrupted acknowledgement");
      }
      assert.equal(command.decisions[0].action, "summary");
      review = { ...review, revision: 2, token: "second", summary: true };
    }
    return Response.json(review);
  });
  const { user, ui, button, window } = app;
  await app.heading("Upload");
  await user.click(button("Import text file"));
  const file = new window.File(["test"], "trial.txt", { type: "text/plain" });
  file.arrayBuffer = async () => new TextEncoder().encode("test").buffer;
  await user.upload(ui.getByLabelText("Text file"), file);
  await user.click(button("Preview text file"));
  await app.heading("Review import");
  await user.click(button("Review summary"));
  await app.heading("Import summary");
  await user.click(button("Pause import"));
  await user.click(await ui.findByRole("button", { name: /Workouts · .*upload/ }));
  await app.heading("Import summary");
  assert.ok(!ui.queryByText("trial.txt"));
  assert.equal(writes, 0);
  await user.click(button("Save import"));
  await app.heading("Import saved");
  assert.equal(writes, 1);
  assert.ok(!ui.queryByRole("button", { name: "Save import" }));
});
