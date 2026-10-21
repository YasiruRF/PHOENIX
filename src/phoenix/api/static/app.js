"use strict";
/* PHOENIX CVML web UI. No framework, no build step. Every piece of user-derived text is inserted with textContent. */

const $ = (id) => document.getElementById(id);
const state = { config: null, views: [], token: sessionStorage.getItem("phoenix-token") || "", timer: null };
const STEPS = [["import", "1 Import", ["import"]], ["fix", "2 Fix", ["diagnostics", "write"]],
               ["tailor", "3 Tailor", ["decisions", "preview", "job"]], ["test", "4 Test", ["score", "optimise"]],
               ["build", "5 Build", ["build"]]];
const TAB_LABELS = { import: "Import", diagnostics: "Diagnostics", write: "Write", decisions: "Decisions", preview: "Preview",
                     job: "Job", score: "Score", optimise: "Optimise", build: "Build" };
const STEP_HINTS = {
  import: "Step 1 of 5. Upload the CV you already have, or load the example.",
  fix: "Step 2 of 5. Resolve the checker's findings. Click one to jump to its line; use Write to build a bullet from facts.",
  tailor: "Step 3 of 5. Pick a view and see exactly what it shows and why; check a job's keywords against your real history.",
  test: "Step 4 of 5. Score how well parsers read the file; the optimiser suggests layouts and content you already have.",
  build: "Step 5 of 5. Choose formats and download. The PDF fits your page limit without shrinking text below a readable size.",
};
const TABS = STEPS.flatMap(([, , tabs]) => tabs.map((t) => [t, TAB_LABELS[t]]));
const stepOf = (tab) => STEPS.find(([, , tabs]) => tabs.includes(tab))[0];

function el(tag, props = {}, kids = []) {
  const n = document.createElement(tag);
  for (const [k, v] of Object.entries(props)) {
    if (k === "text") n.textContent = v; else if (k === "class") n.className = v;
    else if (k.startsWith("on")) n.addEventListener(k.slice(2), v); else n.setAttribute(k, v);
  }
  for (const c of [].concat(kids)) if (c != null) n.append(c);
  return n;
}
const clear = (n) => { while (n.firstChild) n.removeChild(n.firstChild); return n; };
const setStatus = (t) => { $("status").textContent = t; };
const csv = (s) => s.split(",").map((x) => x.trim()).filter(Boolean);

async function api(path, body, raw = false) {
  const headers = { "Content-Type": "application/json" };
  if (state.token) headers["X-API-Key"] = state.token;
  const res = await fetch(path, { method: body === undefined ? "GET" : "POST", headers,
                                  body: body === undefined ? undefined : JSON.stringify(body) });
  if (!res.ok) {
    let detail = res.statusText;
    try { const j = await res.json(); detail = j.detail || detail; } catch (_) { /* not JSON */ }
    const e = new Error(typeof detail === "string" ? detail : JSON.stringify(detail));
    e.status = res.status; throw e;
  }
  return raw ? res : res.json();
}

const common = () => ({ source: $("source").value, view: $("view").value });
const job = () => {
  const required = csv($("job-required").value), preferred = csv($("job-preferred").value);
  return required.length || preferred.length ? { title: $("job-title").value || "Target role", required, preferred } : null;
};
const opts = () => ({ style: $("style").value, headings: $("headings").value, max_pages: Number($("maxpages").value) || null });

function showError(into, err) {
  clear(into).append(el("div", { class: "error-box", text: err.message }));
  if (err.status === 401) $("auth").hidden = false;
}

/* ------------------------------------------------------------ tabs */
function selectTab(name) {
  const step = stepOf(name);
  for (const [key] of TABS) {
    $("panel-" + key).hidden = key !== name;
    const b = $("tab-" + key);
    b.setAttribute("aria-selected", key === name ? "true" : "false");
    b.hidden = stepOf(key) !== step;                         // only the current step's tabs are shown
  }
  $("tabs").hidden = STEPS.find(([id]) => id === step)[2].length < 2;   // a single-tab step needs no tab strip
  $("step-hint").textContent = STEP_HINTS[step];
  for (const [id] of STEPS) {
    const s = $("step-" + id);
    if (id === step) s.setAttribute("aria-current", "step"); else s.removeAttribute("aria-current");
  }
  if (name === "job" || name === "score" || name === "optimise") $("job-details").open = true;  // these tabs use the job
  if (name === "decisions" || name === "preview") tailorView();
}

/* ------------------------------------------------------------ check (live) */
async function runCheck() {
  const source = $("source").value;
  if (!source.trim()) { clear($("diag-list")); $("diag-summary").textContent = "Nothing to check yet."; return; }
  try {
    const r = await api("/api/check", { source });
    renderDiagnostics(r);
    syncViews(r.views);
    setStatus(r.ok ? "valid" : "has errors");
  } catch (e) { showError($("diag-list"), e); setStatus("error"); }
}

function renderDiagnostics(r) {
  const list = clear($("diag-list"));
  for (const d of r.diagnostics) {
    const btn = el("button", { type: "button", onclick: () => gotoLine(d.line, d.col) }, [
      el("span", { class: "sev-" + d.severity, text: `${d.severity} ${d.code}` }),
      el("span", { text: `  ${d.line}:${d.col}  ${d.message}` })]);
    list.append(el("li", {}, btn));
  }
  const s = r.summary;
  $("diag-summary").textContent = r.ok
    ? `Valid. ${r.errors} error(s), ${r.warnings} warning(s). ${s.claims} claims (${s.verified} verified), ` +
      `${s.experience} experience, ${s.projects} projects, ${s.awards} awards, ${s.skills} skill groups.`
    : `${r.errors} error(s) to fix before anything else can run.`;
  if (r.composed.length) {
    list.append(el("li", { class: "muted", text: `${r.composed.length} structured claim(s) composed:` }));
    for (const c of r.composed) list.append(el("li", { text: `line ${c.line}: ${c.text}` }));
  }
}

function gotoLine(line, col) {
  const ta = $("source"), lines = ta.value.split("\n");
  let pos = 0; for (let i = 0; i < Math.min(line - 1, lines.length); i++) pos += lines[i].length + 1;
  ta.focus(); ta.setSelectionRange(pos + Math.max(0, col - 1), pos + (lines[line - 1] || "").length);
}

function syncViews(views) {
  if (JSON.stringify(views) === JSON.stringify(state.views)) return;
  const current = $("view").value; state.views = views;
  const sel = clear($("view"));
  for (const v of views) sel.append(el("option", { value: v, text: v }));
  if (views.includes(current)) sel.value = current;
}

/* ------------------------------------------------------------ tailor / preview / decisions / job */
function needView(into) {
  if (!$("view").value) { clear(into).append(el("p", { class: "muted", text: "Define a view in your CVML first (see the example)." })); return false; }
  return true;
}

async function tailorView() {
  if (!needView($("decision-list"))) return;
  try {
    const r = await api("/api/tailor", { ...common(), job: job() });
    renderDecisions(r); renderDoc(r.document); return r;
  } catch (e) { showError($("decision-list"), e); }
}

function renderDecisions(r) {
  const list = clear($("decision-list"));
  for (const d of r.decisions) list.append(el("li", {}, [el("strong", { text: d.action + " " }), el("span", { text: d.item }),
    el("div", { class: "muted", text: d.reason })]));
}

function renderDoc(doc) {
  const root = clear($("doc-preview"));
  root.append(el("h4", { text: doc.name }), el("p", { text: doc.headline }));
  for (const c of doc.contact) root.append(el("p", { class: "muted", text: c }));
  for (const s of doc.sections) {
    root.append(el("h4", { text: s.heading }));
    for (const p of s.paragraphs) root.append(el("p", { text: p }));
    for (const k of s.skills) root.append(el("p", {}, [el("strong", { text: k.category + ": " }), k.items]));
    for (const e of s.entries) {
      root.append(el("p", {}, el("strong", { text: e.title })));
      for (const t of [e.dates, e.meta]) if (t) root.append(el("p", { class: "muted", text: t }));
      if (e.bullets.length) root.append(el("ul", {}, e.bullets.map((b) => el("li", { text: b }))));
    }
  }
}

async function refreshPdf() {
  if (!needView($("pdf-note"))) return;
  $("pdf-note").textContent = "Building…"; clear($("pdf-pages"));
  try {
    const r = await api("/api/preview", { ...common(), ...opts(), formats: ["pdf"] });
    const box = clear($("pdf-pages"));
    r.pages.forEach((src, i) => box.append(el("img", { src, alt: `Page ${i + 1} of ${r.page_count}` })));
    $("pdf-note").textContent = `Up to date. ${r.page_count} page(s)` + (r.notes.length ? `; ${r.notes.join("; ")}` : "") +
      (r.findings.length ? `; ${r.findings.length} structural finding(s)` : "; structural check clean") + ".";
  } catch (e) { showError($("pdf-note"), e); }
}

async function jobReport() {
  const out = clear($("job-out"));
  if (!job()) { out.append(el("p", { class: "muted", text: "Add required or preferred keywords under “Job” first." })); return; }
  if (!needView(out)) return;
  try {
    const r = await api("/api/tailor", { ...common(), job: job() });
    out.append(el("p", {}, [el("strong", { text: "Covered by this view: " }), r.job.covered.join(", ") || "none"]));
    for (const s of r.job.available) out.append(el("p", {}, [el("strong", { text: "Available but hidden: " }),
      `${s.keywords.join(", ")} in ${s.item}. `, el("span", { class: "muted", text: s.hint })]));
    out.append(el("p", {}, [el("strong", { text: "Not in your history at all: " }), (r.job.absent.join(", ") || "none"),
      el("span", { class: "muted", text: "  (do not add unless true and evidenced)" })]));
  } catch (e) { showError(out, e); }
}

/* ------------------------------------------------------------ score / optimise / build */
const checked = (id) => [...$(id).querySelectorAll("input:checked")].map((i) => i.value);

async function runScore() {
  const out = clear($("score-out"));
  if (!needView(out)) return;
  out.textContent = "Scoring…";
  try {
    const r = await api("/api/score", { ...common(), ...opts(), job: job(), representations: checked("rep-list"),
                                        normalise: $("normalise").checked });
    out.textContent = Object.values(r).map((x) => x.text).join("\n\n");
  } catch (e) { showError(out, e); }
}

async function runOptimise() {
  const out = clear($("opt-out"));
  if (!needView(out)) return;
  if (!job()) { out.append(el("p", { class: "muted", text: "Optimise needs job keywords (open “Job” above)." })); return; }
  out.append(el("p", { class: "muted", text: "Searching…" }));
  try {
    const r = await api("/api/optimise", { ...common(), ...opts(), job: job(), max_pages: Number($("maxpages").value) || 2,
      target: Number($("opt-target").value), budget: Number($("opt-budget").value), mode: $("opt-mode").value });
    clear(out);
    out.append(el("p", {}, [el("strong", { text: "Best presentation: " }),
      `${r.best.style} / ${r.best.headings} / −${r.best.font_delta}pt, readability ${r.best.readability.toFixed(2)} (${r.best.band}). Stopped: ${r.stop_reason}.`]));
    const tbody = el("tbody");
    for (const t of r.trials) tbody.append(el("tr", { class: JSON.stringify(t.config) === JSON.stringify({ style: r.best.style, headings: r.best.headings, font_delta: r.best.font_delta }) ? "best" : "" },
      [el("td", { text: t.describe }), el("td", { text: t.readability.toFixed(2) }), el("td", { text: String(t.pages) }), el("td", { text: t.feasible ? "fits" : "over budget" })]));
    out.append(el("table", {}, [el("thead", {}, el("tr", {}, ["Configuration", "Readability", "Pages", ""].map((h) => el("th", { text: h })))), tbody]));
    if (r.content) {
      out.append(el("h3", { text: "Content suggestions (your source is never edited)" }),
        el("p", { class: "muted", text: `Coverage ${(r.content.before * 100).toFixed(0)}% → ${(r.content.after * 100).toFixed(0)}%. Ceiling from your whole history: ${r.ceiling == null ? "n/a" : (r.ceiling * 100).toFixed(0) + "%"}. ${r.content.stop_reason}.` }));
      for (const a of r.content.additions) out.append(el("p", {}, [el("strong", { text: "Show " + a.what }), ` — brings in ${a.keywords.join(", ") || "no new keyword"}; ${a.pages} page(s). Add this view's tag to it in your CVML to apply.`]));
      if (r.absent.length) out.append(el("p", {}, [el("strong", { text: "Not in your history at all: " }), r.absent.join(", ")]));
    }
  } catch (e) { showError(out, e); }
}

async function runBuild() {
  const note = $("build-note");
  if (!needView(note)) return;
  note.textContent = "Building…";
  try {
    const res = await api("/api/build", { ...common(), ...opts(), formats: checked("format-list"), embed_json: $("embed-json").checked }, true);
    const url = URL.createObjectURL(await res.blob());
    const a = el("a", { href: url, download: `cv-${$("view").value}.zip` }); document.body.append(a); a.click(); a.remove();
    note.textContent = "Downloaded.";
  } catch (e) { showError(note, e); }
}

/* ------------------------------------------------------------ import */
function toBase64(buffer) {
  const bytes = new Uint8Array(buffer); let bin = "";
  for (let i = 0; i < bytes.length; i += 0x8000) bin += String.fromCharCode.apply(null, bytes.subarray(i, i + 0x8000));
  return btoa(bin);
}
const fmtScore = (v) => (v == null ? "n/a" : Number(v).toFixed(1));

async function runImport() {
  const file = $("cv-file").files[0], status = $("import-status");
  if (!file) { status.textContent = "Choose a file first."; return; }
  const limit = (state.config.max_upload_mb || 5) * 1024 * 1024;
  if (file.size > limit) { status.textContent = `That file is over the ${state.config.max_upload_mb} MB limit.`; return; }
  status.textContent = "Reading and scoring…"; $("import-out").hidden = true;
  try {
    const r = await api("/api/import", { filename: file.name, data_base64: toBase64(await file.arrayBuffer()) });
    state.imported = r; renderImport(r);
    status.textContent = r.ok ? "Done." : "Imported with errors; see the diagnostics after loading it.";
  } catch (e) { status.textContent = e.message; if (e.status === 401) $("auth").hidden = false; }
}

function card(title, value, sub) {
  return el("div", { class: "card" }, [el("span", { class: "muted", text: title }), el("b", { text: value }), el("span", { class: "muted", text: sub })]);
}

function renderImport(r) {
  $("import-out").hidden = false;
  const before = r.scan && r.scan.readability, after = r.rebuilt;
  clear($("import-compare")).append(el("div", { class: "compare" }, [
    card("Your file", fmtScore(before && before.score), before ? `readability (${before.band})` : "not scored"),
    el("span", { class: "arrow", text: "→" }),
    card("Rebuilt from CVML", fmtScore(after && after.readability),
         after ? `readability (${after.band}), ${after.pages} page(s)` : "not scored")]),
    el("p", { class: "muted", text: (r.scan && r.scan.caveat) || "" }));
  const s = r.stats || {};
  clear($("import-found")).append(el("p", { text: r.ok
    ? `${s.claims} claims · ${s.experience} experience · ${s.projects} projects · ${s.awards} awards · ${s.education} education · ${s.skill_groups} skill groups. ` +
      `${Math.round((r.coverage.ratio || 0) * 100)}% of the text was placed.` + (r.coverage.words_not_placed.length ? ` Not placed: ${r.coverage.words_not_placed.slice(0, 12).join(", ")}.` : "")
    : "The imported CVML has errors; load it to see them." }));
  const rv = clear($("import-review"));
  for (const n of r.notes) rv.append(el("li", { text: n.message }));
  for (const t of r.review) rv.append(el("li", { text: "Check: " + t }));
  if (!rv.children.length) rv.append(el("li", { class: "muted", text: "Nothing flagged." }));
  const is = clear($("import-issues"));
  for (const t of (r.scan && r.scan.issues) || []) is.append(el("li", { text: t }));
  if (!is.children.length) is.append(el("li", { class: "muted", text: "No problems found in the original file." }));
}

function useImport() {
  const r = state.imported; if (!r) return;
  const ta = $("source");
  if (ta.value.trim() && ta.value !== r.cvml && !window.confirm("Replace what is in the editor with the imported CVML?")) return;
  ta.value = r.cvml; runCheck(); selectTab("diagnostics");
  setStatus("imported: review the CVML, then continue to Tailor");
}

/* ------------------------------------------------------------ writer */
async function runDraft() {
  const out = clear($("draft-out"));
  const slots = { what: $("w-what").value.trim() };
  const using = csv($("w-using").value); if (using.length) slots.using = using;
  for (const k of ["for", "with", "scale", "result", "tail"]) { const v = $("w-" + k).value.trim(); if (v) slots[k] = v; }
  try {
    const r = await api("/api/draft", { verb: $("w-verb").value, slots });
    out.append(el("p", {}, [el("strong", { text: "Finished role: " }), r.past]), el("p", {}, [el("strong", { text: "Ongoing role: " }), r.present]),
      el("pre", { class: "out", text: r.line }),
      el("button", { type: "button", text: "Insert into source at the cursor", onclick: () => {
        const note = $("draft-note"); clear(note);
        if (insertAtCursor("  " + r.line + "\n", note)) note.append(el("span", { class: "ok", text: "Inserted." }));
      } }), el("div", { id: "draft-note" }));
  } catch (e) { showError(out, e); }
}

/* Is `pos` inside a { } block? (skips strings and comments) */
function insideBlock(text, pos) {
  let depth = 0;
  for (let i = 0; i < pos; i++) {
    const c = text[i];
    if (c === '"') { i++; while (i < pos && text[i] !== '"') { if (text[i] === "\\") i++; i++; } }
    else if (c === "/" && text[i + 1] === "/") { while (i < pos && text[i] !== "\n") i++; }
    else if (c === "/" && text[i + 1] === "*") { const end = text.indexOf("*/", i + 2); if (end === -1 || end >= pos) break; i = end + 1; }
    else if (c === "{") depth++;
    else if (c === "}") depth--;
  }
  return depth > 0;
}

function insertAtCursor(text, where) {
  const ta = $("source"), s = ta.selectionStart;
  if (!insideBlock(ta.value, s)) {
    clear(where).append(el("div", { class: "error-box", text: "Click inside an experience, project or award block in the editor first, then insert." }));
    return false;
  }
  const lead = s > 0 && ta.value[s - 1] !== "\n" ? "\n" : "";
  ta.value = ta.value.slice(0, s) + lead + text + ta.value.slice(ta.selectionEnd);
  const end = s + lead.length + text.length;
  ta.focus(); ta.setSelectionRange(end, end); scheduleCheck();
  return true;
}

/* ------------------------------------------------------------ guide */
const GUIDE_KEY = "phoenix-guide-seen";
function guideSeen() { try { return localStorage.getItem(GUIDE_KEY) === "1"; } catch (_) { return false; } }   // storage can be blocked
function rememberGuide() { try { localStorage.setItem(GUIDE_KEY, "1"); } catch (_) { /* private mode: it will simply show again */ } }

function openGuide() {
  const g = $("guide");
  if (!g.open && typeof g.showModal === "function") g.showModal();
  g.scrollTop = 0;                                      // always start at the title, even on a small screen
  $("guide-upload").focus({ preventScroll: true });
}
function closeGuide(then) {
  if ($("guide-hide").checked) rememberGuide();
  $("guide").close();
  if (then) then();
}

function setupGuide(c) {
  const importOn = c.import_enabled !== false;
  $("guide-upload").hidden = !importOn;
  $("guide-privacy").textContent = importOn
    ? "Your file is sent to this server to be processed and is not stored. For full privacy, run PHOENIX on your own machine."
    : "CV import is switched off on this server. Paste or write CVML, or try the example.";
  $("btn-guide").addEventListener("click", openGuide);
  $("guide-upload").addEventListener("click", () => closeGuide(() => { selectTab("import"); $("cv-file").focus(); }));
  $("guide-example").addEventListener("click", () => closeGuide(() => { $("btn-example").click(); selectTab("diagnostics"); }));
  $("guide-write").addEventListener("click", () => closeGuide(() => { selectTab("diagnostics"); $("source").focus(); }));
  $("guide").addEventListener("close", () => { if ($("guide-hide").checked) rememberGuide(); });   // Esc counts too
  if (!guideSeen()) openGuide();
}

/* ------------------------------------------------------------ setup */
function scheduleCheck() { clearTimeout(state.timer); state.timer = setTimeout(runCheck, 450); }

function fillSelect(id, items) { const s = clear($(id)); for (const i of items) s.append(el("option", { value: i.name || i, text: i.name || i, title: i.description || "" })); }
function fillChecks(id, items, defaults) {
  const root = clear($(id));
  for (const i of items) { const name = i.name || i;
    const input = el("input", { type: "checkbox", value: name }); input.checked = defaults.includes(name);
    root.append(el("label", {}, [input, name])); }
}

async function init() {
  const tabs = $("tabs");
  for (const [key, label] of TABS) tabs.append(el("button", { type: "button", id: "tab-" + key, role: "tab", text: label, onclick: () => selectTab(key) }));
  for (const [id, label, ts] of STEPS) $("steps").append(el("button", { type: "button", id: "step-" + id, text: label, onclick: () => selectTab(ts[0]) }));
  selectTab("import");
  try {
    state.config = await api("/api/config");
  } catch (e) { setStatus("cannot reach the server"); return; }
  const c = state.config;
  $("auth").hidden = !c.auth_required;

  $("token").value = state.token;
  $("token").addEventListener("change", () => { state.token = $("token").value; sessionStorage.setItem("phoenix-token", state.token); runCheck(); });
  fillSelect("style", c.styles); fillSelect("headings", c.headings); fillSelect("w-verb", c.verbs);
  fillChecks("rep-list", c.representations, ["pdf"]); fillChecks("format-list", c.formats, ["pdf", "docx", "json"]);
  $("source").addEventListener("input", scheduleCheck);
  $("btn-example").addEventListener("click", async () => { try { $("source").value = await (await api("/api/example", undefined, true)).text(); runCheck(); } catch (e) { setStatus(e.message); } });
  $("btn-clear").addEventListener("click", () => { $("source").value = ""; runCheck(); });
  $("btn-import").addEventListener("click", runImport);
  $("btn-use-import").addEventListener("click", useImport);
  $("btn-example-2").addEventListener("click", async () => { try { $("source").value = await (await api("/api/example", undefined, true)).text(); runCheck(); selectTab("diagnostics"); } catch (e) { setStatus(e.message); } });
  $("btn-pdf").addEventListener("click", refreshPdf);
  $("btn-job").addEventListener("click", jobReport);
  $("btn-score").addEventListener("click", runScore);
  $("btn-optimise").addEventListener("click", runOptimise);
  $("btn-build").addEventListener("click", runBuild);
  $("btn-draft").addEventListener("click", runDraft);
  $("view").addEventListener("change", () => { if (!$("panel-decisions").hidden || !$("panel-preview").hidden) tailorView(); });
  if (c.import_enabled === false) {                     // the server has switched file import off: start at Fix instead
    // done last, after every listener above is attached: this replaces the panel's controls
    $("step-import").hidden = true; $("tab-import").hidden = true;
    clear($("panel-import")).append(el("p", { class: "muted", text: "CV import is disabled on this server. Paste or write CVML, or load the example." }));
    selectTab("diagnostics");
  }
  setupGuide(c);
  setStatus(`ready (v${c.version})`);
}

init();
