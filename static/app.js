/* Diabetes Risk Prediction System - front end (talks to the Flask REST API under /api) */
const $app = document.getElementById("app");
let ME = null, SYMPTOMS = [];

const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const badge = r => r ? `<span class="badge ${esc(r)}">${esc(r.toUpperCase())}</span>` : `<span class="badge none">-</span>`;
const pct = p => (p * 100).toFixed(1) + "%";

function toast(msg, bad) {
  const t = document.getElementById("toast");
  t.textContent = msg; t.className = "show" + (bad ? " bad" : "");
  setTimeout(() => t.className = "", 3200);
}

async function api(path, opts = {}) {
  const o = {method: opts.method || "GET", headers: {}, credentials: "same-origin"};
  if (opts.body !== undefined) { o.headers["Content-Type"] = "application/json"; o.body = JSON.stringify(opts.body); }
  let res;
  try { res = await fetch("/api" + path, o); }
  catch (e) { throw {error: "Cannot reach the server. Is it running?"}; }
  const data = await res.json().catch(() => ({}));
  if (res.status === 401 && ME) { ME = null; renderLogin(); throw {error: "Session expired. Please log in again."}; }
  if (!res.ok) throw {...data, status: res.status};
  return data;
}

function formData(form) {
  const d = {};
  new FormData(form).forEach((v, k) => { d[k] = v; });
  form.querySelectorAll('input[type=checkbox]').forEach(c => { if (!c.name.startsWith("sym_")) d[c.name] = c.checked; });
  return d;
}
function showFieldErrors(form, fields) {
  form.querySelectorAll(".field").forEach(f => { f.classList.remove("err"); const m = f.querySelector(".msg"); if (m) m.remove(); });
  Object.entries(fields || {}).forEach(([k, msg]) => {
    const el = form.querySelector(`[name="${k}"]`); if (!el) return;
    const f = el.closest(".field"); f.classList.add("err");
    f.insertAdjacentHTML("beforeend", `<div class="msg">${esc(msg)}</div>`);
  });
}

/* ------------------------------------------------------------ login / layout */
function renderLogin() {
  $app.innerHTML = `<div class="login"><div class="card">
    <h1>Diabetes Risk Prediction</h1><p class="sub">Suam Health Centre II, Bukwo</p>
    <form id="f"><div class="field"><label>Username</label><input name="username" autofocus required></div>
    <div class="field"><label>Password</label><input name="password" type="password" required></div>
    <button style="width:100%">Log in</button></form>
    <p class="disclaimer" style="margin-top:1rem">Authorised health workers only. This system gives a risk estimate to support clinical assessment; it does not diagnose diabetes.</p>
  </div></div>`;
  document.getElementById("f").onsubmit = async e => {
    e.preventDefault();
    try { const r = await api("/auth/login", {method: "POST", body: formData(e.target)}); ME = r.user; await boot(); }
    catch (err) { toast(err.error || "Login failed", true); }
  };
}

function layout(active, html) {
  const links = [["dashboard", "Dashboard"], ["patients", "Patients"], ["records", "Prediction records"],
                 ["reports", "Reports"], ["model", "Model information"]];
  if (ME.role === "admin") links.push(["users", "User accounts"]);
  const tabs = [["dashboard", "&#127968;", "Home"], ["patients", "&#128101;", "Patients"],
                ["records", "&#128203;", "Records"], ["reports", "&#128202;", "Reports"]];
  const moreActive = !tabs.some(t => t[0] === active);
  $app.innerHTML = `<div class="layout"><aside class="side">
    <div class="brand">Diabetes Prediction System<small>Suam Health Centre II</small></div>
    <nav>${links.map(([h, t]) => `<a href="#/${h}" class="${active === h ? "active" : ""}">${t}</a>`).join("")}</nav>
    <div class="who"><b>${esc(ME.full_name)}</b><br><span style="opacity:.8">${ME.role === "admin" ? "Administrator" : "Health worker"}</span><br>
      <button class="sm inst" hidden>Install app</button><button class="sm" id="pw">Password</button><button class="sm" id="out">Log out</button></div>
  </aside>
  <div class="mtop"><span>Diabetes Prediction</span><small>${esc(ME.full_name)}</small></div>
  <main>${html}</main>
  <nav class="tabbar">${tabs.map(([h, ic, t]) => `<a href="#/${h}" class="${active === h ? "on" : ""}"><i>${ic}</i>${t}</a>`).join("")}
    <a href="#" id="more" class="${moreActive && active ? "on" : ""}"><i>&#8943;</i>More</a></nav>
  <div class="sheet" id="sheet" hidden>
    <a href="#/model">Model information</a>${ME.role === "admin" ? `<a href="#/users">User accounts</a>` : ""}
    <button class="inst" hidden>Install app on this phone</button>
    <button id="pw2" class="sec">Change password</button><button id="out2" class="sec">Log out</button>
  </div></div>`;
  const logout = async () => { await api("/auth/logout", {method: "POST"}).catch(() => {}); ME = null; renderLogin(); };
  document.getElementById("out").onclick = logout; document.getElementById("out2").onclick = logout;
  document.getElementById("pw").onclick = changePassword; document.getElementById("pw2").onclick = changePassword;
  const sheet = document.getElementById("sheet");
  document.getElementById("more").onclick = e => { e.preventDefault(); sheet.hidden = !sheet.hidden; };
  sheet.querySelectorAll("a").forEach(a => a.onclick = () => { sheet.hidden = true; });
  document.querySelectorAll(".inst").forEach(b => { b.hidden = !window.__inst; b.onclick = installApp; });
}
async function installApp() {
  if (!window.__inst) return;
  window.__inst.prompt(); await window.__inst.userChoice; window.__inst = null;
  document.querySelectorAll(".inst").forEach(b => b.hidden = true);
}

async function changePassword() {
  const cur = prompt("Current password:"); if (cur === null) return;
  const nw = prompt("New password (at least 8 characters):"); if (nw === null) return;
  try { await api("/auth/change-password", {method: "POST", body: {current_password: cur, new_password: nw}}); toast("Password changed."); }
  catch (e) { toast(e.error, true); }
}

/* ------------------------------------------------------------ pages */
async function pageDashboard() {
  const s = await api("/reports/summary");
  const recent = (await api("/predictions?limit=8")).predictions;
  layout("dashboard", `<h1>Dashboard</h1><p class="sub">Overview of screening activity</p>
    <div class="grid g4">
      <div class="card"><div class="stat">${s.total_patients}</div><div class="stat-l">Registered patients</div></div>
      <div class="card"><div class="stat">${s.total_assessments}</div><div class="stat-l">Assessments done</div></div>
      <div class="card"><div class="stat" style="color:var(--high)">${s.by_risk.high}</div><div class="stat-l">High-risk results</div></div>
      <div class="card"><div class="stat">${s.urgent_referrals}</div><div class="stat-l">Urgent referrals</div></div>
    </div>
    <div class="grid g2"><div class="card"><h2>Risk distribution</h2>${riskBars(s.by_risk)}</div>
    <div class="card"><h2>Quick actions</h2><p><a class="btn" href="#/patients">Find or register a patient</a></p>
    <p class="disclaimer">To assess a client: open the patient, then choose "New assessment".</p></div></div>
    <div class="card"><h2>Recent assessments</h2>${predTable(recent)}</div>`);
}

function riskBars(by) {
  const tot = by.low + by.medium + by.high || 1, col = {low: "var(--low)", medium: "var(--med)", high: "var(--high)"};
  return ["low", "medium", "high"].map(k => `<div>${badge(k)} <b>${by[k]}</b> <span class="muted">(${(by[k] / tot * 100).toFixed(0)}%)</span>
    <div class="bar"><div style="width:${by[k] / tot * 100}%;background:${col[k]}"></div></div></div>`).join("");
}

function predTable(rows) {
  if (!rows.length) return `<p class="muted">No assessments recorded yet.</p>`;
  return `<table class="rt"><tr class="hd"><th>Date</th><th>Patient</th><th>Glucose</th><th>BMI</th><th>Probability</th><th>Risk</th></tr>` +
    rows.map(r => `<tr class="click" onclick="location.hash='#/result/${r.id}'"><td data-label="Date">${esc(r.created_at)}</td>
    <td data-label="Patient">${esc(r.patient_name)} <span class="muted">${esc(r.patient_code)}</span></td><td data-label="Glucose">${esc(r.glucose_mgdl)} mg/dL</td>
    <td data-label="BMI">${esc(r.bmi)}</td><td data-label="Probability">${pct(r.probability)}</td><td data-label="Risk">${badge(r.risk_level)}${r.urgent_referral ? " &#9888;" : ""}</td></tr>`).join("") + `</table>`;
}

async function pagePatients() {
  layout("patients", `<h1>Patients</h1><p class="sub">Search existing clients or register a new one</p>
    <div class="card"><div class="toolbar"><div class="grow"><label>Search by name or patient code</label><input id="q" placeholder="e.g. Sarah or SHC-00001"></div>
    <button id="new">+ Register patient</button></div><div id="list"></div></div><div id="formbox"></div>`);
  const load = async () => {
    const rows = (await api("/patients?q=" + encodeURIComponent(document.getElementById("q").value))).patients;
    document.getElementById("list").innerHTML = rows.length ? `<table class="rt"><tr class="hd"><th>Code</th><th>Name</th><th>Sex</th><th>Village</th><th>Assessments</th><th>Last risk</th></tr>` +
      rows.map(p => `<tr class="click" onclick="location.hash='#/patient/${p.id}'"><td data-label="Code">${esc(p.patient_code)}</td><td data-label="Name"><b>${esc(p.full_name)}</b></td>
      <td data-label="Sex">${esc(p.sex)}</td><td data-label="Village">${esc(p.village)}</td><td data-label="Assessments">${p.assessments}</td><td data-label="Last risk">${badge(p.last_risk)}</td></tr>`).join("") + `</table>` : `<p class="muted">No patients found.</p>`;
  };
  let t; document.getElementById("q").oninput = () => { clearTimeout(t); t = setTimeout(load, 250); };
  document.getElementById("new").onclick = () => patientForm(document.getElementById("formbox"), null, load);
  load();
}

function patientForm(box, p, after) {
  p = p || {};
  box.innerHTML = `<div class="card"><h2>${p.id ? "Edit patient" : "Register new patient"}</h2><form id="pf"><div class="grid g3">
    <div class="field"><label>Full name *</label><input name="full_name" value="${esc(p.full_name)}"></div>
    <div class="field"><label>Sex *</label><select name="sex"><option value="">Select...</option>
      <option value="female" ${p.sex === "female" ? "selected" : ""}>Female</option><option value="male" ${p.sex === "male" ? "selected" : ""}>Male</option></select></div>
    <div class="field"><label>Date of birth</label><input type="date" name="date_of_birth" value="${esc(p.date_of_birth)}"></div>
    <div class="field"><label>Phone</label><input name="phone" value="${esc(p.phone)}"></div>
    <div class="field"><label>Village</label><input name="village" value="${esc(p.village)}"></div></div>
    <button>Save</button> <button type="button" class="sec" id="cancel">Cancel</button></form></div>`;
  document.getElementById("cancel").onclick = () => box.innerHTML = "";
  document.getElementById("pf").onsubmit = async e => {
    e.preventDefault();
    try {
      const body = formData(e.target);
      const r = p.id ? await api("/patients/" + p.id, {method: "PUT", body}) : await api("/patients", {method: "POST", body});
      toast(p.id ? "Patient updated." : "Patient registered: " + r.patient_code); box.innerHTML = "";
      if (!p.id) location.hash = "#/patient/" + r.id; else after && after();
    } catch (err) { showFieldErrors(e.target, err.fields); toast(err.error, true); }
  };
}

async function pagePatient(id) {
  const p = (await api("/patients/" + id)).patient;
  const preds = (await api("/predictions?patient_id=" + id)).predictions;
  layout("patients", `<p><a href="#/patients">&larr; All patients</a></p>
    <div class="card"><div class="toolbar"><div class="grow"><h1>${esc(p.full_name)}</h1>
    <p class="sub">${esc(p.patient_code)} &middot; ${esc(p.sex)} &middot; DOB: ${esc(p.date_of_birth || "not recorded")} &middot; ${esc(p.village || "")} ${esc(p.phone || "")}</p></div>
    <button class="sec" id="edit">Edit</button><a class="btn" href="#/assess/${p.id}">New assessment</a></div></div>
    <div id="formbox"></div><div class="card"><h2>Assessment history</h2>${predTable(preds)}</div>`);
  document.getElementById("edit").onclick = () => patientForm(document.getElementById("formbox"), p, () => pagePatient(id));
}

async function pageAssess(id) {
  const p = (await api("/patients/" + id)).patient;
  if (!SYMPTOMS.length) SYMPTOMS = (await api("/symptoms")).symptoms;
  let age = "";
  if (p.date_of_birth) { age = Math.floor((Date.now() - new Date(p.date_of_birth)) / 31557600000); }
  const symBox = urgent => SYMPTOMS.filter(s => s.urgent === urgent).map(s =>
    `<label class="${urgent ? "danger" : ""}"><input type="checkbox" name="sym_${s.key}"> ${esc(s.label)}</label>`).join("");
  layout("patients", `<p><a href="#/patient/${p.id}">&larr; ${esc(p.full_name)}</a></p><h1>New assessment</h1>
    <p class="sub">${esc(p.full_name)} (${esc(p.patient_code)})</p>
    <form id="af"><div class="card"><h2>Health measurements</h2><div class="grid g3">
      <div class="field"><label>Age (years) *</label><input name="age" type="number" value="${age}"></div>
      <div class="field"><label>Glucose *</label><div class="row"><input name="glucose" type="number" step="0.1">
        <select name="glucose_unit" class="auto" style="max-width:96px"><option>mg/dL</option><option>mmol/L</option></select></div></div>
      <div class="field"><label>Glucose test type</label><select name="glucose_type"><option value="random">Random</option><option value="fasting">Fasting</option></select></div>
      <div class="field"><label>Systolic BP (mmHg)</label><input name="systolic_bp" type="number"></div>
      <div class="field"><label>Diastolic BP (mmHg) *</label><input name="diastolic_bp" type="number"></div>
      <div class="field"><label>Weight (kg)</label><input name="weight_kg" type="number" step="0.1"></div>
      <div class="field"><label>Height (cm)</label><input name="height_cm" type="number" step="0.1"></div>
      <div class="field"><label>BMI (or leave blank to calculate from weight and height)</label><input name="bmi" type="number" step="0.1"></div>
      <div class="field"><label>Family history of diabetes</label><label style="font-weight:400"><input type="checkbox" name="family_history" style="width:auto"> Parent or sibling has diabetes</label></div>
    </div></div>
    <div class="card"><h2>Symptoms reported by the client (optional)</h2><div class="checks">${symBox(false)}</div>
      <h3 style="color:var(--high)">Danger signs (tick = immediate referral)</h3><div class="checks">${symBox(true)}</div></div>
    <button>Get risk prediction</button> <span class="disclaimer">Supports, but never replaces, laboratory tests and clinical judgement.</span></form>`);
  document.getElementById("af").onsubmit = async e => {
    e.preventDefault();
    const body = formData(e.target); body.patient_id = id;
    body.symptoms = [...e.target.querySelectorAll('input[name^="sym_"]:checked')].map(c => c.name.slice(4));
    try { const r = await api("/predictions", {method: "POST", body}); toast("Prediction saved."); location.hash = "#/result/" + r.prediction.id; }
    catch (err) { showFieldErrors(e.target, err.fields); toast(err.error, true); }
  };
}

async function pageResult(id) {
  const r = (await api("/predictions/" + id)).prediction;
  const labels = Object.fromEntries(SYMPTOMS.map(s => [s.key, s.label]));
  if (!SYMPTOMS.length) SYMPTOMS = (await api("/symptoms")).symptoms, SYMPTOMS.forEach(s => labels[s.key] = s.label);
  layout("patients", `<p><a href="#/patient/${r.patient_id}">&larr; ${esc(r.patient_name)}</a></p><h1>Prediction result</h1>
    <p class="sub">${esc(r.patient_name)} (${esc(r.patient_code)}) &middot; ${esc(r.created_at)} &middot; recorded by ${esc(r.recorded_by)}</p>
    <div class="card result ${esc(r.risk_level)}"><div class="big">${esc(r.risk_level.toUpperCase())} RISK &mdash; ${pct(r.probability)}</div>
      <div class="bar"><div style="width:${r.probability * 100}%"></div></div>
      ${r.urgent_referral ? `<div class="alert">&#9888; Danger signs reported - refer for immediate clinical assessment.</div>` : ""}
      <p><b>Advice for the health worker:</b> ${esc(r.advice)}</p></div>
    <div class="card"><h2>Inputs used</h2><table class="kv">
      <tr><th>Age</th><td>${esc(r.age)} years</td></tr>
      <tr><th>Glucose</th><td>${esc(r.glucose_mgdl)} mg/dL (${esc(r.glucose_type)})</td></tr>
      <tr><th>Blood pressure</th><td>${esc(r.systolic_bp || "-")}/${esc(r.diastolic_bp)} mmHg</td></tr>
      <tr><th>BMI</th><td>${esc(r.bmi)}</td></tr>
      <tr><th>Family history</th><td>${r.family_history ? "Yes" : "No"}</td></tr>
      <tr><th>Symptoms</th><td>${r.symptoms.length ? r.symptoms.map(s => esc(labels[s] || s)).join(", ") : "None reported"}</td></tr></table>
      <p class="disclaimer">Model: ${esc(r.model_name)} (version ${esc(r.model_version)}). This is a risk estimate, not a diagnosis.</p>
      <button class="sec" onclick="window.print()">Print</button> <a class="btn" href="#/assess/${r.patient_id}">New assessment</a></div>`);
}

async function pageRecords() {
  layout("records", `<h1>Prediction records</h1><p class="sub">All saved assessments</p>
    <div class="card"><div class="toolbar"><div><label>Filter by risk</label><select id="risk"><option value="">All</option><option>low</option><option>medium</option><option>high</option></select></div></div>
    <div id="list"></div></div>`);
  const load = async () => { const v = document.getElementById("risk").value;
    document.getElementById("list").innerHTML = predTable((await api("/predictions?limit=300" + (v ? "&risk=" + v : ""))).predictions); };
  document.getElementById("risk").onchange = load; load();
}

async function pageReports() {
  layout("reports", `<h1>Reports</h1><p class="sub">Summary of prediction activity</p>
    <div class="card"><div class="toolbar"><div><label>From</label><input type="date" id="from"></div><div><label>To</label><input type="date" id="to"></div>
    <button id="go">Generate</button><a class="btn sec" id="csv" href="#">Download CSV</a><button class="sec" onclick="window.print()">Print</button></div><div id="repout"></div></div>`);
  const qs = () => { const f = document.getElementById("from").value, t = document.getElementById("to").value;
    return "?" + (f ? "from=" + f + "&" : "") + (t ? "to=" + t : ""); };
  const run = async () => {
    try {
      const s = await api("/reports/summary" + qs());
      document.getElementById("csv").href = "/api/reports/export.csv" + qs();
      document.getElementById("repout").innerHTML = `<div class="grid g4"><div><div class="stat">${s.total_assessments}</div><div class="stat-l">Assessments</div></div>
        <div><div class="stat">${s.patients_assessed}</div><div class="stat-l">Patients assessed</div></div>
        <div><div class="stat">${s.urgent_referrals}</div><div class="stat-l">Urgent referrals</div></div>
        <div><div class="stat">${pct(s.average_probability)}</div><div class="stat-l">Average risk probability</div></div></div>
        <h3>Risk levels</h3>${riskBars(s.by_risk)}<h3>Assessments per day</h3>
        ${s.daily.length ? `<table><tr><th>Date</th><th>Assessments</th></tr>${s.daily.map(d => `<tr><td>${esc(d.day)}</td><td>${d.count}</td></tr>`).join("")}</table>` : `<p class="muted">No data for this period.</p>`}`;
    } catch (e) { toast(e.fields ? Object.values(e.fields)[0] : e.error, true); }
  };
  document.getElementById("go").onclick = run; run();
}

async function pageModel() {
  layout("model", `<h1>Model information</h1><p class="sub">Machine-learning model used for predictions</p><div id="m" class="card">Loading...</div>`);
  try {
    const m = await api("/model/info"), r = m.metrics.results || {};
    document.getElementById("m").innerHTML = `<p><b>Active model:</b> ${esc(m.name)} &middot; version ${esc(m.version)}<br>
      <b>Inputs:</b> ${m.features.map(esc).join(", ")}<br><b>Training data:</b> ${esc(m.metrics.data_source || "unknown")}</p>
      <h3>Comparison on the held-out test set</h3><div class="scroll"><table><tr><th>Model</th><th>Accuracy</th><th>Precision</th><th>Recall</th><th>Specificity</th><th>F1</th><th>TP</th><th>TN</th><th>FP</th><th>FN</th></tr>
      ${Object.entries(r).map(([n, v]) => `<tr><td>${esc(n)}${n === m.name ? " &#10003;" : ""}</td><td>${v.accuracy}</td><td>${v.precision}</td><td>${v.recall_sensitivity}</td><td>${v.specificity}</td><td>${v.f1}</td>
      <td>${v.confusion_matrix.TP}</td><td>${v.confusion_matrix.TN}</td><td>${v.confusion_matrix.FP}</td><td>${v.confusion_matrix.FN}</td></tr>`).join("")}</table></div>`;
  } catch (e) { document.getElementById("m").innerHTML = `<div class="alert">${esc(e.error)}</div>`; }
}

async function pageUsers() {
  const rows = (await api("/users")).users;
  layout("users", `<h1>User accounts</h1><p class="sub">Administrators manage who can use the system</p>
    <div class="card"><h2>Add user</h2><form id="uf"><div class="grid g4">
      <div class="field"><label>Username</label><input name="username"></div><div class="field"><label>Full name</label><input name="full_name"></div>
      <div class="field"><label>Password</label><input name="password" type="password"></div>
      <div class="field"><label>Role</label><select name="role"><option value="health_worker">Health worker</option><option value="admin">Administrator</option></select></div></div>
      <button>Create user</button></form></div>
    <div class="card"><table class="rt"><tr class="hd"><th>Username</th><th>Name</th><th>Role</th><th>Status</th><th></th></tr>${rows.map(u => `<tr><td data-label="Username">${esc(u.username)}</td><td data-label="Name">${esc(u.full_name)}</td>
      <td data-label="Role">${esc(u.role)}</td><td data-label="Status">${u.is_active ? "Active" : "Disabled"}</td><td>
      <button class="sm sec" data-act="toggle" data-id="${u.id}" data-active="${u.is_active ? 1 : 0}">${u.is_active ? "Disable" : "Enable"}</button>
      <button class="sm sec" data-act="reset" data-id="${u.id}">Reset password</button></td></tr>`).join("")}</table></div>`);
  document.getElementById("uf").onsubmit = async e => { e.preventDefault();
    try { await api("/users", {method: "POST", body: formData(e.target)}); toast("User created."); pageUsers(); }
    catch (err) { showFieldErrors(e.target, err.fields); toast(err.error, true); } };
  document.querySelectorAll("button[data-act]").forEach(b => b.onclick = async () => {
    try {
      if (b.dataset.act === "toggle") await api("/users/" + b.dataset.id, {method: "PATCH", body: {is_active: b.dataset.active !== "1"}});
      else { const pw = prompt("New password (min 8 characters):"); if (!pw) return; await api("/users/" + b.dataset.id, {method: "PATCH", body: {password: pw}}); }
      toast("Updated."); pageUsers();
    } catch (err) { toast(err.error, true); } });
}

/* ------------------------------------------------------------ router */
async function route() {
  if (!ME) return;
  const [, page, arg] = (location.hash || "#/dashboard").split("/");
  try {
    if (page === "patients") await pagePatients();
    else if (page === "patient") await pagePatient(+arg);
    else if (page === "assess") await pageAssess(+arg);
    else if (page === "result") await pageResult(+arg);
    else if (page === "records") await pageRecords();
    else if (page === "reports") await pageReports();
    else if (page === "model") await pageModel();
    else if (page === "users" && ME.role === "admin") await pageUsers();
    else await pageDashboard();
  } catch (e) { if (ME) { layout("", `<div class="alert">${esc(e.error || "Something went wrong.")}</div>`); } }
}
window.addEventListener("hashchange", route);

async function boot() {
  try { ME = (await api("/auth/me")).user; SYMPTOMS = (await api("/symptoms")).symptoms; route(); }
  catch (e) { ME = null; renderLogin(); }
}
window.addEventListener("beforeinstallprompt", e => {
  e.preventDefault(); window.__inst = e; document.querySelectorAll(".inst").forEach(b => { b.hidden = false; b.onclick = installApp; });
});
window.addEventListener("offline", () => toast("You are offline. Reconnect to the server to continue.", true));
window.addEventListener("online", () => toast("Back online."));
if ("serviceWorker" in navigator) window.addEventListener("load", () => navigator.serviceWorker.register("/sw.js").catch(() => {}));
boot();
