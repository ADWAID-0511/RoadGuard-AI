const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const test = require("node:test");
const vm = require("node:vm");

const html = fs.readFileSync(path.join(__dirname, "index.html"), "utf8");
const switchFunction = html.match(/async function switchModel\(key\) \{[\s\S]*?\n\}/)?.[0];
assert.ok(switchFunction, "model switch function must exist in the application");

function createHarness({ createSession, current = null } = {}) {
  const status = { text: "" };
  const choice = { disabled: false, value: "production" };
  const calls = [];
  const production = { release: async () => calls.push("release production") };
  const harness = {
    MODEL_PATHS: {
      production: "models/yolo11n.onnx",
      candidate: "models/yolo11n_citizen_candidate.onnx",
    },
    session: production,
    activeModelKey: "production",
    inferenceQueue: Promise.resolve(),
    current,
    liveKind: null,
    HTMLImageElement: class HTMLImageElement {},
    $: (id) => id === "modelChoice" ? choice : status,
    setStatus: (text) => { status.text = text; },
    detectStill: async (_image, w, h) => calls.push(`redetect ${w}x${h}`),
    ort: {
      InferenceSession: {
        create: async (...args) => {
          calls.push(args);
          return createSession ? createSession(...args) : { release: async () => calls.push("release candidate") };
        },
      },
    },
  };
  vm.runInNewContext(switchFunction, harness);
  harness.choice = choice;
  harness.status = status;
  harness.calls = calls;
  harness.invoke = harness.switchModel;
  return harness;
}

test("production remains default and the candidate is explicitly experimental", () => {
  assert.match(html, /<option value="production" selected>Production YOLO11n \(default\)<\/option>/);
  assert.match(html, /<option value="candidate">Citizen-tuned YOLO11n \(experimental\)<\/option>/);
  assert.match(html, /candidate: "models\/yolo11n_citizen_candidate\.onnx"/);
  assert.match(html, /executionProviders: \["wasm"\]/);
  assert.match(html, /session = await ort\.InferenceSession\.create\("models\/yolo11n\.onnx"[\s\S]*?\$\("modelChoice"\)\.disabled = false;/);
});

test("candidate switches after queued inference and reruns a still image", async () => {
  let releaseQueuedInference;
  const priorInference = new Promise((resolve) => { releaseQueuedInference = resolve; });
  const image = Object.assign(new (class extends Object {})(), { naturalWidth: 1280, naturalHeight: 720 });
  const h = createHarness({ current: image });
  h.HTMLImageElement = image.constructor;
  h.inferenceQueue = priorInference;
  h.choice.value = "candidate";
  const switching = h.invoke("candidate");
  await Promise.resolve();
  assert.equal(h.calls.length, 0, "model creation waits until queued inference finishes");
  releaseQueuedInference();
  await switching;
  assert.equal(h.activeModelKey, "candidate");
  assert.equal(h.choice.value, "candidate");
  assert.equal(h.choice.disabled, false);
  assert.equal(h.status.text, "Experimental citizen candidate active.");
  assert.ok(h.calls.some((call) => Array.isArray(call) && call[0] === "models/yolo11n_citizen_candidate.onnx"));
  assert.ok(h.calls.includes("release production"));
  assert.ok(h.calls.includes("redetect 1280x720"));
});

test("a failed model load keeps the currently active production session", async () => {
  const h = createHarness({ createSession: async () => { throw new Error("not found"); } });
  const production = h.session;
  await h.invoke("candidate");
  assert.equal(h.session, production);
  assert.equal(h.activeModelKey, "production");
  assert.equal(h.choice.value, "production");
  assert.match(h.status.text, /Model switch failed; production model remains active: not found/);
  assert.equal(h.choice.disabled, false);
});
