const LC_BOOT = window.__LC_BOOTSTRAP__ || {};
const LC_PROBLEM_IDS = Array.isArray(LC_BOOT.problemIds) ? LC_BOOT.problemIds : [];
let lcUseInlineCustom = false;

function pickRandomProblem() {
  if (!LC_PROBLEM_IDS.length) return;
  const lang = document.getElementById("language")?.value || "python";
  const cur = String(LC_BOOT.selectedProblemId || "");
  const pool = LC_PROBLEM_IDS.length > 1 ? LC_PROBLEM_IDS.filter((id) => id !== cur) : LC_PROBLEM_IDS;
  const nextId = pool[Math.floor(Math.random() * pool.length)];
  if (typeof window.loadProblemInPlace === "function") {
    window.loadProblemInPlace(nextId);
  } else {
    window.location.href = "/coding?problem=" + encodeURIComponent(nextId) + "&language=" + encodeURIComponent(lang);
  }
}

function toggleLayoutMenu() {
  const menu = document.getElementById("lcLayoutMenu");
  const setMenu = document.getElementById("lcSettingsMenu");
  if (setMenu) setMenu.classList.remove("open");
  if (menu) menu.classList.toggle("open");
}

function toggleSettingsMenu() {
  const menu = document.getElementById("lcSettingsMenu");
  const layMenu = document.getElementById("lcLayoutMenu");
  if (layMenu) layMenu.classList.remove("open");
  if (menu) menu.classList.toggle("open");
}

function getEditorSettings() {
  const defaults = { fontSize: "13.5px", tabSize: 4, keyboard: "default", autocomplete: true, wrap: matchMedia("(max-width: 860px)").matches };
  try {
    const raw = localStorage.getItem("lc_editor_settings");
    return raw ? Object.assign({}, defaults, JSON.parse(raw)) : defaults;
  } catch (e) {
    return defaults;
  }
}

function applyEditorSettings(s) {
  const editorEl = document.getElementById("editorCode");
  if (!editorEl || !window.ace) return;
  const ed = ace.edit(editorEl);
  ed.setFontSize(s.fontSize || "13.5px");
  ed.session.setTabSize(Number(s.tabSize || 4));
  ed.session.setUseSoftTabs(true);
  ed.session.setUseWrapMode(Boolean(s.wrap));
  ed.setOptions({
    enableBasicAutocompletion: Boolean(s.autocomplete),
    enableLiveAutocompletion: Boolean(s.autocomplete),
  });
  if (s.keyboard === "vim") ed.setKeyboardHandler("ace/keyboard/vim");
  else if (s.keyboard === "emacs") ed.setKeyboardHandler("ace/keyboard/emacs");
  else ed.setKeyboardHandler("");

  const fEl = document.getElementById("lcSetFontSize");
  const tEl = document.getElementById("lcSetTabSize");
  const kEl = document.getElementById("lcSetKeyboard");
  const aEl = document.getElementById("lcSetAuto");
  const wEl = document.getElementById("lcSetWrap");
  if (fEl) fEl.value = s.fontSize;
  if (tEl) tEl.value = String(s.tabSize);
  if (kEl) kEl.value = s.keyboard;
  if (aEl) aEl.checked = Boolean(s.autocomplete);
  if (wEl) wEl.checked = Boolean(s.wrap);
  const autoPill = document.getElementById("lcAutoPill");
  if (autoPill) {
    autoPill.setAttribute("aria-pressed", String(s.autocomplete));
    autoPill.textContent = s.autocomplete ? "Auto on" : "Auto off";
  }
}

function updateEditorSetting(key, val) {
  const s = getEditorSettings();
  s[key] = val;
  try { localStorage.setItem("lc_editor_settings", JSON.stringify(s)); } catch (e) {}
  applyEditorSettings(s);
}

function formatEditorCode() {
  const editorEl = document.getElementById("editorCode");
  const lang = document.getElementById("language")?.value || "python";
  if (!editorEl || !window.ace) return;
  const ed = ace.edit(editorEl);
  const s = getEditorSettings();
  const indentUnit = " ".repeat(Number(s.tabSize || 4));
  const rawLines = ed.getValue().replace(/\r\n/g, "\n").split("\n");
  let formatted = "";

  if (lang === "python") {
    const out = [];
    let blanks = 0;
    for (const line of rawLines) {
      const cleaned = line.replace(/\t/g, indentUnit).replace(/[ \t]+$/g, "");
      if (!cleaned.trim()) {
        blanks += 1;
        if (blanks <= 2) out.push("");
      } else {
        blanks = 0;
        out.push(cleaned);
      }
    }
    formatted = out.join("\n").trimEnd() + "\n";
  } else {
    let depth = 0;
    const out = [];
    let blanks = 0;
    for (const raw of rawLines) {
      const trimmed = raw.trim();
      if (!trimmed) {
        blanks += 1;
        if (blanks <= 1) out.push("");
        continue;
      }
      blanks = 0;
      if (trimmed.startsWith("}") || trimmed.startsWith("]")) depth = Math.max(0, depth - 1);
      out.push(indentUnit.repeat(depth) + trimmed);
      const opens = (trimmed.match(/\{/g) || []).length;
      const closes = (trimmed.match(/\}/g) || []).length;
      if (opens > closes) depth += (opens - closes);
      else if (closes > opens && !trimmed.startsWith("}")) depth = Math.max(0, depth - (closes - opens));
    }
    formatted = out.join("\n").trimEnd() + "\n";
  }

  ed.setValue(formatted, -1);
  const btn = document.getElementById("lcFormatBtn");
  if (btn) {
    const orig = btn.innerHTML;
    btn.textContent = "Formatted";
    setTimeout(() => { btn.innerHTML = orig; }, 1100);
  }
}

function setWorkspaceLayout(mode) {
  const ws = document.querySelector(".lc-workspace");
  if (!ws) return;
  ws.classList.remove("layout-leet", "layout-stacked", "layout-focus");
  if (mode === "leet") ws.classList.add("layout-leet");
  else if (mode === "stacked") ws.classList.add("layout-stacked");
  else if (mode === "focus") ws.classList.add("layout-focus");

  if (ws.classList.contains("expanded")) toggleEditorExpand();
  const drawer = document.getElementById("lcDrawerBtn");
  if (drawer.getAttribute("aria-expanded") === "false") toggleConsoleDrawer(drawer);
  if (mode === "note") {
    const notesBtn = document.querySelector('[data-tab="lc-notes-tab"]');
    if (notesBtn) notesBtn.click();
  }

  document.querySelectorAll(".lc-layout-opt").forEach((b) => {
    b.classList.toggle("active", b.dataset.layout === mode);
  });
  const focusBtn = document.getElementById("lcFocusBtn");
  if (focusBtn) focusBtn.classList.toggle("active", mode === "focus");

  try { localStorage.setItem("lc_workspace_layout", mode); } catch (e) {}
  const menu = document.getElementById("lcLayoutMenu");
  if (menu) menu.classList.remove("open");
  const editorEl = document.getElementById("editorCode");
  if (editorEl && window.ace) setTimeout(() => ace.edit(editorEl).resize(), 30);
}

function showSampleCase(idx, btn) {
  lcUseInlineCustom = (idx === "custom");
  document.querySelectorAll(".lc-sample-pane").forEach((el) => {
    const val = el.dataset.sampleIdx;
    el.style.display = (String(val) === String(idx)) ? "" : "none";
  });
  btn.parentElement.querySelectorAll(".lc-case-pill").forEach((b) => b.classList.remove("active"));
  btn.classList.add("active");
}

function showResultCase(idx, btn) {
  document.querySelectorAll(".lc-result-pane").forEach((el) => {
    el.style.display = Number(el.dataset.resultIdx) === idx ? "" : "none";
  });
  btn.parentElement.querySelectorAll(".lc-case-pill").forEach((b) => b.classList.remove("active"));
  btn.classList.add("active");
}

function toggleEditorExpand() {
  const workspace = document.querySelector('.lc-workspace');
  const expanded = workspace.classList.toggle('expanded');
  document.getElementById('lcExpandBtn').setAttribute('aria-pressed', String(expanded));
}

function toggleConsoleDrawer(btn) {
  const card = document.getElementById('lcConsoleCard');
  const collapsed = card.classList.toggle('collapsed');
  btn.setAttribute('aria-expanded', String(!collapsed));
}

function openResults() {
  const card = document.getElementById('lcConsoleCard');
  if (card.closest('.lc-workspace').classList.contains('expanded')) toggleEditorExpand();
  card.querySelector('[data-tab="lc-result-tab"]').click();
  if (card.getBoundingClientRect().bottom > innerHeight || card.getBoundingClientRect().top < 0) {
    card.scrollIntoView({block: 'nearest'});
  }
}

function escHtml(s) {
  return String(s ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

const LC_LANG_LABELS = { python: "Python 3", javascript: "JavaScript", java: "Java", cpp: "C++" };
const LC_IS_SIGNED_IN = !!LC_BOOT.isSignedIn;

function openAuthModal(event) {
  if (event) event.preventDefault();
  const modal = document.getElementById("lcAuthModal");
  if (!modal) {
    window.location.href = "/login?next=" + encodeURIComponent("/coding?problem=" + String(LC_BOOT.selectedProblemId || ""));
    return;
  }
  modal.removeAttribute("hidden");
  const emailInput = document.getElementById("lcAuthEmail");
  if (emailInput) setTimeout(() => emailInput.focus(), 20);
}

function closeAuthModal() {
  const modal = document.getElementById("lcAuthModal");
  if (modal) modal.setAttribute("hidden", "");
}

function handleAuthModalBackdrop(event) {
  if (event.target && event.target.id === "lcAuthModal") closeAuthModal();
}

document.addEventListener("keydown", function (event) {
  if (event.key === "Escape") closeAuthModal();
});

function formatSubDate(ts) {
  const n = Number(ts || 0);
  if (!n) return "";
  try {
    return new Date(n * 1000).toLocaleDateString(undefined, { month: "short", day: "numeric", year: "numeric" });
  } catch (e) {
    return "";
  }
}

function handleSubRowKey(event, row) {
  if (event.key === "Enter" || event.key === " ") {
    event.preventDefault();
    toggleSubDetail(row);
  }
}

function toggleSubDetail(row) {
  const id = row?.dataset?.detailId;
  if (!id) return;
  const detail = document.getElementById(id);
  if (!detail) return;
  const willShow = detail.hasAttribute("hidden");
  if (willShow) detail.removeAttribute("hidden");
  else detail.setAttribute("hidden", "");
  row.setAttribute("aria-expanded", String(willShow));
}

function filterSubsTable() {
  const table = document.getElementById("lcSubsTable");
  if (!table) return;
  const statusVal = (document.getElementById("lcSubsStatusFilter")?.value || "").toLowerCase();
  const langVal = (document.getElementById("lcSubsLangFilter")?.value || "").toLowerCase();
  let visibleCount = 0;
  table.querySelectorAll("tbody tr.lc-subs-row").forEach((row) => {
    const rowStatus = (row.dataset.status || "").toLowerCase();
    const rowMode = (row.dataset.mode || "submit").toLowerCase();
    const okStatus = !statusVal || (statusVal === "ran" ? (rowStatus === "ran" || rowMode === "run") : rowStatus === statusVal);
    const okLang = !langVal || (row.dataset.lang || "").toLowerCase() === langVal;
    const visible = okStatus && okLang;
    row.style.display = visible ? "" : "none";
    if (visible) visibleCount += 1;
    const detailId = row.dataset.detailId;
    if (!visible && detailId) {
      const d = document.getElementById(detailId);
      if (d) d.setAttribute("hidden", "");
      row.setAttribute("aria-expanded", "false");
    }
  });
  const emptyRow = document.getElementById("lcSubsNoMatch");
  if (emptyRow) {
    if (visibleCount === 0) emptyRow.removeAttribute("hidden");
    else emptyRow.setAttribute("hidden", "");
  }
}

function hydrateSubDates() {
  document.querySelectorAll("#lcSubsTimeline .lc-subs-date[data-ts]").forEach((el) => {
    const formatted = formatSubDate(el.dataset.ts);
    if (formatted) el.textContent = formatted;
  });
}

function loadTimelineCode(btn) {
  const code = btn?.dataset?.code || "";
  const edEl = document.getElementById("editorCode");
  if (edEl && window.ace && code) {
    ace.edit(edEl).setValue(code, -1);
  }
}

function renderAjaxTimeline(timeline) {
  const box = document.getElementById("lcSubsTimeline");
  if (!box || !Array.isArray(timeline)) return;
  if (!timeline.length) {
    box.innerHTML = '<p class="lc-muted">No submissions for this problem yet.</p>';
    return;
  }
  const prevStatus = document.getElementById("lcSubsStatusFilter")?.value || "";
  const prevLang = document.getElementById("lcSubsLangFilter")?.value || "";
  const total = timeline.length;
  const clockSvg = '<svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/></svg>';
  const rowsHtml = timeline.map((t, idx) => {
    const st = String(t.status || "");
    const stCls = (st === "Accepted" || st === "Ran")
      ? "lc-subs-status-ok"
      : st === "Service Unavailable"
        ? "lc-subs-status-warn"
        : "lc-subs-status-bad";
    const langKey = String(t.language || "python").toLowerCase();
    const langLabel = LC_LANG_LABELS[langKey] || langKey;
    const rt = Math.round(Number(t.runtime_ms || 0));
    const tsVal = Number(t.ts || t.timestamp || 0);
    const dateLabel = formatSubDate(tsVal) || t.date_label || "";
    const note = t.explanation || (t.mode === "run" ? "Run" : "");
    const detailId = `lcSubDetail-${idx}`;
    const modeKey = String(t.mode || "submit").toLowerCase();
    return `
      <tr class="lc-subs-row" tabindex="0" aria-expanded="false" aria-controls="${detailId}" data-status="${escHtml(st)}" data-mode="${escHtml(modeKey)}" data-lang="${escHtml(langKey)}" data-detail-id="${detailId}" onclick="toggleSubDetail(this)" onkeydown="handleSubRowKey(event, this)">
        <td class="lc-subs-num">${total - idx}</td>
        <td>
          <span class="${stCls}">${escHtml(st)}</span>
          <span class="lc-subs-date" data-ts="${tsVal}">${escHtml(dateLabel)}</span>
        </td>
        <td><span class="lc-subs-lang-pill">${escHtml(langLabel)}</span></td>
        <td><span class="lc-subs-metric">${clockSvg}${rt} ms</span></td>
        <td style="font-variant-numeric:tabular-nums;">${escHtml(t.score || "—")}</td>
        <td class="lc-subs-notes" title="${escHtml(t.explanation || "")}">${escHtml(note)}</td>
      </tr>
      <tr class="lc-subs-detail-row" id="${detailId}" hidden>
        <td colspan="6">
          <div class="lc-subs-detail-inner">
            <div class="lc-subs-detail-head">
              <span>${escHtml((t.mode || "submit").toUpperCase())}${t.failure_reason ? " · " + escHtml(t.failure_reason) : ""}</span>
              ${t.code_preview ? `<button type="button" class="btn-secondary" style="padding:4px 10px; font-size:0.76rem;" data-code="${escHtml(t.code_preview)}" onclick="event.stopPropagation(); loadTimelineCode(this)">Load into Editor</button>` : ""}
            </div>
            ${t.explanation ? `<p class="lc-muted" style="margin:0 0 8px;"><strong>Notes:</strong> ${escHtml(t.explanation)}</p>` : ""}
            ${t.code_preview ? `<pre class="lc-ex-pre" style="margin:0;">${escHtml(t.code_preview)}</pre>` : `<span class="lc-muted">${LC_IS_SIGNED_IN ? "No code snapshot saved for this attempt." : "No code snapshot saved for guest attempts — sign in to save code history."}</span>`}
          </div>
        </td>
      </tr>
    `;
  }).join("");
  box.innerHTML = `
    <div class="lc-subs-wrap">
      <table class="lc-subs-table" id="lcSubsTable">
        <thead>
          <tr>
            <th class="lc-subs-num">#</th>
            <th>
              <select class="lc-subs-filter" id="lcSubsStatusFilter" aria-label="Filter submissions by status" onchange="filterSubsTable()">
                <option value="">Status</option>
                <option value="Accepted">Accepted</option>
                <option value="Ran">Ran</option>
                <option value="Wrong Answer">Wrong Answer</option>
                <option value="Runtime Error">Runtime Error</option>
                <option value="Time Limit Exceeded">TLE</option>
                <option value="Service Unavailable">Unavailable</option>
              </select>
            </th>
            <th>
              <select class="lc-subs-filter" id="lcSubsLangFilter" aria-label="Filter submissions by language" onchange="filterSubsTable()">
                <option value="">Language</option>
                <option value="python">Python 3</option>
                <option value="javascript">JavaScript</option>
                <option value="java">Java</option>
                <option value="cpp">C++</option>
              </select>
            </th>
            <th>Runtime</th>
            <th>Score</th>
            <th>Notes</th>
          </tr>
        </thead>
        <tbody>${rowsHtml}<tr id="lcSubsNoMatch" hidden><td colspan="6" class="lc-subs-empty">No matching submissions.</td></tr></tbody>
      </table>
    </div>
  `;
  const sf = document.getElementById("lcSubsStatusFilter");
  const lf = document.getElementById("lcSubsLangFilter");
  if (sf && prevStatus) sf.value = prevStatus;
  if (lf && prevLang) lf.value = prevLang;
  if (prevStatus || prevLang) filterSubsTable();
}

document.addEventListener("DOMContentLoaded", hydrateSubDates);

function renderAjaxEditorial(editorial) {
  const box = document.getElementById("lcEditorialContent");
  if (!box || !editorial) return;
  const pitfalls = (editorial.pitfalls || []).map((p) => `<li>${escHtml(p)}</li>`).join("");
  box.innerHTML = `
    <div class="lc-case ok" style="margin-bottom:12px;">
      <p><strong>Editorial Compare</strong></p>
      <p>${escHtml(editorial.approach || "")}</p>
      <div class="lc-result-meta">
        <span>Optimal: <strong>${escHtml(editorial.optimal_complexity || "")}</strong></span>
        <span>Your Estimate: <strong>${escHtml(editorial.user_complexity || "")}</strong></span>
      </div>
      <p class="lc-muted">${escHtml(editorial.comparison || "")}</p>
      ${pitfalls ? `<p><strong>Pitfalls Checklist</strong></p><ul>${pitfalls}</ul>` : ""}
      <p><strong>Next Step</strong>: ${escHtml(editorial.next_step || "")}</p>
    </div>
  `;
}

async function requestAiCodeReview() {
  const btn = document.getElementById("lcAiReviewBtn");
  const box = document.getElementById("lcAiReviewBox");
  const form = document.getElementById("editorForm");
  const edEl = document.getElementById("editorCode");
  if (!form || !box) return;
  if (edEl && window.ace) document.getElementById("codeField").value = ace.edit(edEl).getValue();
  const orig = btn ? btn.textContent : "";
  if (btn) { btn.disabled = true; btn.textContent = "Analyzing..."; }
  try {
    const resp = await fetch("/coding/api/ai-review", { method: "POST", body: new FormData(form), credentials: "same-origin" });
    const data = await resp.json();
    const rev = data.review;
    if (!data.ok || !rev) return;
    const notes = (rev.bugs_or_edge_cases || []).map((n) => `<li>${escHtml(n)}</li>`).join("");
    const optCode = rev.optimal_code ? `<pre class="lc-ex-pre" style="margin-top:8px;">${escHtml(rev.optimal_code)}</pre>` : "";
    box.innerHTML = `
      <div class="lc-case ok">
        <p><strong>${rev.source === "ai" ? "AI Code Review" : "Code Review"}</strong></p>
        <p>${escHtml(rev.summary)}</p>
        <div class="lc-result-meta">
          <span>Time: <strong>${escHtml(rev.time_complexity)}</strong></span>
          <span>Space: <strong>${escHtml(rev.space_complexity)}</strong></span>
        </div>
        ${notes ? `<ul>${notes}</ul>` : ""}
        <p><strong>Optimal Approach:</strong> ${escHtml(rev.optimal_approach)}</p>
        ${optCode}
      </div>
    `;
  } catch (err) {
    box.innerHTML = '<div class="lc-err-box">AI review timed out or failed. Please try again.</div>';
  } finally {
    if (btn) { btn.disabled = false; btn.textContent = orig; }
  }
}

function renderAjaxResult(result) {
  const panel = document.getElementById("lc-result-tab");
  if (!panel || !result) return;
  const isOk = result.status === "Accepted" || result.status === "Ran";
  const compHtml = result.complexity
    ? `<span class="lc-kpi-pill">Est: <strong>${escHtml(result.complexity.estimated)}</strong></span>`
    : "";
  const sandboxHtml = result.sandbox_source === "browser"
    ? `<span class="lc-kpi-pill">Browser sandbox</span>`
    : "";
  const errHtml = ((result.status === "Runtime Error" || result.status === "Service Unavailable") && result.cases && result.cases.length)
    ? `<div class="lc-err-box">${escHtml(result.cases[0].actual)}</div>`
    : "";
  const submitHintHtml = result.submit_fallback_note
    ? `<p class="lc-muted" style="margin:8px 0 0;">${escHtml(result.submit_fallback_note)}</p>`
    : "";
  const cases = result.cases || [];
  const pillsHtml = cases.map((c, i) => `
    <button type="button" class="lc-case-pill ${i === 0 ? "active" : ""}" onclick="showResultCase(${i}, this)">
      <span class="lc-dot ${c.passed ? "lc-dot-ok" : "lc-dot-bad"}"></span>Case ${c.index}
    </button>
  `).join("");
  const panesHtml = cases.map((c, i) => `
    <div class="lc-result-pane" data-result-idx="${i}" style="${i === 0 ? "" : "display:none;"}">
      <div class="lc-io-box"><div class="lc-io-label">Input${c.hidden ? " (Hidden)" : ""}</div><pre class="lc-ex-pre">${escHtml(c.input)}</pre></div>
      <div class="lc-io-box"><div class="lc-io-label">Output</div><pre class="lc-ex-pre">${escHtml(c.actual)}</pre></div>
      <div class="lc-io-box"><div class="lc-io-label">Expected</div><pre class="lc-ex-pre">${escHtml(c.expected)}</pre></div>
    </div>
  `).join("");

  panel.innerHTML = `
    <div class="lc-verdict-row">
      <div class="lc-verdict-title ${isOk ? "lc-verdict-ok" : "lc-verdict-bad"}">${escHtml(result.status)}</div>
      <div style="display:flex; gap:8px; flex-wrap:wrap; align-items:center;">
        <span class="lc-kpi-pill">Passed: <strong>${result.passed}/${result.total}</strong></span>
        <span class="lc-kpi-pill">Runtime: <strong>${result.runtime_ms} ms</strong></span>
        ${compHtml}
        ${sandboxHtml}
        <button type="button" class="lc-btn-subtle" onclick="document.querySelector('[data-tab=\\'lc-testcase-tab\\']').click()">View test cases</button>
      </div>
    </div>
    ${errHtml}
    ${submitHintHtml}
    ${cases.length ? `<div class="lc-case-pills">${pillsHtml}</div>${panesHtml}` : ""}
  `;

  openResults();
}

document.addEventListener("DOMContentLoaded", function () {
  const form = document.getElementById("editorForm");
  const codeField = document.getElementById("codeField");
  const runBtn = document.getElementById("runBtn");
  const hintBtn = document.getElementById("hintBtn");
  const submitBtn = document.getElementById("submitBtn");
  const resetBtn = document.getElementById("resetBtn");
  const idemKeyField = document.getElementById("idemKeyField");
  const actionButtons = [runBtn, hintBtn, submitBtn].filter(Boolean);
  const lockedButtons = actionButtons.filter(btn => btn.disabled);
  const actionLabels = {
    "/coding/run": "Running...",
    "/coding/hint": "Getting Hint...",
    "/coding/submit": "Submitting..."
  };
  const timedLocked = !!LC_BOOT.timedLocked;
  const languageSelect = document.getElementById("language");
  let starters = LC_BOOT.starters || {};
  let sampleTests = Array.isArray(LC_BOOT.sampleTests) ? LC_BOOT.sampleTests : [];
  const problemSelect = document.getElementById("problem");
  const countdownEl = document.getElementById("timedCountdown");
  const timedStatusEl = document.getElementById("timedStatus");
  const queuePanel = document.querySelector(".cp-queue-panel");

  const editor = ace.edit("editorCode");
  editor.setOptions({
    enableBasicAutocompletion: true,
    enableLiveAutocompletion: true,
    enableSnippets: true,
    fontSize: "13.5px",
    showPrintMargin: false,
  });
  editor.session.setUseWorker(false);
  editor.renderer.setPadding(14);
  editor.renderer.setScrollMargin(12, 12);
  const aceInput = editor.textInput.getElement();
  aceInput.setAttribute('aria-label', 'Solution code');
  if (!aceInput.id) aceInput.id = 'editorCodeInput';
  new ResizeObserver(() => editor.resize()).observe(editor.container);

  function aceMode(lang) {
    if (lang === "python") return "ace/mode/python";
    if (lang === "java") return "ace/mode/java";
    if (lang === "cpp") return "ace/mode/c_cpp";
    return "ace/mode/javascript";
  }
  function isDark() {
    return document.documentElement.classList.contains("theme-dark") || document.body.classList.contains("theme-dark");
  }
  function syncTheme() {
    editor.setTheme(isDark() ? "ace/theme/tomorrow_night" : "ace/theme/github");
  }
  function syncCodeFromEditor() {
    codeField.value = editor.getValue();
  }
  function setBusyState(action, triggerButton) {
    actionButtons.forEach((btn) => {
      if (!btn) return;
      if (!btn.dataset.origLabel) btn.dataset.origLabel = btn.innerHTML;
      btn.disabled = true;
    });
    if (triggerButton) triggerButton.textContent = actionLabels[action] || "Working...";
  }
  function clearBusyState() {
    actionButtons.forEach((btn) => {
      if (!btn) return;
      btn.disabled = lockedButtons.includes(btn);
      if (btn.dataset.origLabel) btn.innerHTML = btn.dataset.origLabel;
    });
  }
  let actionInFlight = false;
  async function runBrowserSubmitFallback(fallback, panel) {
    if (!window.ResuMateBrowserSandbox?.runInputs || !window.ResuMateBrowserSandbox.canRun(fallback.language)) {
      return false;
    }
    if (panel) {
      panel.innerHTML = '<div class="lc-verdict-row"><div class="lc-verdict-title">Running tests in browser sandbox...</div><span class="lc-kpi-pill">Browser sandbox</span></div>';
      openResults();
    }
    const runRes = await window.ResuMateBrowserSandbox.runInputs({
      language: fallback.language,
      code: codeField.value || "",
      inputs: fallback.inputs || [],
      onStatus: (msg) => {
        if (panel) {
          panel.innerHTML = `<div class="lc-verdict-row"><div class="lc-verdict-title">${escHtml(msg)}</div><span class="lc-kpi-pill">Browser sandbox</span></div>`;
        }
      },
    });
    if (!runRes || runRes.loadFailed) return false;
    const verifyFd = new FormData(form);
    verifyFd.set("ticket", fallback.ticket || "");
    verifyFd.set("outputs_json", JSON.stringify(runRes.outputs));
    verifyFd.set("errors_json", JSON.stringify(runRes.errors));
    verifyFd.set("runtimes_json", JSON.stringify(runRes.runtimes));
    const vr = await fetch("/coding/api/submit-browser-verify", { method: "POST", body: verifyFd, credentials: "same-origin" });
    const vd = await vr.json();
    if (!vd.ok || !vd.result) return false;
    renderAjaxResult(vd.result);
    if (typeof vd.solved_count === "number") {
      const sc = document.getElementById("lcSolvedCount");
      if (sc) sc.textContent = String(vd.solved_count);
    }
    if (typeof vd.streak_days === "number") {
      const sd = document.getElementById("lcStreakDays");
      if (sd) sd.textContent = String(vd.streak_days);
    }
    if (vd.editorial) renderAjaxEditorial(vd.editorial);
    if (Array.isArray(vd.timeline)) renderAjaxTimeline(vd.timeline);
    return true;
  }
  async function runInPlace(endpoint, actionKey, triggerButton) {
    if (actionInFlight) return;
    actionInFlight = true;
    syncCodeFromEditor();
    setBusyState(actionKey, triggerButton);
    if (idemKeyField && actionKey === "/coding/submit") {
      idemKeyField.value = "submit-" + Date.now() + "-" + Math.random().toString(16).slice(2, 10);
    }
    const fd = new FormData(form);
    if (actionKey === "/coding/run") {
      fd.delete("idem_key");
    }
    const inlineCustom = document.getElementById("lcInlineCustomInput");
    if (actionKey === "/coding/run" && lcUseInlineCustom && inlineCustom) {
      fd.set("custom_input", inlineCustom.value || "");
    }
    try {
      const resp = await fetch(endpoint, { method: "POST", body: fd, credentials: "same-origin" });
      const data = await resp.json();
      if (!data.ok) {
        if (resp.status === 401 && data.login_required) {
          openAuthModal();
          return;
        }
        const errMsg = data.error || "Execution failed.";
        const resTabBtn = document.querySelector('.lc-tab-btn[data-tab="lc-result-tab"]');
        const resPanel = document.getElementById("lc-result-tab");
        if (resTabBtn) resTabBtn.click();
        if (resPanel) {
          resPanel.innerHTML = `<div class="lc-err-box">${escHtml(errMsg)}</div>`;
        } else {
          alert(errMsg);
        }
        return;
      }
      if (data.judge_job && data.judge_job.job_id) {
        const panel = document.getElementById("lc-result-tab");
        if (panel) {
          panel.innerHTML = '<div class="lc-verdict-row"><div class="lc-verdict-title">Judging...</div><span class="lc-kpi-pill">Queued</span></div>';
          openResults();
        }
        const pollJob = async () => {
          const jr = await fetch("/coding/judge-status/" + encodeURIComponent(data.judge_job.job_id), { credentials: "same-origin" });
          const jd = await jr.json();
          if (jd.status === "completed" && jd.result) {
            if (jd.browser_fallback && await runBrowserSubmitFallback(jd.browser_fallback, panel)) {
              return;
            }
            renderAjaxResult(jd.result);
            if (typeof jd.solved_count === "number") {
              const sc = document.getElementById("lcSolvedCount");
              if (sc) sc.textContent = String(jd.solved_count);
            }
            if (typeof jd.streak_days === "number") {
              const sd = document.getElementById("lcStreakDays");
              if (sd) sd.textContent = String(jd.streak_days);
            }
            if (Array.isArray(jd.timeline)) renderAjaxTimeline(jd.timeline);
            return;
          }
          if (jd.status === "failed") {
            if (panel) panel.innerHTML = `<div class="lc-err-box">${escHtml(jd.error || "Judge failed.")}</div>`;
            return;
          }
          setTimeout(pollJob, 1200);
        };
        setTimeout(pollJob, 800);
        return;
      }
      if (data.result) {
        const lang = languageSelect.value || "python";
        const canLocal = window.ResuMateBrowserSandbox && window.ResuMateBrowserSandbox.canRun(lang);
        if (actionKey === "/coding/run" && data.result.failure_reason === "service_unavailable" && canLocal) {
          const panel = document.getElementById("lc-result-tab");
          if (panel) {
            panel.innerHTML = '<div class="lc-verdict-row"><div class="lc-verdict-title">Running in browser sandbox...</div><span class="lc-kpi-pill">Fallback</span></div>';
            openResults();
          }
          const customVal = (lcUseInlineCustom && inlineCustom) ? (inlineCustom.value || "") : (fd.get("custom_input") || "");
          const localResult = await window.ResuMateBrowserSandbox.runTests({
            language: lang,
            code: codeField.value || "",
            customInput: String(customVal),
            sampleTests,
            onStatus: (msg) => {
              if (panel) {
                panel.innerHTML = `<div class="lc-verdict-row"><div class="lc-verdict-title">${escHtml(msg)}</div><span class="lc-kpi-pill">Browser sandbox</span></div>`;
              }
            },
          });
          if (localResult) {
            if (data.result.complexity) localResult.complexity = data.result.complexity;
            renderAjaxResult(localResult);
            if (typeof data.solved_count === "number") {
              const sc = document.getElementById("lcSolvedCount");
              if (sc) sc.textContent = String(data.solved_count);
            }
            if (typeof data.streak_days === "number") {
              const sd = document.getElementById("lcStreakDays");
              if (sd) sd.textContent = String(data.streak_days);
            }
            if (Array.isArray(data.timeline)) renderAjaxTimeline(data.timeline);
            const saveEl = document.getElementById("lcSaveStatus");
            if (saveEl) saveEl.textContent = "Saved";
            return;
          }
        }
        if (actionKey === "/coding/submit" && data.browser_fallback && canLocal) {
          const panel = document.getElementById("lc-result-tab");
          if (await runBrowserSubmitFallback(data.browser_fallback, panel)) {
            return;
          }
          data.result.submit_fallback_note = "Could not complete browser sandbox submission — please try again in a moment.";
        } else if (actionKey === "/coding/submit" && data.result.failure_reason === "service_unavailable" && canLocal) {
          data.result.submit_fallback_note = "Remote grader is temporarily unavailable — click Run to test sample cases in the in-browser sandbox right now.";
        }
        renderAjaxResult(data.result);
      }
      if (typeof data.solved_count === "number") {
        const sc = document.getElementById("lcSolvedCount");
        if (sc) sc.textContent = String(data.solved_count);
      }
      if (typeof data.streak_days === "number") {
        const sd = document.getElementById("lcStreakDays");
        if (sd) sd.textContent = String(data.streak_days);
      }
      if (data.editorial) renderAjaxEditorial(data.editorial);
      if (Array.isArray(data.timeline)) renderAjaxTimeline(data.timeline);
      const saveEl = document.getElementById("lcSaveStatus");
      if (saveEl) saveEl.textContent = "Saved";
    } catch (e) {
      form.action = actionKey;
      form.submit();
    } finally {
      actionInFlight = false;
      clearBusyState();
    }
  }
  function submitTo(action, triggerButton) {
    if (triggerButton?.disabled) return;
    if ((action === "/coding/run" || action === "/coding/submit") && !LC_IS_SIGNED_IN) {
      syncCodeFromEditor();
      try { localStorage.setItem(draftKey, codeField.value || ""); } catch (e) {}
      openAuthModal();
      return;
    }
    if (action === "/coding/run") {
      runInPlace("/coding/api/run", action, triggerButton);
      return;
    }
    if (action === "/coding/submit") {
      window.resumateTrack("coding_submission", {
        problem_id: String(LC_BOOT.selectedProblemId || ""),
        language: languageSelect.value || "python"
      });
      runInPlace("/coding/api/submit", action, triggerButton);
      return;
    }
    syncCodeFromEditor();
    setBusyState(action, triggerButton);
    form.action = action;
    form.submit();
  }

  let currentProblemId = String(LC_BOOT.selectedProblemId || "");
  let draftKey = "lc_draft_" + currentProblemId + "_" + (languageSelect.value || "python");
  let initialCode = codeField.value || "";
  try {
    const savedDraft = localStorage.getItem(draftKey);
    if (savedDraft && savedDraft.trim() && (!initialCode.trim() || initialCode === (starters[languageSelect.value] || ""))) {
      initialCode = savedDraft;
    }
  } catch (e) {}
  editor.setValue(initialCode, -1);
  editor.session.setMode(aceMode(languageSelect.value));
  syncTheme();
  const cursorPosEl = document.getElementById("lcCursorPos");
  const saveStatusEl = document.getElementById("lcSaveStatus");
  if (cursorPosEl) {
    editor.selection.on("changeCursor", function () {
      const pos = editor.getCursorPosition();
      cursorPosEl.textContent = "Ln " + (pos.row + 1) + ", Col " + (pos.column + 1);
    });
  }
  let saveTimer = null;
  let suppressNextSave = false;
  editor.session.on("change", function () {
    if (suppressNextSave) return;
    if (saveStatusEl) saveStatusEl.textContent = "Saving...";
    let savedOk = true;
    try { localStorage.setItem(draftKey, editor.getValue()); } catch (e) { savedOk = false; }
    if (saveTimer) clearTimeout(saveTimer);
    saveTimer = setTimeout(function () {
      if (saveStatusEl) saveStatusEl.textContent = savedOk ? "Saved locally" : "Not saved";
    }, 350);
  });

  applyEditorSettings(getEditorSettings());

  const resizer = document.getElementById("lcResizer");
  const workspaceEl = document.querySelector(".lc-workspace");
  if (resizer && workspaceEl) {
    let dragging = false;
    resizer.addEventListener("mousedown", function (e) {
      dragging = true;
      resizer.classList.add("dragging");
      e.preventDefault();
    });
    window.addEventListener("mousemove", function (e) {
      if (!dragging) return;
      const rect = workspaceEl.getBoundingClientRect();
      const pct = Math.max(28, Math.min(68, ((e.clientX - rect.left) / rect.width) * 100));
      workspaceEl.style.setProperty("--lc-left-w", pct.toFixed(1) + "%");
      editor.resize();
    });
    window.addEventListener("mouseup", function () {
      if (dragging) {
        dragging = false;
        resizer.classList.remove("dragging");
      }
    });
  }

  languageSelect.addEventListener("change", function () {
    const nextLang = languageSelect.value || "python";
    const pid = problemSelect ? problemSelect.value : currentProblemId;
    try { localStorage.setItem(draftKey, editor.getValue()); } catch (e) {}
    draftKey = "lc_draft_" + pid + "_" + nextLang;
    let nextCode = starters[nextLang] || "";
    try {
      const savedNext = localStorage.getItem(draftKey);
      if (savedNext !== null) nextCode = savedNext;
    } catch (e) {}
    if (saveTimer) { clearTimeout(saveTimer); saveTimer = null; }
    suppressNextSave = true;
    editor.session.setMode(aceMode(nextLang));
    editor.setValue(nextCode, -1);
    suppressNextSave = false;
    syncCodeFromEditor();
    if (saveStatusEl) {
      saveStatusEl.textContent = nextCode === (starters[nextLang] || "") ? "Default" : "Saved locally";
    }
    try {
      const nextUrl = new URL(window.location.href);
      nextUrl.searchParams.set("problem", pid);
      nextUrl.searchParams.set("language", nextLang);
      window.history.replaceState({}, "", nextUrl.pathname + nextUrl.search + nextUrl.hash);
    } catch (e) {}
    document.querySelectorAll(".lc-problem-nav a[href*='/coding?problem=']").forEach(function (a) {
      try {
        const u = new URL(a.getAttribute("href"), window.location.origin);
        u.searchParams.set("language", nextLang);
        a.setAttribute("href", u.pathname + u.search);
      } catch (e) {}
    });
    document.querySelectorAll(".cp-queue-panel[data-language]").forEach(function (el) {
      el.setAttribute("data-language", nextLang);
    });
  });

  const timedModeSelect = document.getElementById("timed_mode");
  if (timedModeSelect && form) {
    timedModeSelect.addEventListener("change", function () {
      syncCodeFromEditor();
      form.action = "/coding/timed/set";
      form.method = "post";
      form.submit();
    });
  }

  runBtn.addEventListener("click", function () { submitTo("/coding/run", runBtn); });
  if (hintBtn) hintBtn.addEventListener("click", function () { submitTo("/coding/hint", hintBtn); });
  submitBtn.addEventListener("click", function () { if (!timedLocked) submitTo("/coding/submit", submitBtn); });
  resetBtn.addEventListener("click", function () {
    if (saveTimer) { clearTimeout(saveTimer); saveTimer = null; }
    suppressNextSave = true;
    editor.setValue(starters[languageSelect.value] || "", -1);
    suppressNextSave = false;
    syncCodeFromEditor();
    try { localStorage.removeItem(draftKey); } catch (e) {}
    if (saveStatusEl) saveStatusEl.textContent = "Default";
  });

  editor.commands.addCommand({
    name: "runCode",
    bindKey: { win: "Ctrl-Enter|Ctrl-'", mac: "Command-Enter|Command-'" },
    exec: function () { submitTo("/coding/run", runBtn); }
  });
  editor.commands.addCommand({
    name: "submitCode",
    bindKey: { win: "Ctrl-Shift-Enter", mac: "Command-Shift-Enter" },
    exec: function () { if (!timedLocked) submitTo("/coding/submit", submitBtn); }
  });

  document.querySelectorAll(".lc-tab-btn[data-tab]").forEach((btn) => {
    const activateTab = (tabBtn) => {
      const scope = tabBtn.closest(".cp-tab-scope");
      const target = tabBtn.dataset.tab;
      if (!scope || !target) return;
      if (scope.classList.contains('collapsed')) toggleConsoleDrawer(document.getElementById('lcDrawerBtn'));
      scope.querySelectorAll(".lc-tab-btn[data-tab]").forEach((b) => {
        b.classList.remove("active");
        b.setAttribute("aria-selected", "false");
        b.setAttribute("tabindex", "-1");
      });
      scope.querySelectorAll(".lc-tab-panel").forEach((p) => p.classList.remove("active"));
      tabBtn.classList.add("active");
      tabBtn.setAttribute("aria-selected", "true");
      tabBtn.setAttribute("tabindex", "0");
      const panel = scope.querySelector("#" + target);
      if (panel) {
        panel.classList.add("active");
        panel.parentElement.scrollTop = 0;
      }
    };
    btn.addEventListener("click", function () { activateTab(btn); });
    btn.addEventListener("keydown", function (e) {
      if (!["ArrowLeft", "ArrowRight", "Home", "End"].includes(e.key)) return;
      const scope = btn.closest(".cp-tab-scope");
      if (!scope) return;
      const tabs = Array.from(scope.querySelectorAll(".lc-tab-btn[data-tab]"));
      const idx = tabs.indexOf(btn);
      if (idx < 0 || !tabs.length) return;
      e.preventDefault();
      let nextIdx = idx;
      if (e.key === "ArrowRight") nextIdx = (idx + 1) % tabs.length;
      else if (e.key === "ArrowLeft") nextIdx = (idx - 1 + tabs.length) % tabs.length;
      else if (e.key === "Home") nextIdx = 0;
      else if (e.key === "End") nextIdx = tabs.length - 1;
      tabs[nextIdx].focus();
      activateTab(tabs[nextIdx]);
    });
  });

  if (countdownEl) {
    let remaining = Number(countdownEl.dataset.remaining || 0);
    const fmt = (s) => String(Math.floor(Math.max(0, s) / 60)).padStart(2, "0") + ":" + String(Math.max(0, s) % 60).padStart(2, "0");
    countdownEl.textContent = fmt(remaining);
    const timer = setInterval(function () {
      remaining -= 1;
      countdownEl.textContent = fmt(remaining);
      if (remaining <= 0) {
        clearInterval(timer);
        if (timedStatusEl) timedStatusEl.textContent = "Expired";
      }
    }, 1000);
  }

  if (queuePanel) {
    const jobId = queuePanel.dataset.jobId;
    const statusText = document.getElementById("jobStatusText");
    const poll = function () {
      fetch("/coding/judge-status/" + encodeURIComponent(jobId), { credentials: "same-origin" })
        .then((r) => r.json())
        .then((data) => {
          if (!data || !data.ok) return;
          if (statusText) statusText.textContent = data.status;
          if (data.status === "completed" && data.redirect_url) { window.location.href = data.redirect_url; return; }
          if (data.status === "failed") return;
          setTimeout(poll, 1600);
        })
        .catch(() => setTimeout(poll, 2400));
    };
    setTimeout(poll, 1000);
  }

  const observer = new MutationObserver(syncTheme);
  observer.observe(document.documentElement, { attributes: true, attributeFilter: ["class"] });
  observer.observe(document.body, { attributes: true, attributeFilter: ["class"] });
  window.addEventListener("resize", function () { editor.resize(); });

  let problemFetchSeq = 0;
  window.loadProblemInPlace = async function (nextPid, opts) {
    const pid = String(nextPid || "").trim();
    const lang = (opts && opts.language) || languageSelect.value || "python";
    const pushHistory = !(opts && opts.pushHistory === false);
    if (!pid) return;
    // Timed mode or active judge queue falls back to full SSR load
    if (document.getElementById("timedCountdown") || document.querySelector(".cp-queue-panel")) {
      window.location.href = "/coding?problem=" + encodeURIComponent(pid) + "&language=" + encodeURIComponent(lang);
      return;
    }
    try { localStorage.setItem(draftKey, editor.getValue()); } catch (e) {}
    const seq = ++problemFetchSeq;
    try {
      const resp = await fetch("/coding/api/problem/" + encodeURIComponent(pid) + "?language=" + encodeURIComponent(lang), {
        credentials: "same-origin",
        headers: { "Accept": "application/json" },
      });
      if (!resp.ok) throw new Error("HTTP " + resp.status);
      const data = await resp.json();
      if (seq !== problemFetchSeq) return;
      if (!data || !data.ok) throw new Error("Invalid problem payload");
      if (data.timed_enabled) {
        window.location.href = "/coding?problem=" + encodeURIComponent(data.id) + "&language=" + encodeURIComponent(lang);
        return;
      }

      currentProblemId = data.id;
      LC_BOOT.selectedProblemId = data.id;
      starters = data.starters || {};
      sampleTests = Array.isArray(data.sample_tests) ? data.sample_tests : [];
      LC_BOOT.starters = starters;
      LC_BOOT.sampleTests = sampleTests;
      lcUseInlineCustom = false;

      const descPane = document.getElementById("lc-desc-tab");
      if (descPane && typeof data.desc_html === "string") descPane.innerHTML = data.desc_html;
      const tcPane = document.getElementById("lc-testcase-tab");
      if (tcPane && typeof data.testcase_html === "string") tcPane.innerHTML = data.testcase_html;
      const descTabBtn = document.querySelector('.lc-tab-btn[data-tab="lc-desc-tab"]');
      if (descTabBtn) descTabBtn.click();
      const tcTabBtn = document.querySelector('.lc-tab-btn[data-tab="lc-testcase-tab"]');
      if (tcTabBtn) tcTabBtn.click();
      const resPane = document.getElementById("lc-result-tab");
      if (resPane) resPane.innerHTML = '<p class="lc-muted" style="padding:12px;">Run your code to see results here.</p>';
      const reviewBox = document.getElementById("lcAiReviewBox");
      if (reviewBox) reviewBox.innerHTML = "";
      const editorialEl = document.getElementById("lcEditorialContent");
      if (editorialEl) editorialEl.innerHTML = '<p class="lc-muted">Click Analyze My Code to review your solution for this problem.</p>';
      if (typeof renderAjaxTimeline === "function") {
        renderAjaxTimeline(Array.isArray(data.timeline) ? data.timeline : []);
      }
      const leftBody = document.querySelector(".lc-left-body");
      if (leftBody) leftBody.scrollTop = 0;

      const pidInput = form ? form.querySelector('input[name="problem_id"]') : null;
      if (pidInput) pidInput.value = data.id;
      if (problemSelect) problemSelect.value = data.id;
      if (languageSelect && languageSelect.value !== lang) languageSelect.value = lang;

      draftKey = "lc_draft_" + data.id + "_" + lang;
      let nextCode = starters[lang] || "";
      try {
        const saved = localStorage.getItem(draftKey);
        if (saved !== null) nextCode = saved;
      } catch (e) {}
      if (saveTimer) { clearTimeout(saveTimer); saveTimer = null; }
      suppressNextSave = true;
      editor.session.setMode(aceMode(lang));
      editor.setValue(nextCode, -1);
      suppressNextSave = false;
      syncCodeFromEditor();
      if (saveStatusEl) saveStatusEl.textContent = nextCode === (starters[lang] || "") ? "Default" : "Saved locally";

      const prevLink = document.querySelector('.lc-problem-nav a[aria-label="Previous problem"]');
      const nextLink = document.querySelector('.lc-problem-nav a[aria-label="Next problem"]');
      if (prevLink && data.prev_id) prevLink.setAttribute("href", "/coding?problem=" + encodeURIComponent(data.prev_id) + "&language=" + encodeURIComponent(lang));
      if (nextLink && data.next_id) nextLink.setAttribute("href", "/coding?problem=" + encodeURIComponent(data.next_id) + "&language=" + encodeURIComponent(lang));
      document.title = data.title + " Coding Editor | ResuMate";

      if (pushHistory) {
        const nextUrl = "/coding?problem=" + encodeURIComponent(data.id) + "&language=" + encodeURIComponent(lang);
        try { window.history.pushState({ problem: data.id, language: lang }, "", nextUrl); } catch (e) {}
      }
    } catch (err) {
      if (seq !== problemFetchSeq) return;
      window.location.href = "/coding?problem=" + encodeURIComponent(pid) + "&language=" + encodeURIComponent(lang);
    }
  };

  document.querySelectorAll(".lc-problem-nav a[href*='/coding?problem=']").forEach(function (a) {
    a.addEventListener("click", function (e) {
      if (e.metaKey || e.ctrlKey || e.shiftKey || e.altKey || e.button !== 0) return;
      try {
        const u = new URL(a.getAttribute("href"), window.location.origin);
        const targetPid = u.searchParams.get("problem");
        if (targetPid) {
          e.preventDefault();
          window.loadProblemInPlace(targetPid, { language: languageSelect.value || "python" });
        }
      } catch (err) {}
    });
  });

  window.addEventListener("popstate", function () {
    try {
      const u = new URL(window.location.href);
      const pid = u.searchParams.get("problem");
      const lang = u.searchParams.get("language") || languageSelect.value || "python";
      if (pid && pid !== currentProblemId) {
        window.loadProblemInPlace(pid, { language: lang, pushHistory: false });
      }
    } catch (err) {}
  });

  try {
    const savedLayout = localStorage.getItem("lc_workspace_layout");
    if (savedLayout && savedLayout !== "default") setWorkspaceLayout(savedLayout);
  } catch (e) {}
  if (document.querySelector("#lc-result-tab.active")) openResults();
  document.addEventListener("keydown", e => {
    if (e.key === "Escape") {
      document.querySelectorAll(".lc-layout-menu.open").forEach(menu => {
        menu.classList.remove("open");
        menu.previousElementSibling.focus();
      });
    } else if ((e.metaKey || e.ctrlKey) && e.key === "'" && !e.shiftKey && !e.altKey) {
      const tag = (e.target && e.target.tagName) ? e.target.tagName.toLowerCase() : "";
      if (tag !== "input" && tag !== "textarea" && tag !== "select" && !(e.target && e.target.isContentEditable)) {
        e.preventDefault();
        submitTo("/coding/run", runBtn);
      }
    }
  });
  document.addEventListener("click", function (e) {
    const wrap = document.querySelector(".lc-layout-wrap");
    const menu = document.getElementById("lcLayoutMenu");
    if (menu && wrap && !wrap.contains(e.target)) menu.classList.remove("open");
    const setWrap = document.getElementById("lcSettingsWrap");
    const setMenu = document.getElementById("lcSettingsMenu");
    if (setMenu && setWrap && !setWrap.contains(e.target)) setMenu.classList.remove("open");
  });
});
