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

const calendar = { first: null, last: null, first_basis: "earliest_record", through_today: true, scope: "calendar", named: [] };
const noBody = { today: "2026-12-24", period: calendar, withheld_imports: { bodyweight: 0, circumference: 0, nutrition: 0 },
  bodyweight: { readings: [], change: null }, circumference: [], nutrition: { dates: 0, elapsed_days: 0, records: [],
    metrics: Object.fromEntries(["kcal", "protein_g", "carbohydrate_g", "fat_g"].map(name => [name, { dates: 0, average: null }])) } };
const amount = (value, unit) => ({ value: String(value), unit, display: { value: String(value), unit } });

async function render(t, initial, profileWrite, exerciseRequest, periodRequest, workoutRequest, bodyRequest, sourceRequest,
  modelRequest, importRequest, analyticsRequest, chatRequest) {
  const { window } = new JSDOM(readFileSync("public/index.html"), {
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
    if (url.startsWith("/api/chat") || url === "/api/search") {
      assert.equal(options.headers["X-PowerAgent-Account"], session.username);
      return chatRequest ? chatRequest(url, options) : Response.json([]);
    }
    if (url === "/api/imports" && !importRequest) return Response.json([]);
    if (url.startsWith("/api/imports")) return importRequest(url, options);
    if (url.startsWith("/api/analytics/")) {
      assert.ok(options.headers["X-PowerAgent-Account"]);
      if (analyticsRequest) return analyticsRequest(new URL(url, "https://localhost"), options);
      return url.endsWith("/options") ? Response.json({ today: "2026-12-24", exercises: [], blocks: [], phases: [] }) : Response.json(noBody);
    }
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
  assert.ok(requests.every(url => ["/api/auth/session", "/api/profile", "/api/body-entry/form", "/api/imports", "/api/analytics/options", "/api/chat/conversations"].includes(url)));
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
  await user.click(button("Training period coverage"));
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

test("a workout edited after a lost save response is a new submission, and an unedited retry is not", async t => {
  const exercises = [{ id: "1", name: "Grip trainer", aliases: [], resistance: "fixed", type: "strength", bodyweight: false }];
  const saves = [];
  const { ui, user, button, heading, doc } = await render(t, { ...alpha, recordTypes: [] }, undefined, undefined, undefined,
    (url, options) => {
      if (url.startsWith("/api/workouts/form")) return Response.json({
        today: "2026-12-25", proposed_date: "2026-12-24", display_units: "imperial", blocks: [], exercises,
      });
      if (url.endsWith("/preview")) return Response.json({ ready: true, stage: "review", token: "reviewed", entries: [] });
      saves.push(JSON.parse(options.body));
      if (saves.length < 3) return Response.json({ detail: "Save unconfirmed." }, { status: 503 });
      return Response.json({ id: "saved", logged_on: "2026-12-24", description: "" });
    });
  await heading("Upload");
  await user.click(button("New workout"));
  await ui.findByLabelText("Workout date");
  await user.click(button("Add exercise"));
  await user.selectOptions(within(doc.querySelector(".workout-activity")).getByLabelText("Exercise", { exact: true }), "1");
  await user.type(ui.getByLabelText("Reported reps"), "5");
  await user.click(button("Review workout"));
  await heading("Review workout");
  await user.click(button("Save workout"));
  await ui.findByText("Save unconfirmed.");
  await user.click(button("Save workout"));
  await waitFor(() => assert.equal(saves.length, 2), { container: doc.body });
  assert.equal(saves[0].submission_id, saves[1].submission_id);
  await user.click(await ui.findByRole("button", { name: "Edit workout draft" }));
  await user.type(ui.getByLabelText("Reported reps"), "{Backspace}8");
  await user.click(button("Review workout"));
  await heading("Review workout");
  await user.click(button("Save workout"));
  await ui.findByText("Workout saved · 2026-12-24");
  assert.equal(saves[2].draft.entries[0].sets[0].reps, "8");
  assert.notEqual(saves[2].submission_id, saves[0].submission_id);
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
  const dated = await ui.findByLabelText("Date");
  assert.equal(dated.value, "2026-12-24");
  // A mistyped year is questioned once the field is left. Choosing the suggestion fills the form.
  await user.clear(dated);
  await user.type(dated, "0202-12-05");
  assert.ok(!ui.queryByText(/looks mistyped/));
  await user.tab();
  assert.ok(ui.getByText(/The year 0202 looks mistyped/));
  await user.click(button("Use 2026-12-05"));
  assert.equal(dated.value, "2026-12-05");
  assert.ok(!ui.queryByText(/looks mistyped/));
  await user.type(ui.getByLabelText("Calories (kcal)"), "2200");
  await user.type(ui.getByLabelText("Protein (g)"), "150");
  await user.type(ui.getByLabelText("Fat (g)"), "0");
  await user.click(button("Review entry"));
  await heading("Saved summary");
  assert.ok(ui.getByText("2140 kcal · Estimated"));
  assert.ok(ui.getByText("2200 kcal"));
  assert.equal(previews[0].fat_g, "0");
  assert.equal(previews[0].logged_on, "2026-12-05");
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
      sets: [{ id: `set-${index}`, resistance: "fixed", round_number: 1, reps: String(10 + index), full_reps: 10 + index, notes: "Recorded set" },
        ...(index ? [{ id: "confirmed", resistance: "fixed", round_number: 2, reps: "1", full_reps: 0, outcome: "partial" }] : [])],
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
  // Correcting a result recounts it. A count that was confirmed separately stays.
  await user.type(second.getAllByLabelText("Reported reps")[0], "{Backspace}2");
  await user.type(second.getAllByLabelText("Reported reps")[1], "{Backspace}2");
  await user.click(second.getByRole("button", { name: "Move member 2 up" }));
  await user.click(button("Review workout"));
  await heading("Review workout");
  assert.equal(submitted[0].entries[0].id, "group");
  assert.equal(submitted[0].entries[0].kind, "superset");
  assert.equal(submitted[0].week, 2);
  assert.deepEqual(submitted[0].days, [4, 5]);
  assert.deepEqual(submitted[0].entries[0].members.map(member => [member.id, member.sets[0].id, member.sets[0].reps]),
    [["member-1", "set-1", "12"], ["member-0", "set-0", "10"]]);
  assert.deepEqual(submitted[0].entries[0].members.flatMap(member => member.sets.map(set => [set.reps, set.full_reps])),
    [["12", null], ["2", 0], ["10", 10]]);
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
        // The receipt keeps the count from the time of saving. Two items were settled since.
        review = { ...review, receipt: { totals: { ...review.totals, unresolved: 2 } }, summary: false, revision: 3 };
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
  assert.ok(ui.getByText(/· 0 unresolved questions/));
  assert.ok(!ui.queryByRole("button", { name: "Save import" }));
});

test("import review offers a suggested year and confirms a rating from the note", async t => {
  const record = { id: "3.1", label: "Push", sources: ["3.1"], logged_on: null, original_date: "12/5/0202", action: "withheld",
    pending: ["3.1:date"], excerpt: "12/5/0202 Push", notes: [], activities: [] };
  const base = { id: "upload-id", kind: "workouts", revision: 1, token: "first", position: 0, moves: [], summary: false,
    review_units: true, library: [], blocks: [], passages: [], coverage: { counts: {}, lines: 0, passages: 0 },
    totals: { new: 1, update: 0, omitted: 0, unchanged: 0, withheld: 0, unresolved: 1 } };
  const date = { id: "3.1:date", record: "3.1", code: "date", edit: "Date", message:
    "The year in 12/5/0202 looks mistyped. Suggested date 2026-12-05, from nearby dates in this file.",
    choices: [{ value: "suggest", label: "Use suggested date" }, { value: "skip", label: "Skip" }] };
  const rating = { id: "3.1:q1", record: "3.1", code: "rpe", edit: "Corrected RPE", target: {}, proposed: { rpe: "8–9" },
    message: "Save effort for Bench? Set 1 · RPE 8–9.",
    choices: [{ value: "accept", label: "Save effort" }, { value: "skip", label: "Skip" }] };
  const answers = [];
  const years = [];
  const { ui, user, button, heading, window } = await render(t, beta, ...Array(7), (url, options) => {
    if (url === "/api/imports") return Response.json([]);
    if (url.endsWith("/preview")) {
      years.push(JSON.parse(options.body).import_year);
      return Response.json({ ...base, import_year: years.at(-1), records: [record], questions: [date] });
    }
    answers.push(JSON.parse(options.body).decisions[0].value);
    const set = { position: 1, load: { kind: "weight", value: "100", unit: "lb" }, original_result: "5",
      rpe: answers.length > 1 ? answers.at(-1) : undefined };
    return Response.json({ ...base, revision: answers.length + 1, questions: answers.length > 1 ? [] : [rating],
      records: [{ ...record, logged_on: "2026-12-05", action: "new", pending: [],
        activities: [{ id: "a", label: "Bench", kind: "exercise", sets: [set] }] }] });
  });
  await heading("Upload");
  await user.click(button("Import text file"));
  const file = new window.File(["test"], "trial.txt", { type: "text/plain" });
  file.arrayBuffer = async () => new TextEncoder().encode("test").buffer;
  await user.upload(ui.getByLabelText("Text file"), file);
  await user.type(ui.getByLabelText("Import year (optional)"), "2026");
  await user.click(button("Preview text file"));
  await heading(/looks mistyped. Suggested date 2026-12-05/);
  assert.ok(ui.getByText("Import year · 2026"));
  assert.deepEqual(years, [2026]);
  await user.click(button("Use suggested date"));
  await heading(/Save effort for Bench/);
  assert.ok(ui.getByText("Proposed · 8–9"));
  assert.ok(!ui.queryByText(/^Affected/));
  await user.type(ui.getByLabelText("Corrected RPE"), "8.5");
  await user.click(button("Correct"));
  assert.ok((await ui.findAllByText(/RPE 8.5/)).length);
  assert.deepEqual(answers, ["suggest", "8.5"]);
});

const ride = "11111111-1111-4111-8111-111111111111";
const upper = "22222222-2222-4222-8222-222222222222";
const meet = "33333333-3333-4333-8333-333333333333";
const block = { id: "block-id", name: "Synthetic block", starts_on: "2026-12-01", ends_on: "2026-12-23", status: "completed" };
const choices = { today: "2026-12-24", phases: [], blocks: [block], exercises: [
  { id: "bench", name: "Bench press", sets: 9, type: "competition" }, { id: "bike", name: "Recumbent bike", sets: 1, type: "health" }] };
const session = (id, on, description, work) => ({ id, on, description, approximate_date: false, block: null, week: null, days: [], work });
const sessions = {
  [ride]: session(ride, "2026-12-18", "Synthetic ride", [{ exercise: "Recumbent bike", kind: "cardio", sets: 1,
    seconds: { value: "1770", display: "1770" }, distance: null }]),
  [upper]: session(upper, "2026-12-18", "Unprogrammed upper", [{ exercise: "Bench press", kind: "exercise", sets: 3, seconds: null, distance: null }]),
  [meet]: session(meet, "2026-12-15", "Mock meet", [{ exercise: "Bench press", kind: "exercise", sets: 3, seconds: null, distance: null }]),
};
const december = { ...calendar, first: "2026-12-01", last: "2026-12-24" };
const trained = { today: "2026-12-24", withheld_imports: 0, period: december, workouts: sessions, dates: [], timed: [], exercises: [],
  volume: { sets: 6, full_reps: 6, load_volume: [], load_not_counted: [], excluded: [] },
  effort: { threshold: { value: "8", display: "8" }, sets_at_or_above: 0, reported: [], assumed: [], below: [], uncertain: [],
    assumed_uncertain: [], needs_review: [], unknown: [] },
  frequency: { workout_ids: [meet, ride, upper], training_date_count: 2, sessions: 3, dates_per_week: { value: "0.6", display: "0.6" },
    weeks: [], unlogged_spans: [] }, excluded_by_filters: [],
  coverage: { saved_sessions: 3, first_saved: "2026-12-15", last_saved: "2026-12-18", sessions_without_matching_work: [],
    sessions_with_pending_review: [], approximate_dates_near_endpoints: [] } };

test("a shared date lists both sessions by keyboard and returns focus after the source closes", async t => {
  const asked = [];
  const { ui, user, button, heading, doc, window } = await render(t, alpha, undefined, undefined, undefined,
    url => Response.json({ id: url.split("/").at(-1), logged_on: "2026-12-18", description: "Synthetic ride", activities: [], days: [] }), undefined,
    url => Response.json({ id: url.split("/").at(-1), kind: "workouts", revision: 1, values: { logged_on: "2026-12-18", description: "Synthetic ride", entries: [] },
      original: {}, history: [], source: [], activities: [], original_logged_on: null, estimated_kcal: null }), undefined, undefined, url => {
      if (url.pathname.endsWith("/options")) return Response.json(choices);
      asked.push(url.pathname + url.search);
      if (!url.pathname.endsWith("/training")) return Response.json({ detail: "Synthetic outage" }, { status: 503 });
      return Response.json(url.searchParams.has("block_id") ? { ...trained, workouts: {}, frequency: { ...trained.frequency, workout_ids: [] } } : trained);
    });
  await heading("Trends");
  assert.match((await ui.findByRole("alert")).textContent, /Unable to load this chart. Synthetic outage/);
  assert.ok(!ui.queryByText(/No results/));
  await user.selectOptions(ui.getByLabelText("Measure"), "sessions");
  const shared = await ui.findByRole("button", { name: "Dec 18, 2026, 2 sessions, 2 records" });
  assert.equal(shared.getAttribute("tabindex"), "0");
  shared.focus();
  await user.keyboard("{ArrowLeft}");
  assert.equal(doc.activeElement.getAttribute("aria-label"), "Dec 15, 2026, 1 session");
  await user.keyboard("{ArrowRight}{Enter}");
  assert.equal(doc.activeElement.textContent, "Dec 18, 2026, 2 sessions, 2 records");
  const detail = within(ui.getByRole("region", { name: "Selected point" }));
  assert.ok(detail.getByText("Recumbent bike · 29:30, distance unknown"));
  assert.ok(detail.getByRole("button", { name: "Open record · 2026-12-18 · Unprogrammed upper" }));
  const openRide = detail.getByRole("button", { name: "Open record · 2026-12-18 · Synthetic ride" });
  openRide.focus();
  await user.keyboard("{Enter}");
  await waitFor(() => assert.equal(doc.activeElement.textContent, "Workout · 2026-12-18"), { container: doc });
  assert.equal(window.location.hash, `#source/workouts/${ride}`);
  await user.click(button("Back to chart"));
  assert.ok(doc.activeElement === openRide);
  await user.keyboard("{Escape}");
  assert.ok(doc.activeElement === shared);
  assert.ok(!ui.queryByRole("region", { name: "Selected point" }));

  // A reference stays on the draft until the lifter removes it.
  await user.click(button("Ask about this chart"));
  assert.ok(ui.getByText("Asking about · Training sessions chart"));
  await user.type(ui.getByLabelText("Draft question"), "Which was the ride?");
  await user.click(button("Upload"));
  await user.click(button("Trends"));
  await user.click(await ui.findByRole("button", { name: "Dec 18, 2026, 2 sessions, 2 records" }));
  assert.ok(ui.getByText("Asking about · Training sessions chart"));
  await user.click(button("Ask about this · 2026-12-18 · Synthetic ride"));
  assert.ok(ui.getByText("Asking about · 2026-12-18 · Synthetic ride"));
  await user.click(button("New conversation"));
  assert.ok(!ui.queryByText(/Asking about/));
  await user.selectOptions(ui.getByLabelText("Conversation"), "0");
  await user.click(button("Remove reference"));
  assert.ok(!ui.queryByText(/Asking about/));
  assert.equal(ui.getByLabelText("Draft question").value, "Which was the ride?");

  // An empty result names its filters and can be cleared.
  await user.selectOptions(ui.getByLabelText("Block"), "block-id");
  await ui.findByText("No results match these dates and filters.");
  assert.ok(ui.getByText("Active filters: Block Synthetic block (2026-12-01 to 2026-12-23)"));
  await user.click(button("Clear filters"));
  await ui.findByRole("button", { name: "Dec 18, 2026, 2 sessions, 2 records" });
});

test("strength keeps three series apart, leaves gaps and explains an estimate", async t => {
  const rows = { single: { workout_id: meet, on: "2026-12-15", full_reps: 1, rpe: null, load: 250 },
    five: { workout_id: upper, on: "2026-12-18", full_reps: 5, rpe: "8", load: 225 } };
  const sets = Object.fromEntries(Object.entries(rows).map(([id, row]) => [id, { ...row, exercise: "Bench press", exercise_id: "bench", position: 1,
    result: "completed", reported_reps: String(row.full_reps), purpose: null, notes: null, execution_side: null, straps: null, belt: true,
    elbow_wraps: false, equipment: null, load: { ...amount(row.load, "lb"), entered: { value: String(row.load), unit: "lb" }, convention: "total" },
    effort: { rating: row.rpe, status: row.rpe ? "reported" : "unknown" } }]));
  const best = (value, id) => ({ value: amount(value, "lb"), set_ids: [id], dates: [rows[id].on] });
  const group = (value, id) => ({ overall: best(value, id), period: best(value, id), excluded: [] });
  const strength = { today: "2026-12-24", withheld_imports: 0, period: december, excluded_by_filters: [], approximate_dates_near_endpoints: [],
    sets, workouts: sessions, estimates: { five: { performed_reps: 5,
      unadjusted: { calculation_reps: "5", formula: "epley", e1rm: amount(262.5, "lb") },
      adjusted: { calculation_reps: "7", formula: "brzycki", e1rm: amount(270, "lb") } } },
    exercises: [{ exercise: { id: "bench", name: "Bench press" }, excluded: [], other_resistance: [], series: [{ convention: "total", side: null,
      measures: { heaviest_load: group(250, "single"), heaviest_single: group(250, "single"), heaviest_attempt: group(250, "single"),
        unadjusted_e1rm: group(262.5, "five"), adjusted_e1rm: group(270, "five") }, rep_records: { at_least: [], exact: [] },
      sessions: [{ workout_id: meet, on: "2026-12-15", heaviest_single: best(250, "single"), unadjusted_e1rm: null, adjusted_e1rm: null },
        { workout_id: upper, on: "2026-12-18", heaviest_single: null, unadjusted_e1rm: best(262.5, "five"), adjusted_e1rm: best(270, "five") }] }] }] };
  const asked = [];
  const { ui, user, button, heading, doc } = await render(t, alpha, ...Array(8), url => {
    asked.push(url);
    return Response.json(url.pathname.endsWith("/options") ? choices : url.pathname.endsWith("/compare") ? { changes: [{ earlier: 0, later: 1, measures: [
      { measure: "heaviest_single", exercise_id: "bench", convention: "total", side: null, earlier: amount(210, "lb"), later: amount(250, "lb"),
        change: { difference: amount(40, "lb"), percent: { value: "19.04", display: "19" } } }] }] } : strength);
  });
  await heading("Trends");
  await ui.findByRole("table", { name: "Bench press records" });
  assert.equal(doc.querySelectorAll("[data-point]").length, 3);
  assert.ok(ui.getByRole("button", { name: "Dec 15, 2026, Observed single 250 lb" }));
  assert.ok(ui.getAllByText("Belt, no elbow wraps").length);
  await user.click(ui.getByRole("button", { name: "Dec 18, 2026, RPE-adjusted e1RM 270 lb" }));
  const explained = within(ui.getByRole("region", { name: "Selected point" }));
  assert.ok(explained.getByText("Adjustment: 5 performed + (10 − RPE 8) = 7 calculation reps"));
  assert.ok(explained.getByText("Brzycki: 225 lb × 36 ÷ (37 − 7) = 270 lb estimated"));
  await user.click(button("Close details"));
  await user.click(ui.getByText("Equipment, set purpose and RPE"));
  await user.selectOptions(ui.getByLabelText("Belt"), "used");
  await ui.findByRole("columnheader", { name: "Best with these filters, all dates" });
  assert.equal(asked.at(-1).searchParams.get("belt"), "used");

  await user.click(button("Compare two periods"));
  const first = within(ui.getByRole("group", { name: "First period" }));
  const second = within(ui.getByRole("group", { name: "Second period" }));
  await user.selectOptions(first.getByLabelText("Period"), "block:block-id");
  assert.ok(ui.getByText("Choose both periods to compare the same measure."));
  await user.selectOptions(second.getByLabelText("Period"), "block:block-id");
  await ui.findByText(/These periods overlap/);
  assert.ok(ui.getByRole("table", { name: "Change between periods" }).textContent.includes("+40 lb+19%"));
  assert.deepEqual(asked.at(-1).searchParams.getAll("period"), ["block:block-id", "block:block-id"]);
  assert.equal(asked.at(-1).searchParams.get("belt"), "used");
});

test("a chart correction refreshes the point and explains a record that leaves the dates shown", async t => {
  const id = "44444444-4444-4444-8444-444444444444";
  let values = { logged_on: "2026-12-24", weight: { value: "2000", unit: "lb" }, recorded_at: null, approximate: false, notes: null };
  const { ui, user, button, heading, doc } = await render(t, { ...alpha, recordTypes: ["bodyweight"] }, ...Array(5), (url, options) => {
    if (!options.body) return Response.json({ id, kind: "bodyweight", revision: 1, original: values, values, history: [], source: [], activities: [],
      original_logged_on: null, estimated_kcal: null });
    const { draft, fields } = JSON.parse(options.body);
    if (url.endsWith("/preview")) return Response.json({ token: "token", ready: true, after: { ...values, ...fields } });
    values = { ...values, ...draft.fields };
    return Response.json({ id, revision: 2, logged_on: values.logged_on });
  }, undefined, undefined, url => {
    if (url.pathname.endsWith("/options")) return Response.json(choices);
    const inside = !url.searchParams.get("first") || values.logged_on >= url.searchParams.get("first");
    return Response.json({ ...noBody, period: { ...calendar, first: url.searchParams.get("first") ?? values.logged_on, last: "2026-12-24" },
      bodyweight: { change: null, readings: inside ? [{ id, on: values.logged_on, notes: null, approximate: false, entered: values.weight,
        ...amount(values.weight.value, "lb") }] : [] } });
  });
  await heading("Trends");
  await user.selectOptions(ui.getByLabelText("Date range"), "Last 28 days");
  await user.click(await ui.findByRole("button", { name: "Dec 24, 2026, 2,000 lb" }));
  await user.click(await ui.findByRole("button", { name: "Edit" }));
  await user.click(button("Cancel"));
  await user.click(button("Back to chart"));
  await ui.findByRole("button", { name: "Dec 24, 2026, 2,000 lb" });

  async function correct(label, value) {
    await user.click(await ui.findByRole("button", { name: "Edit" }));
    const field = ui.getByLabelText(label);
    await user.clear(field);
    await user.type(field, value);
    await user.click(button("Preview change"));
    await user.click(await ui.findByRole("button", { name: "Save correction" }));
  }
  await user.click(ui.getByRole("button", { name: "Dec 24, 2026, 2,000 lb" }));
  await correct("Weight", "200");
  const point = await ui.findByRole("button", { name: "Dec 24, 2026, 200 lb" });
  assert.ok(ui.getByText("Correction saved."));
  assert.equal(ui.getByLabelText("Date range").value, "Last 28 days");
  await user.click(point);
  await correct("Date", "2026-10-01");
  await ui.findByText(/now dated 2026-10-01. That is outside the dates shown \(2026-11-27 to 2026-12-24\)/);
  await ui.findByText("No results match these dates and filters.");
  await user.click(button("Open corrected record"));
  await ui.findByRole("heading", { name: "Weigh-in · 2026-10-01" });
  assert.ok(doc.activeElement.textContent.includes("2026-10-01"));
});

test("Chat attaches Trends, rejoins a lost response, shows evidence and requires a deliberate rerun", async t => {
  const sent = [];
  let turn;
  let finish = false;
  const app = await render(t, alpha, undefined, undefined, undefined, undefined, undefined, undefined, undefined, undefined,
    url => Response.json(url.pathname.endsWith("/options") ? choices : trained),
    (path, options) => {
      if (options.body) {
        const request = JSON.parse(options.body);
        sent.push(request);
        turn = { id: request.id, conversation_id: request.conversation_id, status: "active", question: request.text ?? "Again" };
        if (sent.length === 1) throw Error("Acknowledgement lost");
      }
      if (path === "/api/chat/conversations") return Response.json([]);
      if (path.startsWith("/api/chat?conversation_id=") && !options.body) return Response.json(turn ? [turn] : []);
      if (finish && !options.body) {
        assert.equal(path, "/api/chat/" + turn.id);
        turn = sent.length === 1 ? { ...turn, status: "outdated" } : {
          ...turn, status: "complete", reply: { lines: [{ text: "Two sessions", sources: [] }], scope: [], gaps: [],
            evidence: [{ text: "Training dates", sources: [] }] },
        };
      }
      return Response.json(turn);
    });
  await app.heading("Trends");
  await app.user.selectOptions(app.ui.getByLabelText("Measure"), "sessions");
  await app.user.click(await app.ui.findByRole("button", { name: "Ask about this chart" }));
  await app.user.type(app.ui.getByLabelText("Draft question"), "How many sessions?");
  await app.user.click(app.button("Send question"));
  await app.user.click(app.button("Expand to full screen"));
  await app.ui.findByText(/Checking saved evidence/);
  assert.equal(sent.length, 1);
  assert.equal(sent[0].reference.measure, "sessions");
  assert.match(sent[0].reference.query, /^analytics\/training\?/);
  finish = true;
  await app.ui.findByText(/Potentially outdated/, {}, { timeout: 3000 });
  await app.user.click(app.button("Return to panel"));
  assert.equal(sent.length, 1);
  await app.user.click(app.button("Run again"));
  await app.ui.findByText("Two sessions", {}, { timeout: 3000 });
  assert.equal(sent.length, 2);
  assert.equal(sent[1].retry, sent[0].id);
  await app.user.click(app.ui.getByText(/Show evidence/));
  await app.ui.findByText("Training dates");
});

test("Search in Chat keeps filters and draft, opens the record and distinguishes reduced coverage from empty", async t => {
  const posts = [];
  const app = await render(t, beta, undefined, undefined, undefined, undefined, undefined,
    () => Response.json({ id: ride, kind: "workouts", revision: 1, values: { logged_on: "2026-12-18", description: "Ride", entries: [] },
      original: {}, history: [], source: [], activities: [], original_logged_on: null, estimated_kcal: null }),
    undefined, undefined, undefined, (path, options) => {
      if (!options.body) return Response.json([]);
      assert.equal(path, "/api/search");
      posts.push(JSON.parse(options.body));
      const results = posts.length === 1 ? [{ source: { kind: "workouts", id: ride }, date: "2026-12-18", wording: "related",
        location: { field: "notes" }, excerpt: "A synthetic clue", matched_by: ["meaning"] }] : [];
      return Response.json({ coverage: { notes_searched: 3, meaning: { status: "partial", compared: 1, notes: 3 } },
        results, offset: 0, total: results.length, more: false });
    });
  await app.heading("Upload");
  await app.user.click(app.button("Chat"));
  await app.user.type(app.ui.getByLabelText("Draft question"), "Private draft");
  await app.user.click(app.button("Search"));
  await app.user.type(app.ui.getByLabelText("Search for"), "readiness");
  await app.user.type(app.ui.getByLabelText("From"), "2026-12-01");
  await app.user.click(app.button("Find matches"));
  await app.ui.findByText(/possible interpretation only/);
  assert.equal(posts[0].first, "2026-12-01");
  await app.user.click(app.button("Open 2026-12-18"));
  await app.user.click(app.button("Return to Chat"));
  assert.equal(app.ui.getByLabelText("Search for").value, "readiness");
  assert.equal(app.ui.getByLabelText("From").value, "2026-12-01");
  await app.user.click(app.button("Find matches"));
  await app.ui.findByText("No matches in the available results.");
  await app.user.click(app.button("Back to conversation"));
  assert.equal(app.ui.getByLabelText("Draft question").value, "Private draft");
  assert.equal(posts.length, 2);
});

test("a late Chat answer cannot populate another account after sign-out", async t => {
  const late = Promise.withResolvers();
  const requested = Promise.withResolvers();
  let sends = 0;
  const app = await render(t, alpha, undefined, undefined, undefined, undefined, undefined, undefined, undefined, undefined,
    undefined, (path, options) => {
      if (options.headers["X-PowerAgent-Account"] === "beta") return Response.json([]);
      if (options.body) sends++;
      if (path === "/api/chat/conversations") return Response.json([{id:"original", title:"Private", updated:"2026-01-01"}]);
      if (path === "/api/chat/active") {
        requested.resolve();
        return late.promise;
      }
      return Response.json([{ id: "active", conversation_id: "original", status: "active", question: "Private question" }]);
    });
  await app.heading("Trends");
  await app.user.click(app.button("Chat"));
  await app.ui.findByText("Private question");
  await requested.promise;
  await app.user.click(app.button("Profile"));
  await app.user.click(app.button("Sign out"));
  await app.heading("Sign in");
  app.refresh(beta, true);
  await app.heading("Upload");
  await app.user.click(app.button("Chat"));
  late.resolve(Response.json({ id: "active", conversation_id: "original", status: "complete", question: "Private question",
    reply: { lines: [{ text: "Private response", sources: [] }], scope: [], evidence: [], gaps: [] } }));
  await delay(30);
  assert.equal(sends, 0);
  assert.ok(!app.ui.queryByText(/Private/));
});

test("saved conversations keep separate drafts, memory provenance and a rechecked deletion preview", async t => {
  const entries = ["first", "second"].map(id => ({id,title:id+" discussion",updated:"2026-12-24"}));
  const turns = Object.fromEntries(entries.map(({id}) => [id,[{id:id+"-message",conversation_id:id,
    question:id+" question", status:"complete", reply:{lines:[{text:"Hypothesis for "+id, inference:true, sources:[]}],
    evidence:[], scope:[], gaps:[]}}]]));
  const memories = [];
  const actions = [];
  const app = await render(t,beta,undefined,undefined,undefined,undefined,undefined,undefined,undefined,undefined,
    undefined,(path,options) => {
      if (path === "/api/chat/conversations") return Response.json(entries);
      if (path.startsWith("/api/chat?")) return Response.json(turns[path.split("=")[1]]);
      if (path === "/api/chat/memories" && !options.body) return Response.json(memories);
      const data = JSON.parse(options.body);
      actions.push(data);
      if (path === "/api/chat/memories") {
        assert.equal(data.request_id,"second-message");
        assert.equal(data.action,"remember");
        memories.push({id:"memory",revision:1,kind:"interpretation",statement:"Saved inference",origin:"Assistant inference",
          scope:{},messages:[{kind:"conversations",id:"second-message",conversation_id:"second",date:"2026-12-24"}],evidence:[]});
        return Response.json({id:"memory"});
      }
      assert.equal(path,"/api/chat/delete");
      assert.equal(data.conversation_id,"second");
      if (!data.token) return Response.json({token:"reviewed",messages:turns.second,remove:memories,keep:[]});
      assert.equal(data.token,"reviewed");
      entries.pop();
      memories.pop();
      return Response.json({deleted:"second"});
    });
  await app.heading("Upload");
  await app.user.click(app.button("Chat"));
  await app.ui.findByText("first question");
  const draft = app.ui.getByLabelText("Draft question");
  await app.user.type(draft,"Keep this draft");
  await app.user.selectOptions(app.ui.getByLabelText("Conversation"),"1");
  await app.ui.findByText("second question");
  assert.equal(draft.value,"");
  await app.user.click(app.button("Remember"));
  await app.ui.findByText("Saved inference");
  await app.user.click(app.button("conversations · 2026-12-24"));
  await app.ui.findByText("second question");
  await app.user.click(app.button("Delete conversation"));
  await app.ui.findByText("Memories to remove (1)");
  await app.user.click(app.button("Cancel"));
  assert.equal(actions.length,2);
  await app.user.click(app.button("Delete conversation"));
  await app.user.click(await app.ui.findByRole("button",{name:"Delete permanently"}));
  await app.user.selectOptions(app.ui.getByLabelText("Conversation"),"0");
  await app.ui.findByText("first question");
  assert.equal(draft.value,"Keep this draft");
  assert.equal(actions.length,4);
  assert.ok(!app.ui.queryByText("second question"));
});
