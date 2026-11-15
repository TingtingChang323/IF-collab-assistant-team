// All transcript and model text is untrusted: it is only ever inserted as text nodes.
// Behavior ids, names, and colors come from /api/behaviors; none are written here.
const $ = (id) => document.getElementById(id);
// Coaches see five stages; the pipeline steps (session.step) map onto them.
const STAGES = ["Load discussion", "Remove names", "Identify behaviors", "Your review", "Write report"];
const STAGE_OF = { UPLOADED: 0, LOADED: 1, DEIDENTIFIED: 2, IDENTIFIED: 3, AWAITING_REVIEW: 3, REVIEWED: 4, REVISED: 4, METRICS: 4, REPORTED: 5 };
const STATUS_TEXT = {
  UPLOADED: "Loading the discussion…", LOADED: "Removing participant names…", DEIDENTIFIED: "Identifying behaviors…",
  IDENTIFIED: "Preparing your review…", AWAITING_REVIEW: "Ready for your review below.",
  REVIEWED: "Updating explanations from your review…", REVISED: "Calculating group numbers…",
  METRICS: "Writing the coach report…", REPORTED: "Report ready. See below.",
};

let behaviors = [];
let samples = [];
let source = null;
let sessionId = null;
let session = null;
let reviewState = {};  // utt_id -> {labels: [...], comment}
const dark = window.matchMedia("(prefers-color-scheme: dark)");

function el(tag, props = {}, ...children) {
  const node = document.createElement(tag);
  for (const [key, value] of Object.entries(props)) {
    if (key === "class") node.className = value;
    else node.setAttribute(key, value);
  }
  node.append(...children.filter((c) => c !== null && c !== undefined));
  return node;
}

const color = (id) => { const b = behaviors.find((x) => x.id === id); return b ? (dark.matches ? b.color_dark : b.color) : "inherit"; };
const nameOf = (id) => behaviors.find((x) => x.id === id)?.name ?? id;
const labelsOf = (rec) => (rec ? rec.labels.map((l) => l.label) : []);

function chip(id, extra = "") {
  const c = el("span", { class: `chip ${extra}`, title: nameOf(id) }, nameOf(id));
  c.style.color = color(id);
  return c;
}

function showError(id, message) {
  $(id).textContent = message;
  $(id).hidden = !message;
}

async function api(path, options) {
  const resp = await fetch(path, options);
  if (!resp.ok) {
    const body = await resp.json().catch(() => ({}));
    const d = body.detail;
    const msg = typeof d === "string" ? d : d?.errors ? d.errors.join("\n") : `Request failed (${resp.status}).`;
    throw new Error(msg);
  }
  return resp.json();
}

async function checkHealth() {
  try {
    const h = await api("/api/health");
    $("health").className = `health ${h.ready ? "ready" : "down"}`;
    $("health-text").textContent = h.ready ? `Model ready: ${h.model}` : `Model not available: ${h.model}. Is Ollama running?`;
  } catch {
    $("health").className = "health down";
    $("health-text").textContent = "Server not reachable";
  }
}

// Progress: coaches see the stage strip and one status line. Tool calls go to the server terminal and events.jsonl.

function drawSteps(step) {
  const reached = STAGE_OF[step] ?? 0;
  $("steps").replaceChildren(...STAGES.map((name, i) => {
    const state = i < reached ? "done" : i === reached ? "current" : "";
    return el("li", { class: state }, name);
  }));
}

function showStatus(step, running) {
  $("run-status").textContent = running || ["AWAITING_REVIEW", "REPORTED"].includes(step) ? STATUS_TEXT[step] ?? "" : "";
}

function handleEvent(event) {
  if (event.type === "tool_result") { drawSteps(event.step); showStatus(event.step, true); }
  if (event.type === "progress") {
    $("progress").hidden = false;
    $("progress-count").textContent = `${event.done} / ${event.total}`;
    $("progress-fill").style.width = `${(100 * event.done) / event.total}%`;
  }
  if (["done", "failed", "idle"].includes(event.type)) {
    source.close();
    refresh();
  }
}

function listen() {
  if (source) source.close();
  source = new EventSource(`/api/sessions/${sessionId}/events`);
  source.onmessage = (m) => handleEvent(JSON.parse(m.data));
}

// Evidence highlighting

function highlighted(text, evidence) {
  const ranges = [];
  for (const e of evidence) {
    const start = e ? text.indexOf(e) : -1;
    if (start >= 0) ranges.push([start, start + e.length]);
  }
  ranges.sort((a, b) => a[0] - b[0]);
  const merged = [];
  for (const r of ranges) {
    const last = merged[merged.length - 1];
    if (last && r[0] <= last[1]) last[1] = Math.max(last[1], r[1]);
    else merged.push([...r]);
  }
  const parts = [];
  let at = 0;
  for (const [start, end] of merged) {
    parts.push(text.slice(at, start), el("mark", {}, text.slice(start, end)));
    at = end;
  }
  parts.push(text.slice(at));
  return parts;
}

// Review screen

const draftKey = () => `review-draft:${sessionId}`;

function saveDraft() {
  try { localStorage.setItem(draftKey(), JSON.stringify(reviewState)); } catch { /* drafts are a convenience only */ }
}

function initReviewState() {
  reviewState = {};
  for (const u of session.transcript) reviewState[u.utt_id] = { labels: labelsOf(session.labels.agent[u.utt_id]), comment: "" };
  try {
    const saved = JSON.parse(localStorage.getItem(draftKey()) || "null");
    for (const [id, v] of Object.entries(saved || {})) if (reviewState[id]) reviewState[id] = v;
  } catch { /* ignore a broken draft */ }
}

const isChanged = (id) => labelsOf(session.labels.agent[id]).join() !== reviewState[id].labels.join();

function reviewCount() {
  const ids = Object.keys(reviewState);
  $("review-count").textContent = `${ids.filter(isChanged).length} changed · ${ids.filter((i) => reviewState[i].comment.trim()).length} commented · ${ids.length} utterances`;
}

function applyFilter() {
  const f = document.querySelector("input[name=filter]:checked").value;
  for (const row of $("review-list").children) {
    const id = row.dataset.id;
    const show = f === "all" || (f === "labeled" && labelsOf(session.labels.agent[id]).length > 0)
      || (f === "changed" && isChanged(id)) || (f === "commented" && reviewState[id].comment.trim());
    row.hidden = !show;
  }
}

function reviewRow(u) {
  const rec = session.labels.agent[u.utt_id];
  const failed = session.failures[u.utt_id];
  const st = reviewState[u.utt_id];
  const row = el("div", { class: "utt review-row", "data-id": u.utt_id });
  const agentChips = rec && rec.labels.length ? rec.labels.map((l) => chip(l.label)) : [el("span", { class: "chip none" }, failed ? "AI could not label" : "None")];
  const why = rec ? el("details", {}, el("summary", {}, "AI reasoning"),
    el("p", {}, rec.rationale || ""),
    ...rec.labels.map((l) => el("p", { class: "reason" }, `${nameOf(l.label)}: rule ${l.rules.join(", ")}; evidence "${l.evidence}"`)),
    rec.none_rule ? el("p", { class: "reason" }, `None rule: ${rec.none_rule}`) : null) : null;

  const boxes = el("div", { class: "boxes" }, ...behaviors.map((b) => {
    const input = el("input", { type: "checkbox", value: b.id });
    input.checked = st.labels.includes(b.id);
    input.addEventListener("change", () => {
      const set = new Set([...row.querySelectorAll(".boxes input:checked")].map((x) => x.value));
      st.labels = behaviors.map((x) => x.id).filter((id) => set.has(id));
      row.classList.toggle("changed", isChanged(u.utt_id));
      saveDraft();
      reviewCount();
    });
    const lab = el("label", {}, input, ` ${b.name}`);
    lab.style.color = color(b.id);
    return lab;
  }));
  const comment = el("textarea", { rows: "1", placeholder: "Comment (why you changed it, or anything the agent should know)", "aria-label": "Comment" });
  comment.value = st.comment;
  comment.addEventListener("input", () => { st.comment = comment.value; saveDraft(); reviewCount(); });

  row.append(
    el("div", {},
      el("div", { class: "meta" }, `${u.turn}. ${u.speaker}`),
      el("div", { class: "text" }, ...highlighted(u.text, rec ? rec.labels.map((l) => l.evidence) : [])),
      el("div", { class: "chips" }, el("span", { class: "muted small" }, "AI:"), ...agentChips),
      why),
    el("div", { class: "edit" }, el("div", { class: "muted small" }, "Your labels"), boxes, comment));
  row.classList.toggle("changed", isChanged(u.utt_id));
  return row;
}

function drawReview() {
  initReviewState();
  $("legend").replaceChildren(...behaviors.map((b) => chip(b.id)));
  $("review-list").replaceChildren(...session.transcript.map(reviewRow));
  reviewCount();
  applyFilter();
}

async function exportReview() {
  showError("review-error", "");
  const body = {
    session_id: sessionId, reviewer: session.reviewer, exported_at: new Date().toISOString(),
    items: session.transcript.map((u) => ({
      utt_id: u.utt_id, agent_labels: labelsOf(session.labels.agent[u.utt_id]),
      human_labels: reviewState[u.utt_id].labels, comment: reviewState[u.utt_id].comment,
    })),
  };
  try {
    $("export").disabled = true;
    const resp = await api(`/api/sessions/${sessionId}/review`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
    try { localStorage.removeItem(draftKey()); } catch { /* ignore */ }
    $("review").hidden = true;
    if (resp.run === "running") listen();
    await refresh();
  } catch (e) {
    $("export").disabled = false;
    showError("review-error", e.message);
  }
}

// Results screen

function drawResults() {
  $("report-frame").src = `/api/sessions/${sessionId}/report.html`;
  $("download").href = `/api/sessions/${sessionId}/report.html?download=true`;
}

function resizeFrame() {
  try {
    const doc = $("report-frame").contentDocument;
    if (doc?.body) $("report-frame").style.height = `${doc.documentElement.scrollHeight + 8}px`;
  } catch { /* cross-origin never happens here; keep the default height */ }
}

// Session lifecycle

async function refresh() {
  session = await api(`/api/sessions/${sessionId}`);
  $("run").hidden = false;
  $("run-guardrails").hidden = session.guardrails;
  drawSteps(session.step);
  const running = session.run_status === "running";
  $("start").disabled = running;
  const failed = session.run_status === "failed";
  showError("run-error", failed ? `The analysis stopped: ${session.error}` : "");
  $("resume-row").hidden = running || !session.next_run || session.step === "UPLOADED" && !failed;
  showStatus(session.step, running);

  const reviewing = session.step === "AWAITING_REVIEW";
  if (reviewing && $("review").hidden) { $("review").hidden = false; $("export").disabled = false; drawReview(); }
  if (!reviewing) $("review").hidden = true;
  if (session.step === "REPORTED") { drawResults(); $("results").hidden = false; } else $("results").hidden = true;
  return session;
}

async function run() {
  await api(`/api/sessions/${sessionId}/run`, { method: "POST" });
  $("start").disabled = true;
  $("resume-row").hidden = true;
  showError("run-error", "");
  listen();
}

async function start(event) {
  event.preventDefault();
  showError("form-error", "");
  const form = new FormData();
  if (document.querySelector("input[name=source]:checked").value === "sample") {
    form.append("sample", $("sample").value);
  } else {
    if (!$("file").files[0]) return showError("form-error", "Choose a CSV file first.");
    form.append("file", $("file").files[0]);
  }
  form.append("task_context", $("task").value);
  form.append("reviewer", $("reviewer").value);
  form.append("guardrails", $("guardrails").checked);
  try {
    $("start").disabled = true;
    sessionId = (await api("/api/sessions", { method: "POST", body: form })).id;
    location.hash = sessionId;
    $("review").hidden = true;
    $("results").hidden = true;
    $("progress").hidden = true;
    $("progress-fill").style.width = "0";
    await refresh();
    await run();
  } catch (e) {
    $("start").disabled = false;
    showError("form-error", e.message);
  }
}

function fillTask() {
  const sample = samples.find((s) => s.id === $("sample").value);
  $("task").value = sample ? sample.task_context : "";
}

function bind() {
  document.querySelectorAll("input[name=source]").forEach((r) => r.addEventListener("change", () => {
    const upload = r.value === "upload" && r.checked;
    if (r.checked) {
      $("sample-field").hidden = upload;
      $("file-field").hidden = !upload;
      if (upload) $("task").value = ""; else fillTask();
    }
  }));
  document.querySelectorAll("input[name=filter]").forEach((r) => r.addEventListener("change", applyFilter));
  $("sample").addEventListener("change", fillTask);
  $("guardrails").addEventListener("change", () => { $("guardrail-warning").hidden = $("guardrails").checked; });
  $("form").addEventListener("submit", start);
  $("resume").addEventListener("click", () => run().catch((e) => showError("run-error", e.message)));
  $("export").addEventListener("click", exportReview);
  $("report-frame").addEventListener("load", resizeFrame);
}

async function init() {
  bind();
  checkHealth();
  [behaviors, samples] = await Promise.all([api("/api/behaviors"), api("/api/samples")]);
  $("sample").replaceChildren(...samples.map((s) => el("option", { value: s.id }, s.name)));
  fillTask();
  sessionId = location.hash.slice(1) || null;
  if (sessionId) {
    try {
      await refresh();
      listen();  // replays this run's events, then follows it if it is still running
    } catch {
      sessionId = null;
      location.hash = "";
    }
  }
}

init();
