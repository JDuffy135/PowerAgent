import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import { setTimeout as delay } from "node:timers/promises";
import { within } from "@testing-library/dom";
import userEvent from "@testing-library/user-event";
import { JSDOM } from "jsdom";

const bundle = readFileSync("dist/app.js", "utf8");
const alpha = { username: "alpha", setupComplete: true, recordTypes: ["workouts"] };
const beta = { username: "beta", setupComplete: true, recordTypes: [] };

async function render(t, initial) {
  const { window } = new JSDOM(readFileSync("index.html"), {
    url: "https://localhost/", runScripts: "outside-only", pretendToBeVisual: true,
  });
  t.after(() => window.close());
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
  window.fetch = async url => {
    requests.push(url);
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

test("setup completion opens Upload once, returning history opens Trends", async t => {
  const setup = await render(t, { ...alpha, setupComplete: false, recordTypes: [] });
  await setup.heading("Profile setup");
  assert.equal(setup.ui.queryByRole("navigation"), null);
  const weighed = { ...alpha, recordTypes: ["bodyweight"] };
  setup.refresh(weighed);
  await setup.heading("Upload");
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
  assert.equal(doc.activeElement, button("Upload"));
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
  assert.equal(doc.activeElement, button("Profile"));
  await user.keyboard("{Enter}{Tab}{Enter}");
  await heading("Profile");
  await user.keyboard("{Escape}");
  await delay(30);
  assert.equal(doc.activeElement, button("Open chat panel"));
  await user.keyboard("{Enter}");
  assert.equal(ui.getByLabelText("Draft question").value, "First draft");
  assert.ok(requests.every(url => url === "/api/auth/session"));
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
  assert.equal(ui.queryByRole("textbox"), null);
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
  assert.equal(window.document.querySelector("textarea"), null);
  assert.equal(window.localStorage.length + window.sessionStorage.length, 0);
});
