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
      let status = "NEEDS_TRIAGE";
      if (prs.length > 1) status = "MULTIPLE_PRS";
      else if (prs.length === 1) status = "PR_OPEN";
      else if (missing.length) status = "UNKNOWN";
      else if (openDeps.length) status = "BLOCKED";
      else if (readyLabel) status = "READY";
      return {
        number: Number(issue.number), title: issue.title || "",
        url: issue.html_url || "", updatedAt: issue.updated_at || "",
        labels: labelsOf(issue), dependencies, openDependencies: openDeps,
        missingDependencies: missing, pullRequests: prs.map((pr) => ({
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
    const ready = rows.filter((row) => row.status === "READY");
    const ordered = [];
    const remaining = new Map(ready.map((row) => [row.number, row]));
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
        ready: readyOrder.length,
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
    $("wp-blocked").textContent = summary ? summary.blocked : "—";
    $("wp-linked-prs").textContent = summary ? summary.linkedPRs : "—";
    $("wp-mode").textContent = state.mode;
    $("wp-current").textContent = state.selected ? "#" + state.selected : "None";
    $("wp-refreshed").textContent = state.refreshedAt ? new Date(state.refreshedAt).toLocaleString() : "Not refreshed";
    $("wp-play").disabled = refreshing || !summary || !summary.ready;
    $("wp-pause").disabled = state.mode !== "PLAYING";
    $("wp-resume").disabled = state.mode !== "PAUSED";
    $("wp-stop").disabled = state.mode === "STOPPED";
    $("wp-next").disabled = refreshing || !summary || !summary.ready;
    const active = currentRow();
    $("wp-active-task").textContent = active
      ? "#" + active.number + " — " + active.title
      : "No eligible task selected";
    $("wp-worker-note").textContent =
      "Planner mode only. No code, branch, issue, PR, runner, or deployment actions are performed. Worker execution is not connected yet.";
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
      setMessage("Live GitHub snapshot loaded. " + queue.summary.openIssues + " open issues and " +
        queue.summary.openPRs + " open PRs; " + queue.summary.ready + " explicitly eligible items.", "ready");
    } catch (error) {
      setMessage("Refresh failed: " + error.message + ". Existing checkpoint was preserved.", "error");
    } finally {
      refreshing = false;
      $("wp-refresh").disabled = false;
      render();
    }
  }
  function play() {
    if (!state.summary?.ready) return;
    state.mode = "PLAYING";
    if (!state.selected || !state.readyOrder.includes(state.selected)) {
      state.cursor = 0; state.selected = state.readyOrder[0];
    }
    persist(); render();
    setMessage("Playlist started in planner mode. Use Next Eligible to advance; no worker is connected.", "ready");
  }
  function pause() {
    if (state.mode !== "PLAYING") return;
    state.mode = "PAUSED"; persist(); render();
    setMessage("Planner paused. No repository work was running.", "ready");
  }
  function resume() {
    if (state.mode !== "PAUSED") return;
    state.mode = "PLAYING"; persist(); render();
    setMessage("Planner resumed from its saved selection. No worker is connected.", "ready");
  }
  function stop() {
    state.mode = "STOPPED"; state.selected = null; state.cursor = -1;
    persist(); render(); setMessage("Planner stopped. Saved review marks were retained.", "ready");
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