const { test } = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");

const html = fs.readFileSync(path.join(__dirname, "index.html"), "utf8");
const coordStart = html.indexOf("function isValidCoordinates");
const coordEnd = html.indexOf("let citizenMap", coordStart);
const start = html.indexOf("function getAdminVisibleComplaints");
const end = html.indexOf("async function loadAdminDashboard", start);
assert.ok(coordStart >= 0 && coordEnd > coordStart && start >= 0 && end > start, "coordinate and admin helpers are present in the dashboard");
const search = { value: "" };
const context = { window: null, $(id) { assert.equal(id, "admSearch"); return search; } };
context.window = context;
vm.runInNewContext(`${html.slice(coordStart, coordEnd)}${html.slice(start, end)}; this.getAdminVisibleComplaints = getAdminVisibleComplaints; this.buildAdminCsv = buildAdminCsv; this.prepareComplaintHeatmap = prepareComplaintHeatmap; this.isValidCoordinates = isValidCoordinates;`, context);

test("admin search filters complaint number, location, citizen and description", () => {
  const complaints = [
    { complaint_number: "RG-101", address: "Ward 3", citizen_name: "Asha", description: "road crack" },
    { complaint_number: "RG-102", address: "Ward 8", citizen_email: "citizen@example.test", description: "pothole" }
  ];
  search.value = "ward 8";
  assert.deepEqual(Array.from(context.getAdminVisibleComplaints(complaints), x => x.complaint_number), ["RG-102"]);
  search.value = "road crack";
  assert.deepEqual(Array.from(context.getAdminVisibleComplaints(complaints), x => x.complaint_number), ["RG-101"]);
});

test("CSV includes useful fields, escapes quotes and neutralizes formulas", () => {
  search.value = "";
  const csv = context.buildAdminCsv([{
    complaint_number: "RG-7", address: 'Ward 2, "Main Road"', citizen_name: "=HYPERLINK(\"x\")",
    latitude: 18.5, longitude: 73.8, severity: "high", status: "SUBMITTED", detection_count: 2,
    description: "=1+1", admin_notes: "-cmd"
  }]);
  assert.match(csv, /"Complaint number"/);
  assert.match(csv, /"Address"/);
  assert.match(csv, /"Latitude"/);
  assert.match(csv, /"Severity"/);
  assert.match(csv, /"Status"/);
  assert.match(csv, /"Ward 2, ""Main Road"""/);
  assert.match(csv, /"'=HYPERLINK/);
  assert.match(csv, /"'=1\+1"/);
  assert.match(csv, /"'-cmd"/);
});

test("quick status action confirms and uses the existing admin PATCH endpoint", async () => {
  const fnStart = html.indexOf("async function updateAdminComplaintStatus");
  const fnEnd = html.indexOf("// Save and quick actions", fnStart);
  assert.ok(fnStart >= 0 && fnEnd > fnStart, "shared status handler is present");
  let approved = false;
  const elements = new Map();
  const getElement = id => {
    if (!elements.has(id)) elements.set(id, { disabled: false, value: "Municipal note", textContent: "", classList: { add() {}, remove() {} } });
    return elements.get(id);
  };
  const quickButton = { disabled: false };
  const requests = [];
  const harness = {
    API_BASE: "", currentAdminComplaint: { id: 42, complaint_number: "RG-42" },
    $(id) { return getElement(id); },
    confirm() { return approved; },
    document: { querySelectorAll() { return [quickButton]; } },
    authHeaders() { return { Authorization: "Bearer admin-token", "Content-Type": "application/json" }; },
    fetch: async (url, options) => {
      requests.push({ url, options });
      return { ok: true, json: async () => ({ id: 42, complaint_number: "RG-42", status: "ACKNOWLEDGED" }) };
    },
    async fetchAdminComplaints() {}, selectAdminComplaint() {}, setStatus() {}
  };
  vm.runInNewContext(`${html.slice(fnStart, fnEnd)}; this.update = updateAdminComplaintStatus;`, harness);
  await harness.update("ACKNOWLEDGED");
  assert.equal(requests.length, 0, "unconfirmed status changes must not submit");
  approved = true;
  await harness.update("ACKNOWLEDGED");
  assert.equal(requests.length, 1);
  assert.equal(requests[0].url, "/api/admin/complaints/42/status");
  assert.equal(requests[0].options.method, "PATCH");
  assert.deepEqual(JSON.parse(requests[0].options.body), { status: "ACKNOWLEDGED", admin_notes: "Municipal note" });
});

test("heatmap coordinate validation excludes invalid and missing GPS but accepts zero", () => {
  assert.equal(context.isValidCoordinates(0, 0), true);
  assert.equal(context.isValidCoordinates(0, 77.59), true);
  assert.equal(context.isValidCoordinates(18.5, 0), true);
  for (const [lat, lon] of [[null, 1], [1, null], [NaN, 1], [Infinity, 1], [91, 1], [1, 181], ["18.5", 73]]) {
    assert.equal(context.isValidCoordinates(lat, lon), false);
  }
  const zeroPoint = context.prepareComplaintHeatmap([
    { latitude: 0, longitude: 0, severity: "low", created_at: "2026-05-10T12:00:00Z" }
  ]);
  assert.equal(zeroPoint.hotspots[0].latitude, 0);
  assert.equal(zeroPoint.hotspots[0].longitude, 0);
});

test("heatmap data aggregates nearby GPS and applies inclusive date and severity filters", () => {
  const records = [
    { latitude: 18.5204, longitude: 73.8564, severity: "high", created_at: "2026-05-10T08:00:00Z" },
    { latitude: 18.52045, longitude: 73.85645, severity: "medium", created_at: "2026-05-10T12:00:00Z" },
    { latitude: 18.522, longitude: 73.858, severity: "low", created_at: "2026-05-10T18:00:00Z" },
    { latitude: 18.5204, longitude: 73.8564, severity: "high", created_at: "2026-04-09T12:00:00Z" },
    { latitude: null, longitude: null, severity: "high", created_at: "2026-05-10T12:00:00Z" }
  ];
  const all = context.prepareComplaintHeatmap(records, { from: "2026-05-10", to: "2026-05-10" });
  assert.equal(all.mappedCount, 3);
  assert.equal(all.excludedCoordinates, 1);
  assert.deepEqual(Array.from(all.hotspots, h => h.count), [2, 1]);
  assert.deepEqual({ ...all.hotspots[0].severity }, { high: 1, medium: 1, low: 0 });
  assert.deepEqual(Object.keys(all.hotspots[0]).sort(), ["count", "latitude", "longitude", "severity"]);
  const filtered = context.prepareComplaintHeatmap(records, { from: "2026-05-10", to: "2026-05-10", severity: "medium" });
  assert.equal(filtered.mappedCount, 1);
  assert.equal(filtered.hotspots.length, 1);
  assert.equal(filtered.hotspots[0].severity.medium, 1);
  assert.equal(context.prepareComplaintHeatmap(records, { from: "2026-05-11", to: "2026-05-10" }).invalidRange, true);
});

test("citizens are stopped before the admin dashboard opens", async () => {
  const fnStart = html.indexOf("async function loadAdminDashboard");
  const fnEnd = html.indexOf("async function fetchAdminComplaints", fnStart);
  let alerted = false;
  let modalOpened = false;
  const gate = {
    currentUser: { role: "citizen" },
    alert() { alerted = true; },
    $(id) {
      assert.equal(id, "dlgAdmin");
      return { showModal() { modalOpened = true; } };
    }
  };
  vm.runInNewContext(`${html.slice(fnStart, fnEnd)}; this.load = loadAdminDashboard;`, gate);
  await gate.load();
  assert.equal(alerted, true);
  assert.equal(modalOpened, false);
});

test("citizens cannot fetch the admin-only heatmap complaint dataset", async () => {
  const fnStart = html.indexOf("async function fetchAdminHeatmapComplaints");
  const fnEnd = html.indexOf("function initAdminMap", fnStart);
  let requested = false;
  const gate = {
    currentUser: { role: "citizen" },
    fetch() { requested = true; throw new Error("citizen request must be blocked locally"); }
  };
  vm.runInNewContext(`${html.slice(fnStart, fnEnd)}; this.fetchHeatmap = fetchAdminHeatmapComplaints;`, gate);
  await gate.fetchHeatmap();
  assert.equal(requested, false);
});

test("citizen progress marks only the current status and exposes the terminal branch", () => {
  const start = html.indexOf("function buildCitizenProgressSteps");
  const end = html.indexOf("function renderCitizenProgress", start);
  const progress = {};
  vm.runInNewContext(`${html.slice(start, end)}; this.build = buildCitizenProgressSteps;`, progress);
  for (const status of ["SUBMITTED", "ACKNOWLEDGED", "IN_PROGRESS", "RESOLVED", "REJECTED"]) {
    const steps = Array.from(progress.build(status));
    assert.equal(steps.filter(step => step.current).length, 1);
    assert.equal(steps.find(step => step.current).key === "OUTCOME" ? status : steps.find(step => step.current).key, status);
  }
  assert.equal(progress.build("RESOLVED")[3].label, "Resolved");
  assert.equal(progress.build("REJECTED")[3].label, "Rejected");
  assert.equal(progress.build("ACKNOWLEDGED")[3].label, "Resolution / rejection");
});

test("API validation errors display safe messages instead of object placeholders", () => {
  const start = html.indexOf("function safeApiErrorMessage");
  const end = html.indexOf("\n}", start) + 2;
  assert.ok(start >= 0 && end > start, "safe API error formatter is present");
  const formatter = {};
  vm.runInNewContext(`${html.slice(start, end)}; this.format = safeApiErrorMessage;`, formatter);
  assert.equal(formatter.format([
    { msg: "value is not a valid email address", input: "private-input" },
    { msg: "Name is required", input: "private-input" }
  ], "Registration failed."), "value is not a valid email address Name is required");
  assert.equal(formatter.format("Incorrect email or password", "Authentication failed."), "Incorrect email or password");
  assert.equal(formatter.format([{ input: "private-input" }], "Registration failed."), "Registration failed.");
});
