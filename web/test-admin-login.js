const { test } = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");

const html = fs.readFileSync(path.join(__dirname, "index.html"), "utf8");
const helperStart = html.indexOf("async function requestAdminLogin");
const helperEnd = html.indexOf("// Auth UI Event Listeners", helperStart);
const handlerStart = html.indexOf('$("btnAdminLoginSubmit").onclick = async () => {', helperEnd);
const handlerEnd = html.indexOf('$("btnLogout").onclick', handlerStart);
assert.ok(helperStart >= 0 && helperEnd > helperStart && handlerStart > helperEnd && handlerEnd > handlerStart,
  "admin login helper and handler are present");

function makeElement(value = "") {
  const classes = new Set();
  return {
    value, disabled: false, textContent: "",
    close() {},
    classList: { add(name) { classes.add(name); }, remove(name) { classes.delete(name); }, contains(name) { return classes.has(name); } }
  };
}

function makeHarness({ response, requestError } = {}) {
  const elements = new Map([
    ["adminLoginEmail", makeElement("admin@example.com")],
    ["adminLoginPass", makeElement("correct horse battery staple")],
    ["btnAdminLoginSubmit", makeElement()], ["adminLoginError", makeElement()]
  ]);
  const stored = new Map();
  const calls = { api: [], users: [], dashboard: 0, status: [] };
  const context = {
    API_BASE: "",
    $(id) { if (!elements.has(id)) elements.set(id, makeElement()); return elements.get(id); },
    fetch: async (url, options) => {
      calls.api.push({ url, options });
      if (requestError) throw requestError;
      return { ok: response.ok, json: async () => response.data };
    },
    safeApiErrorMessage(detail, fallback) { return typeof detail === "string" ? detail : fallback; },
    sessionStorage: { setItem(key, value) { stored.set(key, value); } },
    updateAuthUI(user) { calls.users.push(user); },
    setStatus(message) { calls.status.push(message); },
    async loadAdminDashboard() { calls.dashboard += 1; }
  };
  vm.runInNewContext(`${html.slice(helperStart, helperEnd)}${html.slice(handlerStart, handlerEnd)}`, context);
  return { context, elements, stored, calls };
}

test("admin login uses existing API and opens dashboard only for an admin", async () => {
  const user = { id: 7, name: "Road Admin", email: "admin@example.com", role: "admin" };
  const h = makeHarness({ response: { ok: true, data: { access_token: "jwt-demo", user } } });
  await h.elements.get("btnAdminLoginSubmit").onclick();
  assert.equal(h.calls.api.length, 1);
  assert.equal(h.calls.api[0].url, "/api/auth/login");
  assert.deepEqual(JSON.parse(h.calls.api[0].options.body), { email: "admin@example.com", password: "correct horse battery staple" });
  assert.equal(h.stored.get("rg_token"), "jwt-demo");
  assert.equal(JSON.parse(h.stored.get("rg_user")).role, "admin");
  assert.equal(h.calls.dashboard, 1);
  assert.equal(h.calls.users.length, 1);
});

test("invalid credentials are shown and do not modify the current session", async () => {
  const h = makeHarness({ response: { ok: false, data: { detail: "Incorrect email or password" } } });
  await h.elements.get("btnAdminLoginSubmit").onclick();
  assert.equal(h.elements.get("adminLoginError").textContent, "Incorrect email or password");
  assert.equal(h.elements.get("adminLoginError").classList.contains("show"), true);
  assert.equal(h.stored.size, 0);
  assert.equal(h.calls.dashboard, 0);
});

test("a citizen login response is rejected before session storage or dashboard access", async () => {
  const h = makeHarness({ response: { ok: true, data: { access_token: "citizen-jwt", user: { id: 8, role: "citizen" } } } });
  await h.elements.get("btnAdminLoginSubmit").onclick();
  assert.match(h.elements.get("adminLoginError").textContent, /does not have administrator access/);
  assert.equal(h.stored.size, 0);
  assert.equal(h.calls.dashboard, 0);
  assert.equal(h.calls.users.length, 0);
});

test("citizen login and registration remain separate from the admin panel", () => {
  assert.match(html, /id="dlgAuth"[\s\S]*id="tabLogin"[\s\S]*id="tabRegister"[\s\S]*id="formRegister"[\s\S]*Create Citizen Account/);
  assert.match(html, /id="btnAdminLogin"[\s\S]*id="dlgAdminLogin"/);
  assert.match(html, /id="dlgAdminLogin"[\s\S]*id="adminLoginEmail"[\s\S]*id="adminLoginPass"/);
  assert.doesNotMatch(html.slice(html.indexOf('id="dlgAdminLogin"'), html.indexOf("<!-- ── RoadGuard AI Dialog: Complaint Preview")), /register/i);
  assert.match(html, /fetch\(`\$\{API_BASE\}\/api\/auth\/login`/);
  assert.match(html, /fetch\(`\$\{API_BASE\}\/api\/auth\/register`/);
});

test("logout clears the existing session keys and cached user", () => {
  const start = html.indexOf("function logout(notify = true)");
  const end = html.indexOf("function openAuthModal", start);
  const removed = [];
  const context = {
    currentUser: { role: "admin" },
    sessionStorage: { removeItem(key) { removed.push(key); } },
    updateAuthUI(user) { context.currentUser = user; },
    setStatus() {}
  };
  vm.runInNewContext(`${html.slice(start, end)}; this.logout = logout;`, context);
  context.logout(false);
  assert.deepEqual(removed.sort(), ["rg_token", "rg_user"]);
  assert.equal(context.currentUser, null);
});
