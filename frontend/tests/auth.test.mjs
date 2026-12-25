import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import { setTimeout as delay } from "node:timers/promises";
import { JSDOM } from "jsdom";

test("signup disclosure, account changes, stale responses and expiry", async t => {
  const { window } = new JSDOM(readFileSync("public/index.html"), {
    url: "https://localhost/", runScripts: "outside-only",
  });
  t.after(() => window.close());
  const doc = window.document;
  const text = () => doc.body.textContent;
  const click = label => [...doc.querySelectorAll("button")].find(b => b.textContent === label).click();
  const wait = async label => {
    for (let i = 0; i < 100 && !text().includes(label); i++) await delay(10);
    assert.ok(text().includes(label), label);
  };
  let channel, user, delayed, interrupted = true;
  window.BroadcastChannel = class {
    constructor() { channel = this; }
    postMessage() {}
  };
  window.fetch = async (url, options) => {
    if (url === "/api/profile") return Response.json({}, { status: 503 });
    if (url.endsWith("/models")) return Response.json({ revision: "deployment-1", choices: {
      operator: { mode: "local", provider: "ollama", model: "operator-model" },
      analyst: { mode: "hosted", provider: "openai", model: "analyst-model" },
      embedding: { mode: "local", provider: "ollama", model: "embedding-model" },
    } });
    if (url.endsWith("/session")) {
      const response = user ? Response.json({ username: user, setupComplete: false, recordTypes: [] })
        : Response.json({}, { status: 401 });
      if (delayed) await delayed;
      return response;
    }
    assert.equal(options.method, "POST");
    assert.equal(options.headers["X-PowerAgent"], "1");
    if (url.endsWith("/register")) assert.equal(JSON.parse(options.body).modelDisclosure, "deployment-1");
    if (url.endsWith("/logout") && interrupted) {
      interrupted = false;
      throw Error("offline");
    }
    user = url.endsWith("/logout") || url.endsWith("/reset") ? undefined : JSON.parse(options.body).username;
    return Response.json({ ok: true });
  };
  const fill = name => {
    for (const input of doc.querySelectorAll("input:not([type=hidden])")) {
      input.value = input.name === "username" ? name : crypto.randomUUID();
    }
  };
  window.eval(readFileSync("dist/app.js", "utf8"));
  await wait("Sign in");
  click("Create account");
  await wait("Analyst · hosted");
  assert.match(text(), /Operator · local/);
  assert.match(text(), /sensitive information/);
  fill("alpha");
  click("Create account");
  await wait("Signed in as alpha");
  assert.match(text(), /Profile setup/);

  let resolve;
  delayed = new Promise(r => { resolve = r; });
  window.dispatchEvent(new window.Event("focus"));
  delayed = null;
  click("Sign out");
  await wait("Retry sign out");
  window.dispatchEvent(new window.Event("focus"));
  await delay(30);
  assert.doesNotMatch(text(), /alpha/);
  click("Retry sign out");
  await wait("Sign in");
  assert.ok([...doc.querySelectorAll("input")].every(input => !input.value));
  click("Reset password");
  await wait("New password");
  fill("beta");
  click("Reset password");
  await wait("Password changed");
  fill("beta");
  click("Sign in");
  await wait("Signed in as beta");
  resolve();
  await delay(30);
  assert.doesNotMatch(text(), /alpha/);
  assert.match(text(), /Signed in as beta/);
  user = undefined;
  channel.onmessage();
  await wait("Sign in");
  assert.doesNotMatch(text(), /beta/);
  assert.equal(window.localStorage.length + window.sessionStorage.length, 0);
});
