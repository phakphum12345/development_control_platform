const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const vm = require("node:vm");

function harness(seedStorage = [], durableTasks = []) {
  const ids = [
    "wp-refresh", "wp-play", "wp-pause", "wp-resume", "wp-stop", "wp-next",
    "wp-reset-review", "wp-status", "wp-persistence", "wp-open-issues", "wp-open-prs",
    "wp-ready", "wp-plannable", "wp-blocked", "wp-linked-prs", "wp-mode", "wp-current",
    "wp-refreshed", "wp-active-task", "wp-worker-note", "wp-durable-tasks", "wp-durable-state", "wp-queue"
  ];
  const elements = Object.fromEntries(ids.map((id) => [id, {
    id, textContent: "", innerHTML: "", dataset: {}, disabled: false,
    listeners: {}, addEventListener(type, callback) { this.listeners[type] = callback; },
    querySelectorAll() { return []; }
  }]));
  const documentListeners = {};
  const document = {
    readyState: "loading",
    getElementById(id) { return elements[id] || null; },
    addEventListener(type, callback) { documentListeners[type] = callback; }
  };
  const storage = new Map(seedStorage);
  const localStorage = {
    getItem(key) { return storage.get(key) ?? null; },
    setItem(key, value) { storage.set(key, value); }
  };
  const issues = [
    { number: 1, title: "Ready root", state: "open", html_url: "https://github.com/x/y/issues/1",
      labels: [{ name: "dcp:automation-ready" }], body: "## Acceptance Criteria\n- Reject Play when the submitted source SHA differs from the server-fetched main SHA.\n- Reject enqueue when the Issue lacks the automation-ready label or a measurable Acceptance Criteria bullet." },
    { number: 2, title: "Depends on root", state: "open", html_url: "https://github.com/x/y/issues/2",
      labels: [{ name: "dcp:automation-ready" }], body: "## Dependencies\n- #1" },
    { number: 3, title: "Already has PR", state: "open", html_url: "https://github.com/x/y/issues/3",
      labels: [], body: "" },
    { number: 4, title: "Missing dependency", state: "open", html_url: "https://github.com/x/y/issues/4",
      labels: [{ name: "dcp:automation-ready" }], body: "Dependencies: #99" },
    { number: 5, title: "Explicit PR reference", state: "open", html_url: "https://github.com/x/y/issues/5",
      labels: [], body: "Tracking PR #31" },
    { number: 6, title: "Closed prerequisite", state: "closed", html_url: "https://github.com/x/y/issues/6",
      labels: [], body: "" },
    { number: 7, title: "Depends on closed prerequisite", state: "open", html_url: "https://github.com/x/y/issues/7",
      labels: [{ name: "dcp:automation-ready" }], body: "Depends on: #6" },
    { number: 8, title: "Cycle member A", state: "open", html_url: "https://github.com/x/y/issues/8",
      labels: [{ name: "dcp:automation-ready" }], body: "Depends on: #9" },
    { number: 9, title: "Cycle member B", state: "open", html_url: "https://github.com/x/y/issues/9",
      labels: [{ name: "dcp:automation-ready" }], body: "Depends on: #8" },
    { number: 10, title: "Human-plannable task", state: "open", html_url: "https://github.com/x/y/issues/10",
      labels: [], body: "## Acceptance Criteria\n- Verify the expected behavior" },
    { number: 11, title: "<img src=x onerror=alert(1)>", state: "open", html_url: "https://github.com/x/y/issues/11",
      labels: [], body: "" }
  ];
  const pulls = [
    { number: 30, title: "Fixes issue #3", body: "Closes #3",
      html_url: "https://github.com/x/y/pull/30", draft: false, state: "open" },
    { number: 31, title: "Related implementation", body: "Related: #5",
      html_url: "https://github.com/x/y/pull/31", draft: true, state: "open" }
  ];
  const calls = [];
  const fetch = async (url, options = {}) => {
    if (url.includes("/git/ref/heads/main")) {
      return { ok: true, status: 200, json: async () => ({ object: { sha: "a".repeat(40) } }) };
    }
    if (url === "/api/auth/session") {
      return { ok: true, status: 200, json: async () => ({ authenticated: true, csrfToken: "c".repeat(64) }) };
    }
    if (url === "/api/automation/tasks" && (!options.method || options.method === "GET")) {
      return { ok: true, status: 200, json: async () => ({ execution_enabled: false, tasks: durableTasks }) };
    }
    if (url === "/api/automation/tasks/plan" && options.method === "POST") {
      calls.push({ url, options, payload: JSON.parse(options.body) });
      return { ok: true, status: 200, json: async () => ({
        execution_enabled: false, accepted: 2,
        tasks: [
          { task_id: "task-1", state: "ELIGIBLE", source_sha: "a".repeat(40), updated_at: "2026-12-07T10:00:00Z" },
          { task_id: "task-2", state: "ELIGIBLE", source_sha: "a".repeat(40), updated_at: "2026-12-07T10:00:00Z" }
        ]
      }) };
    }
    const data = url.includes("/issues?") ? issues : pulls;
    return { ok: true, status: 200, headers: { get() { return "59"; } }, json: async () => data };
  };
  const context = { document, localStorage, fetch, Date, Promise, console };
  vm.runInNewContext(fs.readFileSync("dashboard/work-playlist.js", "utf8"), context);
  documentListeners.DOMContentLoaded();
  return { elements, storage, calls };
}

test("live playlist builds dependency-aware fail-closed statuses and controls persist", async () => {
  const { elements, storage, calls } = harness();
  await new Promise((resolve) => setImmediate(resolve));
  assert.equal(elements["wp-open-issues"].textContent, 10);
  assert.equal(elements["wp-open-prs"].textContent, 2);
  assert.equal(elements["wp-ready"].textContent, 2);
  assert.equal(elements["wp-plannable"].textContent, 1);
  assert.equal(elements["wp-blocked"].textContent, 1);
  assert.match(elements["wp-queue"].innerHTML, /NEEDS_TRIAGE|PR_OPEN/);
  assert.match(elements["wp-queue"].innerHTML, /DEPENDENCY_CYCLE/);
  assert.match(elements["wp-queue"].innerHTML, /&lt;img src=x onerror=alert\(1\)&gt;/);
  assert.doesNotMatch(elements["wp-queue"].innerHTML, /<img src=x onerror=alert\(1\)>/);
  assert.match(elements["wp-worker-note"].textContent, /durable planning tasks only/i);

  await elements["wp-play"].listeners.click();
  assert.equal(elements["wp-mode"].textContent, "PLANNING");
  assert.equal(calls.length, 1);
  assert.equal(calls[0].payload.queue.ready_queue.length, 2);
  assert.equal(calls[0].payload.queue.ready_queue[0].hasAcceptanceCriteria, true);
  assert.equal(calls[0].payload.queue.policy.mutations_enabled, false);
  assert.equal(calls[0].payload.queue.policy.code_execution_enabled, false);
  assert.equal(elements["wp-durable-tasks"].textContent, "2");
  assert.match(elements["wp-durable-state"].textContent, /ELIGIBLE · main a{12}/);
  assert.match(elements["wp-durable-state"].textContent, /task updated/);
  assert.equal(elements["wp-durable-state"].title, "a".repeat(40));
  elements["wp-pause"].listeners.click();
  assert.equal(elements["wp-mode"].textContent, "PAUSED");
  elements["wp-resume"].listeners.click();
  assert.equal(elements["wp-mode"].textContent, "PLANNING");
  elements["wp-next"].listeners.click();
  assert.equal(elements["wp-current"].textContent, "#7");
  elements["wp-stop"].listeners.click();
  assert.equal(elements["wp-mode"].textContent, "STOPPED");
  assert.match(elements["wp-status"].textContent, /durable plans were not cancelled or modified/i);
  assert.equal(calls.length, 1, "local Stop must not mutate or cancel durable plans");
  assert.ok(storage.has("dcp.work-playlist.v1"));
});


test("playlist checkpoint restores local pause and selection without dispatching work", async () => {
  const first = harness();
  await new Promise((resolve) => setImmediate(resolve));
  await first.elements["wp-play"].listeners.click();
  first.elements["wp-pause"].listeners.click();
  assert.equal(first.elements["wp-mode"].textContent, "PAUSED");

  const restored = harness(first.storage);
  await new Promise((resolve) => setImmediate(resolve));
  assert.equal(restored.elements["wp-mode"].textContent, "PAUSED");
  assert.equal(restored.elements["wp-current"].textContent, "#1");
  assert.equal(restored.calls.length, 0, "page recovery must not enqueue or dispatch work");

  restored.elements["wp-resume"].listeners.click();
  assert.equal(restored.elements["wp-mode"].textContent, "PLANNING");
  assert.equal(restored.calls.length, 0, "local Resume must not dispatch or execute work");
});


test("durable task view exposes retry, unknown, and dead-letter states without lease internals", async () => {
  const { elements } = harness([], [
    {
      task_id: "task-retry",
      issue_number: 42,
      state: "RETRY_WAIT",
      source_sha: "b".repeat(40),
      attempt_count: 2,
      max_attempts: 3,
      last_error_code: "PLANNING_FAILED",
      retry_after: "2026-12-20T03:10:00Z",
      updated_at: "2026-12-20T03:05:00Z"
    },
    {
      task_id: "task-unknown",
      issue_number: 43,
      state: "UNKNOWN",
      source_sha: "b".repeat(40),
      attempt_count: 1,
      max_attempts: 3,
      updated_at: "2026-12-20T03:06:00Z"
    },
    {
      task_id: "task-dead-letter",
      issue_number: 44,
      state: "DEAD_LETTER",
      source_sha: "b".repeat(40),
      attempt_count: 3,
      max_attempts: 3,
      last_error_code: "PLANNING_FAILED",
      dead_lettered_at: "2026-12-20T03:07:00Z",
      updated_at: "2026-12-20T03:07:00Z"
    }
  ]);
  await new Promise((resolve) => setImmediate(resolve));
  const status = elements["wp-durable-state"].textContent;
  assert.match(status, /RETRY_WAIT/);
  assert.match(status, /PLANNING_FAILED/);
  assert.match(status, /2\/3 attempts/);
  assert.match(status, /retry after/);
  assert.match(status, /UNKNOWN · operator recovery required/);
  assert.match(status, /DEAD_LETTER/);
  assert.match(status, /3\/3 attempts/);
  assert.match(status, /dead-lettered/);
  assert.equal(elements["wp-durable-tasks"].textContent, "3");
});



test("durable task view distinguishes fenced cancellation request from completed cancellation", async () => {
  const { elements } = harness([], [
    {
      task_id: "task-cancel-requested",
      issue_number: 51,
      state: "CANCEL_REQUESTED",
      source_sha: "c".repeat(40),
      attempt_count: 1,
      max_attempts: 3,
      cancel_requested_at: "2026-12-20T03:10:00Z",
      updated_at: "2026-12-20T03:10:00Z"
    },
    {
      task_id: "task-cancelled",
      issue_number: 52,
      state: "CANCELLED",
      source_sha: "c".repeat(40),
      attempt_count: 1,
      max_attempts: 3,
      cancel_requested_at: "2026-12-20T03:11:00Z",
      updated_at: "2026-12-20T03:12:00Z"
    }
  ]);
  await new Promise((resolve) => setImmediate(resolve));
  const status = elements["wp-durable-state"].textContent;
  assert.match(status, /CANCEL_REQUESTED · awaiting fenced worker acknowledgement/);
  assert.match(status, /CANCELLED · cancellation complete/);
  assert.match(status, /requested/);
});
