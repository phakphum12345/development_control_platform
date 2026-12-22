/* DCP Work Playlist — live GitHub read-only planner.
 * Playlist controls persist locally and never imply code execution or repository writes.
 */
(() => {
  "use strict";
  const REPO = "phakphum12345/development_control_platform";
  const API = "https://api.github.com/repos/" + REPO;
  const STORAGE_KEY = "dcp.work-playlist.v1";
  const $ = (id) => document.getElementById(id);
  const esc = (value) => String(value ?? "").replace(/[&<>"']/g, (c) => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"
  })[c]);
  const initial = () => ({
    version: 1, mode: "STOPPED", selected: null, cursor: -1,
    reviewed: [], refreshedAt: null, issues: [], pullRequests: [], summary: null, readyRows: [], readyOrder: []
  });
  let state = loadState();
  let refreshing = false;
  let durableTaskCount = null;

  function loadState() {
    try {
      const value = JSON.parse(localStorage.getItem(STORAGE_KEY) || "null");
      if (!value || value.version !== 1 || !Array.isArray(value.reviewed)) return initial();
      return { ...initial(), ...value, issues: [], pullRequests: [], summary: null, readyRows: [], readyOrder: [] };
    } catch (_) { return initial(); }
  }
  function persist() {
    const durable = {
      version: 1, mode: state.mode, selected: state.selected, cursor: state.cursor,
      reviewed: state.reviewed.slice(0, 500), refreshedAt: state.refreshedAt
    };
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify(durable));
      $("wp-persistence").textContent = "Checkpoint saved in this browser";
    } catch (_) {
      $("wp-persistence").textContent = "Local checkpoint unavailable — browser storage is blocked or full";
    }
  }
  async function githubAll(path) {
    let url = API + path;
    const items = [];
    let pages = 0;
    while (url && pages < 10) {
      const response = await fetch(url, {
        headers: { Accept: "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28" },
        cache: "no-store"
      });
      if (!response.ok) {
        const remaining = response.headers.get("X-RateLimit-Remaining");
        throw new Error("GitHub API HTTP " + response.status +
          (remaining === "0" ? " — public API rate limit reached" : ""));
      }
      const page = await response.json();
      if (!Array.isArray(page)) throw new Error("GitHub API returned an invalid list response");
      items.push(...page);
      const link = response.headers.get("Link") || "";
      const next = link.match(/<([^>]+)>;\s*rel="next"/i);
      url = next ? next[1] : null;
      pages++;
    }
    if (url) throw new Error("GitHub pagination exceeded the safe 10-page limit");
    return items;
  }
  async function githubGet(path) {
    const response = await fetch(API + path, {
      headers: { Accept: "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28" },
      cache: "no-store"
    });
    if (!response.ok) throw new Error("GitHub API HTTP " + response.status);
    return response.json();
  }
  function durableStatus(tasks) {
    if (!tasks.length) return "No durable tasks";
    const states = [...new Set(tasks.map((task) => String(task.state || "UNKNOWN")))];
    const sources = [...new Set(tasks.map((task) => task.source_sha)
      .filter((sha) => typeof sha === "string" && /^[0-9a-f]{40}$/.test(sha)))];
    const updated = tasks.map((task) => task.updated_at)
      .filter((value) => typeof value === "string" && Number.isFinite(Date.parse(value)))
      .sort().at(-1);
    const status = states.join(", ");
    const source = sources.length === 1 ? "main " + sources[0].slice(0, 12)
      : sources.length > 1 ? sources.length + " source snapshots" : "source unavailable";
    const timestamp = updated ? "task updated " + new Date(updated).toLocaleString() : "update time unavailable";
    const attention = tasks
      .filter((task) => [
        "BLOCKED", "FAILED", "RETRY_WAIT", "DEAD_LETTER",
        "UNKNOWN", "CANCEL_REQUESTED", "CANCELLED"
      ].includes(String(task.state || "").toUpperCase()))
      .slice(0, 3)
      .map((task) => {
        const state = String(task.state || "UNKNOWN").toUpperCase();
        const issue = Number.isInteger(task.issue_number) ? "#" + task.issue_number + " " : "";
        const reason = task.last_error_code || (
          state === "UNKNOWN" ? "operator recovery required" :
          state === "CANCEL_REQUESTED" ? "awaiting fenced worker acknowledgement" :
          state === "CANCELLED" ? "cancellation complete" :
          state === "DEAD_LETTER" ? "retry budget exhausted" : ""
        );
        const attempts = Number.isInteger(task.attempt_count) && Number.isInteger(task.max_attempts)
          ? " (" + task.attempt_count + "/" + task.max_attempts + " attempts)" : "";
        const retry = state === "RETRY_WAIT" && typeof task.retry_after === "string" && Number.isFinite(Date.parse(task.retry_after))
          ? " · retry after " + new Date(task.retry_after).toLocaleString() : "";
        const terminalAt = state === "DEAD_LETTER" && typeof task.dead_lettered_at === "string"
          ? " · dead-lettered " + new Date(task.dead_lettered_at).toLocaleString() : "";
        const cancelAt = state === "CANCEL_REQUESTED" && typeof task.cancel_requested_at === "string"
          ? " · requested " + new Date(task.cancel_requested_at).toLocaleString() : "";
        return issue + state + (reason ? " · " + reason : "") + attempts + retry + terminalAt + cancelAt;
      });
    return status + " · " + source + " · " + timestamp +
      (attention.length ? " · " + attention.join(" | ") : "");
  }
  async function refreshDurableTasks() {
    const response = await fetch("/api/automation/tasks", {
      method: "GET", credentials: "same-origin", cache: "no-store",
      headers: { Accept: "application/json" }
    });
    if (!response.ok) throw new Error("Dashboard task API HTTP " + response.status);
    const data = await response.json();
    if (data.execution_enabled !== false || !Array.isArray(data.tasks)) {
      throw new Error("Dashboard returned an invalid worker task status");
    }
    durableTaskCount = data.tasks.length;
    const metric = $("wp-durable-tasks");
    if (metric) metric.textContent = String(durableTaskCount);
    const status = $("wp-durable-state");
    if (status) {
      status.textContent = durableStatus(data.tasks);
      status.title = [...new Set(data.tasks.map((task) => task.source_sha).filter(Boolean))].join("\n");
    }
    return data.tasks;
  }
  function labelsOf(issue) {
    return (issue.labels || []).map((label) => typeof label === "string" ? label : label.name || "");
  }
  function dependenciesOf(body) {
    const found = new Set();
    const text = String(body || "");
    const line = /^\s*(?:depends on|dependencies|blocked by)\s*:\s*(.+?)\s*$/gim;
    let match;
    while ((match = line.exec(text))) {
      for (const n of match[1].matchAll(/#(\d+)/g)) found.add(Number(n[1]));
    }
    const section = /^#{1,6}\s*dependencies\s*$([\s\S]*?)(?=^#{1,6}\s|$(?![\s\S]))/gim;
    while ((match = section.exec(text))) {
      for (const row of match[1].split(/\r?\n/)) {
        if (/^\s*[-*]\s*parent\b/i.test(row)) continue;
        if (/^\s*[-*]\s*(?:issue\s+)?#\d+/i.test(row)) {
          for (const n of row.matchAll(/#(\d+)/g)) found.add(Number(n[1]));
        }
      }
    }
    return [...found].sort((a, b) => a - b);
  }
  function hasAcceptanceCriteria(body) {
    const text = String(body || "");
    const match = text.match(/^#{1,6}\s*(?:acceptance(?: criteria)?|definition of done)\s*$([\s\S]*?)(?=^#{1,6}\s|$(?![\s\S]))/im);
    if (!match) return false;
    return match[1].split(/\r?\n/).some((line) => /^\s*(?:[-*]|\d+\.)\s+\S/.test(line));
  }
  function linkedPullRequests(issue, pulls) {
    const n = Number(issue.number);
    const issueBody = String(issue.body || "");
    return pulls.filter((pr) => {
      const body = String(pr.body || "");
      const title = String(pr.title || "");
      const closes = new RegExp("\\b(?:close[sd]?|fix(?:es|ed)?|resolve[sd]?)\\s+#?" + n + "\\b", "i");
      const issueReference = new RegExp("\\b(?:issue|work item|work package|related(?: work)?)\\s*:?\\s*#" + n + "\\b", "i");
      const issuePRReference = new RegExp("\\b(?:PR|pull request)\\s*#?" + Number(pr.number) + "\\b", "i");
      const wp = new RegExp("\\bWP[- ]?" + n + "\\b", "i");
      return closes.test(body) || issueReference.test(body) || wp.test(title) || wp.test(body) || issuePRReference.test(issueBody);
    });
  }
  function buildQueue(issues, pulls) {
    const byNumber = new Map(issues.map((item) => [Number(item.number), item]));
    const openIssues = issues.filter((item) => item.state === "open");
    const rows = openIssues.map((issue) => {
      const dependencies = dependenciesOf(issue.body);
      const missing = dependencies.filter((n) => !byNumber.has(n));
      const openDeps = dependencies.filter((n) => byNumber.has(n) && byNumber.get(n).state === "open");
      const prs = linkedPullRequests(issue, pulls);
      const readyLabel = labelsOf(issue).includes("dcp:automation-ready");
      const acceptanceCriteria = hasAcceptanceCriteria(issue.body);
      let status = "NEEDS_TRIAGE";
      if (prs.length > 1) status = "MULTIPLE_PRS";
      else if (prs.length === 1) status = "PR_OPEN";
      else if (missing.length) status = "UNKNOWN";
      else if (openDeps.length) status = "BLOCKED";
      else if (readyLabel && acceptanceCriteria) status = "READY";
      else if (readyLabel) status = "NEEDS_TRIAGE";
      else if (acceptanceCriteria) status = "PLANNABLE";
      return {
        number: Number(issue.number), title: issue.title || "",
        url: issue.html_url || "", updatedAt: issue.updated_at || "",
        labels: labelsOf(issue), dependencies, openDependencies: openDeps,
        missingDependencies: missing, hasAcceptanceCriteria: acceptanceCriteria,
        pullRequests: prs.map((pr) => ({
          number: Number(pr.number), title: pr.title || "", url: pr.html_url || "",
          draft: pr.draft === true, state: pr.state || "open"
        })), status
      };
    });
    const rowByNumber = new Map(rows.map((row) => [row.number, row]));
    const cycleMembers = new Set();
    const visited = new Set();
    const activePath = [];
    const activeIndex = new Map();
    function visitDependency(number) {
      if (activeIndex.has(number)) {
        for (const member of activePath.slice(activeIndex.get(number))) cycleMembers.add(member);
        return;
      }
      if (visited.has(number)) return;
      visited.add(number);
      activeIndex.set(number, activePath.length);
      activePath.push(number);
      const row = rowByNumber.get(number);
      for (const dependency of row?.openDependencies || []) visitDependency(dependency);
      activePath.pop();
      activeIndex.delete(number);
    }
    for (const row of rows) {
      if (row.status !== "PR_OPEN" && row.status !== "MULTIPLE_PRS") visitDependency(row.number);
    }
    for (const row of rows) {
      if (cycleMembers.has(row.number) && row.status === "BLOCKED") row.status = "DEPENDENCY_CYCLE";
    }
    const planItems = rows.filter((row) => row.status === "READY" || row.status === "PLANNABLE");
    const ordered = [];
    const remaining = new Map(planItems.map((row) => [row.number, row]));
    while (remaining.size) {
      const next = [...remaining.values()]
        .filter((row) => row.dependencies.every((dep) => !remaining.has(dep)))
        .sort((a, b) => a.number - b.number)[0];
      if (!next) break;
      ordered.push(next);
      remaining.delete(next.number);
    }
    for (const row of remaining.values()) row.status = "DEPENDENCY_CYCLE";
    const readyOrder = ordered.map((row) => row.number);
    const byId = new Map(rows.map((row) => [row.number, row]));
    return {
      rows: rows.sort((a, b) => a.number - b.number),
      readyOrder,
      summary: {
        openIssues: rows.length, openPRs: pulls.length,
        ready: rows.filter((row) => row.status === "READY").length,
        plannable: rows.filter((row) => row.status === "PLANNABLE").length,
        blocked: rows.filter((row) => row.status === "BLOCKED").length,
        linkedPRs: rows.filter((row) => row.status === "PR_OPEN").length,
        multiplePRs: rows.filter((row) => row.status === "MULTIPLE_PRS").length,
        unknown: rows.filter((row) => row.status === "UNKNOWN" || row.status === "DEPENDENCY_CYCLE").length,
        needsTriage: rows.filter((row) => row.status === "NEEDS_TRIAGE").length
      },
      readyRows: readyOrder.map((n) => byId.get(n))
    };
  }
  function setMessage(message, kind) {
    const el = $("wp-status");
    el.textContent = message;
    el.dataset.state = kind || "unknown";
  }
  function currentRow() {
    return state.readyRows.find((row) => row.number === state.selected);
  }
  function render() {
    const summary = state.summary;
    $("wp-open-issues").textContent = summary ? summary.openIssues : "—";
    $("wp-open-prs").textContent = summary ? summary.openPRs : "—";
    $("wp-ready").textContent = summary ? summary.ready : "—";
    $("wp-plannable").textContent = summary ? summary.plannable : "—";
    $("wp-blocked").textContent = summary ? summary.blocked : "—";
    $("wp-linked-prs").textContent = summary ? summary.linkedPRs : "—";
    $("wp-mode").textContent = state.mode;
    $("wp-current").textContent = state.selected ? "#" + state.selected : "None";
    $("wp-refreshed").textContent = state.refreshedAt ? new Date(state.refreshedAt).toLocaleString() : "Not refreshed";
    $("wp-play").disabled = refreshing || !summary || !summary.ready;
    $("wp-pause").disabled = state.mode !== "PLANNING";
    $("wp-resume").disabled = state.mode !== "PAUSED";
    $("wp-stop").disabled = state.mode === "STOPPED";
    $("wp-next").disabled = refreshing || !summary || !(summary.ready + summary.plannable);
    const active = currentRow();
    $("wp-active-task").textContent = active
      ? "#" + active.number + " — " + active.title
      : "No eligible task selected";
    $("wp-worker-note").textContent =
      "Play persists durable planning tasks only for Issues with the explicit dcp:automation-ready label and no unresolved dependencies or linked PR. It does not execute code, change repository files, create branches/PRs, operate Runners, or merge. Pause/Resume/Stop/Next remain local planner controls.";
    const durableMetric = $("wp-durable-tasks");
    if (durableMetric && durableTaskCount !== null) durableMetric.textContent = String(durableTaskCount);
    if (!summary) {
      $("wp-queue").innerHTML = '<div class="empty">Load live GitHub data to build the playlist.</div>';
      return;
    }
    const rows = state.issues.map((row) => {
      const selected = row.number === state.selected;
      const reviewed = state.reviewed.includes(row.number);
      const prLinks = row.pullRequests.length
        ? row.pullRequests.map((pr) => '<a href="' + esc(pr.url) + '" target="_blank" rel="noopener">PR #' + pr.number + (pr.draft ? " · Draft" : "") + '</a>').join("<br>")
        : "—";
      return '<tr class="' + (selected ? "wp-selected" : "") + '">' +
        '<td>#' + row.number + '</td><td><a href="' + esc(row.url) + '" target="_blank" rel="noopener">' + esc(row.title) + '</a>' +
        (reviewed ? '<div class="wp-reviewed">Reviewed locally</div>' : "") + '</td>' +
        '<td><span class="wp-status wp-' + row.status.toLowerCase() + '">' + esc(row.status) + '</span></td>' +
        '<td>' + (row.dependencies.length ? row.dependencies.map((n) => "#" + n).join(", ") : "—") + '</td>' +
        '<td>' + prLinks + '</td><td><button type="button" data-wp-select="' + row.number + '">Select</button> ' +
        '<button type="button" data-wp-review="' + row.number + '">' + (reviewed ? "Unmark" : "Mark reviewed") + '</button></td></tr>';
    });
    $("wp-queue").innerHTML = '<div class="table-wrap"><table><thead><tr><th>Issue</th><th>Work item</th><th>Status</th><th>Dependencies</th><th>PR</th><th>Local controls</th></tr></thead><tbody>' +
      rows.join("") + '</tbody></table></div>';
    $("wp-queue").querySelectorAll("[data-wp-select]").forEach((button) => {
      button.addEventListener("click", () => selectIssue(Number(button.dataset.wpSelect)));
    });
    $("wp-queue").querySelectorAll("[data-wp-review]").forEach((button) => {
      button.addEventListener("click", () => toggleReviewed(Number(button.dataset.wpReview)));
    });
  }
  function selectIssue(number) {
    state.selected = number;
    const index = state.readyOrder.indexOf(number);
    state.cursor = index;
    persist(); render();
  }
  function toggleReviewed(number) {
    const set = new Set(state.reviewed);
    if (set.has(number)) set.delete(number); else set.add(number);
    state.reviewed = [...set];
    persist(); render();
  }
  function nextEligible() {
    const order = state.readyOrder || [];
    if (!order.length) return;
    let cursor = state.cursor;
    for (let i = 0; i < order.length; i++) {
      cursor = (cursor + 1) % order.length;
      if (order[cursor] !== state.selected) {
        state.cursor = cursor;
        state.selected = order[cursor];
        persist(); render();
        setMessage("Selected next dependency-eligible issue. This advances the planner only; it does not execute work.", "ready");
        return;
      }
    }
    state.cursor = 0;
    state.selected = order[0];
    persist(); render();
    setMessage("Only one eligible issue is available; it remains selected.", "ready");
  }
  async function refresh() {
    if (refreshing) return;
    refreshing = true;
    $("wp-refresh").disabled = true;
    setMessage("Reading live public GitHub Issues and Pull Requests…", "unknown");
    try {
      const [issueData, pullData] = await Promise.all([
        githubAll("/issues?state=all&per_page=100"),
        githubAll("/pulls?state=open&per_page=100")
      ]);
      const issues = issueData.filter((item) => !item.pull_request);
      const queue = buildQueue(issues, pullData);
      state.issues = queue.rows;
      state.pullRequests = pullData;
      state.summary = queue.summary;
      state.readyRows = queue.readyRows;
      state.readyOrder = queue.readyOrder;
      state.refreshedAt = new Date().toISOString();
      if (state.selected && !queue.readyOrder.includes(state.selected)) {
        state.selected = null; state.cursor = -1;
      }
      persist(); render();
      refreshDurableTasks().catch(() => {
        durableTaskCount = null;
        const metric = $("wp-durable-tasks");
        if (metric) metric.textContent = "Unavailable";
        const durableState = $("wp-durable-state");
        if (durableState) durableState.textContent = "Owner API unavailable";
      });
      setMessage("Live GitHub snapshot loaded. " + queue.summary.openIssues + " open issues and " +
        queue.summary.openPRs + " open PRs; " + (queue.summary.ready + queue.summary.plannable) +
        " items available for human planning (" + queue.summary.ready + " automation-labeled, " +
        queue.summary.plannable + " plannable only).", "ready");
    } catch (error) {
      setMessage("Refresh failed: " + error.message + ". Existing checkpoint was preserved.", "error");
    } finally {
      refreshing = false;
      $("wp-refresh").disabled = false;
      render();
    }
  }
  async function play() {
    if (!state.summary || !state.summary.ready) return;
    const readyRows = state.issues.filter((row) => row.status === "READY");
    if (!readyRows.length) {
      setMessage("No Issues have the explicit dcp:automation-ready label. Human triage is required; nothing was enqueued.", "unknown");
      return;
    }
    const button = $("wp-play");
    button.disabled = true;
    setMessage("Preparing a durable, read-only planning snapshot…", "unknown");
    try {
      const [ref, sessionResponse] = await Promise.all([
        githubGet("/git/ref/heads/main"),
        fetch("/api/auth/session", { method: "GET", credentials: "same-origin", cache: "no-store",
          headers: { Accept: "application/json" } })
      ]);
      if (!ref.object || !/^[0-9a-f]{40}$/.test(ref.object.sha || "")) {
        throw new Error("GitHub main reference is invalid");
      }
      if (!sessionResponse.ok) throw new Error("Owner session is required for durable planning");
      const session = await sessionResponse.json();
      if (session.authenticated !== true || typeof session.csrfToken !== "string" || session.csrfToken.length < 16) {
        throw new Error("Owner sign-in and server-issued CSRF token are required");
      }
      const queue = {
        schema_version: 1,
        mode: "read-only-planning",
        policy: {
          ready_label: "dcp:automation-ready",
          mutations_enabled: false,
          code_execution_enabled: false,
          merge_enabled: false
        },
        summary: { ready_candidates: readyRows.length },
        ready_queue: readyRows.map((row) => ({
          number: row.number, title: row.title, url: row.url,
          revision: row.updatedAt,
          hasAcceptanceCriteria: row.hasAcceptanceCriteria,
          dependencies: row.dependencies,
          labels: row.labels, status: row.status,
          openDependencies: row.openDependencies,
          missingDependencies: row.missingDependencies,
          pullRequests: row.pullRequests
        }))
      };
      const response = await fetch("/api/automation/tasks/plan", {
        method: "POST", credentials: "same-origin", cache: "no-store",
        headers: {
          "Content-Type": "application/json", Accept: "application/json",
          "X-CSRF-Token": session.csrfToken
        },
        body: JSON.stringify({ source_sha: ref.object.sha, queue })
      });
      let data = {};
      try { data = await response.json(); } catch (_) {}
      if (!response.ok) throw new Error(data.error || ("Dashboard task API HTTP " + response.status));
      if (data.execution_enabled !== false || !Array.isArray(data.tasks)) {
        throw new Error("Dashboard did not confirm planning-only mode");
      }
      state.mode = "PLANNING";
      if (!state.selected || !state.readyOrder.includes(state.selected)) {
        state.cursor = state.readyOrder.indexOf(readyRows[0].number);
        state.selected = readyRows[0].number;
      }
      persist(); render();
      durableTaskCount = data.tasks.length;
      if ($("wp-durable-tasks")) $("wp-durable-tasks").textContent = String(durableTaskCount);
      if ($("wp-durable-state")) {
        $("wp-durable-state").textContent = durableStatus(data.tasks);
        $("wp-durable-state").title = [...new Set(data.tasks.map((task) => task.source_sha).filter(Boolean))].join("\n");
      }
      setMessage("Persisted " + data.accepted + " durable planning task(s). Playlist is PLANNING only; no worker was started and no code was executed.", "ready");
    } catch (error) {
      setMessage("Durable planning was not started: " + error.message, "error");
    } finally {
      button.disabled = !state.summary || !state.summary.ready;
    }
  }
  function pause() {
    if (state.mode !== "PLANNING") return;
    state.mode = "PAUSED"; persist(); render();
    setMessage("Local playlist paused. Existing durable plans remain unchanged; no worker is connected.", "ready");
  }
  function resume() {
    if (state.mode !== "PAUSED") return;
    state.mode = "PLANNING"; persist(); render();
    setMessage("Local playlist resumed from its saved selection. This does not dispatch or execute work.", "ready");
  }
  function stop() {
    state.mode = "STOPPED"; state.selected = null; state.cursor = -1;
    persist(); render(); setMessage("Local playlist selection stopped. Existing durable plans were not cancelled or modified; saved review marks were retained.", "ready");
  }
  function init() {
    $("wp-refresh").addEventListener("click", refresh);
    $("wp-play").addEventListener("click", play);
    $("wp-pause").addEventListener("click", pause);
    $("wp-resume").addEventListener("click", resume);
    $("wp-stop").addEventListener("click", stop);
    $("wp-next").addEventListener("click", nextEligible);
    $("wp-reset-review").addEventListener("click", () => {
      state.reviewed = []; persist(); render();
      setMessage("Local review marks cleared. GitHub data was not changed.", "ready");
    });
    render();
    if (state.refreshedAt) setMessage("Saved playlist checkpoint restored. Refresh to load current GitHub state.", "ready");
    refresh();
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init, { once: true });
  else init();
})();