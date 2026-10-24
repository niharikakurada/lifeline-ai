/* Staff dashboard: periodic polling + acknowledge/resolve actions. */
(function () {
  const feedUrl = "/staff/api/feed";
  const statusEl = document.getElementById("poll-status");

  async function tick() {
    try {
      const r = await fetch(feedUrl, { credentials: "same-origin" });
      if (!r.ok) throw new Error("feed status " + r.status);
      const data = await r.json();
      renderAlerts(data.alerts || []);
      renderTokens(data.tokens || []);
      renderReassess(data.reassessments || []);
      if (statusEl) statusEl.textContent = "updated " + new Date().toLocaleTimeString();
    } catch (e) {
      if (statusEl) statusEl.textContent = "refresh failed";
    }
  }

  function renderAlerts(list) {
    const el = document.getElementById("alerts-list");
    if (!el) return;
    el.innerHTML = "";
    if (!list.length) { el.innerHTML = '<p class="muted">No open alerts.</p>'; return; }
    for (const a of list) {
      const art = document.createElement("article");
      art.className = "alert alert-" + (a.severity || "").toLowerCase();
      art.dataset.id = a.alert_id;

      const head = document.createElement("header");
      const badge = document.createElement("span");
      badge.className = "badge badge-" + (a.severity || "").toLowerCase();
      badge.textContent = a.severity;
      const strong = document.createElement("strong");
      strong.textContent = a.title || "Alert";
      const time = document.createElement("time");
      time.className = "muted small";
      time.textContent = a.created_at || "";
      head.appendChild(badge); head.appendChild(strong); head.appendChild(time);

      const p = document.createElement("p");
      p.innerHTML = '<strong>Visit:</strong> <code></code>';
      p.querySelector("code").textContent = a.visit_id;

      const actions = document.createElement("div");
      actions.className = "row-actions";
      actions.innerHTML =
        `<button class="btn btn-sm btn-outline ack-btn" data-id="${a.alert_id}">Acknowledge</button>
         <button class="btn btn-sm btn-primary resolve-btn" data-id="${a.alert_id}">Resolve…</button>`;

      art.appendChild(head); art.appendChild(p); art.appendChild(actions);
      el.appendChild(art);
    }
  }

  function renderTokens(list) {
    const el = document.getElementById("tokens-list");
    if (!el) return;
    el.innerHTML = "";
    if (!list.length) { el.innerHTML = '<li class="muted">No waiting tokens.</li>'; return; }
    for (const t of list) {
      const li = document.createElement("li");
      li.className = "token-row";
      const num = document.createElement("span");
      num.className = "token-num";
      num.textContent = t.token_number;
      const meta = document.createElement("span");
      meta.className = "muted small";
      meta.textContent = (t.queue_category || "") + (t.department ? " · " + t.department : "");
      const time = document.createElement("time");
      time.className = "muted small";
      time.textContent = t.created_at || "";
      li.appendChild(num); li.appendChild(meta); li.appendChild(time);
      el.appendChild(li);
    }
  }

  function renderReassess(list) {
    const el = document.getElementById("reassess-list");
    if (!el) return;
    el.innerHTML = "";
    if (!list.length) { el.innerHTML = '<li class="muted">No reassessment requests.</li>'; return; }
    for (const r of list) {
      const li = document.createElement("li");
      li.className = "reassess-row";
      li.dataset.id = r.reassessment_id;

      const div1 = document.createElement("div");
      const strong = document.createElement("strong");
      strong.textContent = r.patient_name || "—";
      const sev = document.createElement("span");
      sev.className = "muted small";
      sev.textContent = " · " + (r.severity || "");
      div1.appendChild(strong); div1.appendChild(sev);

      const div2 = document.createElement("div");
      div2.className = "muted small";
      div2.textContent = r.reported_change || "";

      const btn = document.createElement("button");
      btn.className = "btn btn-sm btn-outline resolve-reassess-btn";
      btn.dataset.id = r.reassessment_id;
      btn.textContent = "Mark resolved";

      li.appendChild(div1); li.appendChild(div2); li.appendChild(btn);
      el.appendChild(li);
    }
  }

  document.addEventListener("click", async (ev) => {
    const t = ev.target;
    if (!(t instanceof HTMLElement)) return;
    if (t.classList.contains("ack-btn")) {
      await fetch("/staff/alert/" + t.dataset.id + "/ack", { method: "POST" });
      tick();
    } else if (t.classList.contains("resolve-btn")) {
      const notes = prompt("Outcome / notes (optional):") || "";
      const fd = new FormData(); fd.append("notes", notes); fd.append("outcome", "resolved");
      await fetch("/staff/alert/" + t.dataset.id + "/resolve", { method: "POST", body: fd });
      tick();
    } else if (t.classList.contains("resolve-reassess-btn")) {
      await fetch("/staff/reassessment/" + t.dataset.id + "/resolve", { method: "POST" });
      tick();
    }
  });

  setInterval(tick, 5000);
  tick();
})();