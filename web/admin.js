/* The Alchemist Astro — admin dashboard (vanilla JS, no build step).
   app.js downloads this file only when an admin opens the dashboard, so other users never load it.
   It gets app.js's helpers through the object passed to AlchemistAdmin. */
window.AlchemistAdmin = (h) => {
  const { $, DEV, FEEDS_RUKK, S, T, VIEWS, api, countryName, dbLangs, esc, fmtNum, friendlyErr, haptic, netErr, openTg, post, renderErr, setTab, skeleton, sn, tg, toast } = h;

  /* ───────────── admin dashboard ───────────── */
  const ADMIN_TABS = ["overview", "users", "msg", "content", "fb", "bk", "chats"];
  function renderAdmin() {
    if (!S.session.is_admin) return setTab("chart");
    $("#view").innerHTML = `<div class="subnav">${ADMIN_TABS.map((t) => `<button data-a="${t}" aria-pressed="${S.adminTab === t}">${T("ad_" + t)}</button>`).join("")}</div><div id="admin">${skeleton(4)}</div>`;
    $("#view").querySelectorAll("[data-a]").forEach((b) => b.onclick = () => { S.adminTab = b.dataset.a; S.adUser = null; S.adBk = null; haptic(); VIEWS.admin(); });
    ({ overview: adOverview, users: () => (S.adUser ? adUserDetail(S.adUser) : adUsers()), msg: adMsg, content: adContent,
       fb: adFeedback, bk: () => (S.adBk ? adBookingThread(S.adBk) : adBookings()), chats: adChats })[S.adminTab]()
      .catch((e) => { renderErr($("#admin"), e, () => setTab("admin", "back")); });
  };

  const kpi = (n, label) => `<div class="kpi"><b class="num">${fmtNum(n)}</b><small>${label}</small></div>`;
  function listBars(rows, key, labelFn) {
    const max = Math.max(1, ...rows.map((r) => r.n));
    return rows.length ? `<div class="bars">${rows.map((r) => `<div class="bar"><span>${esc(labelFn ? labelFn(r[key]) : r[key])}</span><i style="--v:${(r.n / max) * 100}%"></i><b class="num">${r.n}</b></div>`).join("")}</div>`
      : `<p class="muted small">${T("no_items")}</p>`;
  }
  function seriesChart(series) {
    const W = 320, H = 122, max = Math.max(1, ...series.map((d) => d.users)), bw = W / series.length;
    const rects = series.map((d, i) => { const h = (d.users / max) * (H - 38);
      return `<rect x="${i * bw + 3}" y="${H - 18 - h}" width="${bw - 6}" height="${Math.max(h, 1.5)}" rx="3"><title>${d.day}: ${d.users}</title></rect>
        ${d.users ? `<text x="${i * bw + bw / 2}" y="${H - 22 - h}" text-anchor="middle" class="v">${d.users}</text>` : ""}`; }).join("");
    const labels = [0, series.length - 1].map((i) => `<text x="${i * bw + bw / 2}" y="${H - 3}" text-anchor="middle">${series[i].day.slice(5)}</text>`).join("");
    return `<svg viewBox="0 0 ${W} ${H}" class="spark" role="img" aria-label="${T("k_newusers")}">${rects}<g class="axis">${labels}</g></svg>`;
  }

  function adFlagsCard(f) {
    const who = (r) => `${esc(r.first_name || "")}${r.username ? " @" + esc(r.username) : ""} <span class="muted num">${r.user_id}</span>`;
    const flags = f.flags.length ? `<ul class="flags">${f.flags.map((r) => `<li>${who(r)}<br><small class="muted">${esc(r.reason)} · ${esc(r.detail || "")}${r.active ? ` · ${T("ad_until")} ${esc(r.paused_until.slice(0, 16).replace("T", " "))}` : ""}</small>
      ${r.active ? `<button class="btn small ghost" data-unpause="${r.user_id}">${T("ad_unpause")}</button>` : ""}</li>`).join("")}</ul>` : `<p class="muted small">${T("no_items")}</p>`;
    const fast = f.fast.length ? `<h4>${T("k_adfast")}</h4><ul class="flags">${f.fast.map((r) => `<li>${who(r)} <small class="muted num">${r.n} · ${r.avg_secs}s</small></li>`).join("")}</ul>` : "";
    return `<section class="card" id="adflags"><h3>${T("k_adflags")}</h3>${flags}${fast}</section>`;
  }

  function funnelCard(f) {
    if (!f) return "";
    const place = (k) => (T("fn_places") || {})[k] || k || "—";
    const src = f.sources.length ? `<table class="tbl"><thead><tr><th></th><th>${T("fn_users")}</th><th>${T("fn_saw")}</th><th>${T("fn_paid")}</th></tr></thead><tbody>
      ${f.sources.map((r) => `<tr><td>${esc(r.src)}</td><td class="num">${r.users}</td><td class="num">${r.saw}</td><td class="num">${r.paid}</td></tr>`).join("")}</tbody></table>` : "";
    return `<section class="card"><h3>${T("fn_h").replace("{d}", f.days)}</h3>
      <div class="kpis three">${kpi(f.saw, T("fn_saw"))}${kpi(f.opened, T("fn_opened"))}${kpi(f.paid, T("fn_paid"))}</div>
      <p class="muted small">${T("fn_line").replace("{s}", fmtNum(f.stars)).replace("{t}", fmtNum(f.trials)).replace("{o}", fmtNum(f.offers)).replace("{m}", fmtNum(f.manual_asks))}</p>
      <h4>${T("fn_where")}</h4>${listBars(f.places.map((r) => ({ place: r.place, n: r.n })), "place", place)}
      <h4>${T("fn_src")}</h4>${src}</section>`;
  }

  /* the daily card: opened, shared, and who came through one (app/card.py totals) */
  function cardsCard(c) {
    if (!c) return "";
    const h = c.how || {}, n = (k) => fmtNum(h[k] || 0);
    return `<section class="card"><h3>${T("k_card_h")}</h3><div class="kpis">${kpi(c.views, T("k_card_v"))}${kpi(c.shares, T("k_card_s"))}${kpi(c.joined, T("k_card_j"))}${kpi(c.subscribed, T("k_card_d"))}</div>
      <p class="muted small">${T("k_card_how").replace("{story}", n("story")).replace("{chat}", fmtNum((h.chat || 0) + (h.inline || 0))).replace("{save}", n("save"))}</p></section>`;
  }

  async function adOverview() {
    const [o, f] = await Promise.all([api("/api/admin/overview"), api("/api/admin/ad_flags").catch(() => ({ flags: [], fast: [] }))]);
    const adRows = {}; o.ads.forEach((r) => { (adRows[r.provider] = adRows[r.provider] || {})[r.status] = r.n; });
    const sts = ["completed", "nofill", "skipped"];
    const adTable = Object.keys(adRows).length ? `<table class="tbl"><thead><tr><th></th>${sts.map((s) => `<th>${T("st")[s]}</th>`).join("")}</tr></thead><tbody>
      ${Object.entries(adRows).map(([p, v]) => `<tr><td>${esc(p === "none" ? "—" : p)}</td>${sts.map((s) => `<td class="num">${v[s] || 0}</td>`).join("")}</tr>`).join("")}</tbody></table>`
      : `<p class="muted small">${T("no_items")}</p>`;
    $("#admin").innerHTML = `<div class="kpis">${kpi(o.users, T("k_users"))}${kpi(o.new_today, T("k_new"))}${kpi(o.active7, T("k_active"))}
      ${kpi(o.daily_subs, T("k_daily"))}${kpi(o.chats, T("k_chats"))}${kpi(o.charts, T("k_charts"))}${kpi(o.synastry, T("k_syn"))}
      ${kpi(o.premium, T("k_prem"))}${kpi(o.stars, "⭐ " + T("k_stars"))}${kpi(o.blocked, T("k_blocked"))}
      ${kpi(o.founders, "🌟 " + T("k_founders"))}${kpi(o.invited, T("k_inv"))}${kpi(o.invited_active, T("k_inv_act"))}${kpi(o.reports, T("k_reports"))}${kpi(o.syn_reports, T("k_syn_reports"))}${kpi(o.donations ? o.donations.stars : 0, "💚 " + T("k_don").replace("{n}", o.donations ? o.donations.n : 0))}</div>
      ${cardsCard(o.cards)}
      ${funnelCard(o.funnel)}
      <section class="card"><h3>${T("k_newusers")} · ${T("k_series")}</h3>${seriesChart(o.series)}</section>
      <section class="card"><h3>${T("k_ads")}</h3><p class="muted small">${T("k_req")}: <span class="num">${o.ads_requested}</span></p>${adTable}</section>
      ${adFlagsCard(f)}
      <section class="card"><h3>${T("k_res")}</h3><p class="muted small">${T("k_res_note").replace("{a}", fmtNum(o.residence_answered || 0)).replace("{s}", fmtNum(o.residence_skipped || 0))}</p>${listBars(o.residence || [], "country", countryName)}</section>
      <section class="card"><h3>${T("k_geo")}</h3><p class="muted small">${T("geo_note")}</p>${listBars(o.countries, "country", countryName)}</section>
      <section class="card two"><div><h3>${T("k_lang")}</h3>${listBars(o.langs, "lang")}</div><div><h3>${T("k_src")}</h3>${listBars(o.sources, "src")}</div></section>
      <section class="card"><h3>${T("k_tz")}</h3>${listBars(o.timezones, "tz")}</section>`;
    document.querySelectorAll("#adflags [data-unpause]").forEach((b) => { b.onclick = async () => {
      b.disabled = true;
      try { await post("/api/admin/ad_flags/clear", { user_id: +b.dataset.unpause }); b.remove(); }
      catch (e) { toast(friendlyErr(e)); b.disabled = false; }
    }; });
  }

  async function adUsers(q = S.adQ || "") {
    S.adQ = q; const filt = S.adFilter || "all", sort = S.adSort || "seen";
    const [rows, counts] = await Promise.all([
      api(`/api/admin/users?q=${encodeURIComponent(q)}&filter=${filt}&sort=${sort}`),
      api("/api/admin/users/counts").catch(() => ({}))]);
    const a = $("#admin"); if (!a) return;
    const daysLeft = (iso) => Math.max(0, Math.ceil((new Date(iso) - Date.now()) / 864e5));
    a.innerHTML = `<input id="uq" placeholder="${T("search_user")}" value="${esc(q)}">
      <div class="seg mt8" id="ufilt" role="group" aria-label="${T("uf_label")}">${["all", "premium", "free", "expiring"].map((k) =>
        `<button data-v="${k}" aria-pressed="${filt === k}">${T("uf_" + k)}${counts[k] != null ? ` <span class="num">${fmtNum(counts[k])}</span>` : ""}</button>`).join("")}</div>
      ${filt === "expiring" ? `<p class="muted small mt8">${T("uf_expiring_note")}</p>` : `<label class="small mt8" for="usort">${T("us_label")}</label>
      <select id="usort" class="w-auto">${["seen", "joined_new", "joined_old", "active"].map((k) => `<option value="${k}" ${sort === k ? "selected" : ""}>${T("us_" + k)}</option>`).join("")}</select>`}
      <div class="list mt8">${rows.map((u) => `<div class="card user" data-uid="${u.id}">
        <div class="row between"><div><b>${esc(u.first_name || "—")}</b> ${u.username ? `<span class="muted" dir="ltr">@${esc(u.username)}</span>` : ""}
          <div class="muted small num">${u.id} · ${u.lang}${u.country ? ` · ${esc(countryName(u.country))}` : ""}${u.blocked ? " · ⛔" : ""}</div>
          <div class="muted small">${T("u_joined")} <span class="num">${u.created_at.slice(0, 10)}</span> · ${T("u_seen")} <span class="num">${u.last_seen.slice(0, 10)}</span></div>
          ${u.secs30 ? `<div class="muted small">${T("u_time30").replace("{t}", fmtDur(u.secs30))}</div>` : ""}</div>
          ${u.premium_until ? `<span class="pill gold">✨ ${T("premium_until")} <span class="num">${u.premium_until.slice(0, 10)}</span>${daysLeft(u.premium_until) <= 7 ? ` · <span class="num">${daysLeft(u.premium_until)}</span> ${T("days")}` : ""}</span>` : ""}</div>
        <div class="row"><select data-days class="w-auto"><option value="t7">7 ${T("days")} · ${T("trial_opt")}</option><option value="t10">10 ${T("days")} · ${T("trial_opt")}</option><option value="30" selected>30 ${T("days")}</option><option value="90">90 ${T("days")}</option><option value="180">180 ${T("days")}</option><option value="365">365 ${T("days")}</option></select>
          <button class="btn small" data-grant>${T("upgrade")}</button>
          ${u.premium_until ? `<button class="btn small ghost" data-revoke>${T("revoke")}</button>` : ""}
          <button class="btn small ghost" data-msg>${T("message_user")}</button>
          <button class="btn small ghost" data-file>${T("u_details")}</button></div>
        <input data-note placeholder="${T("note")}" class="mt8"></div>`).join("") || `<p class="muted">${T("no_items")}</p>`}</div>
      ${rows.length >= 100 ? `<p class="muted small">${T("u_first100")}</p>` : ""}`;
    $("#ufilt").onclick = (e) => { const b = e.target.closest("button"); if (!b) return; haptic(); S.adFilter = b.dataset.v; adUsers($("#uq").value); };
    const us = $("#usort"); if (us) us.onchange = () => { S.adSort = us.value; adUsers($("#uq").value); };
    let t; $("#uq").oninput = (e) => { clearTimeout(t); t = setTimeout(() => adUsers(e.target.value).then(() => { const i = $("#uq"); if (i) { i.focus(); i.setSelectionRange(i.value.length, i.value.length); } }), 350); };
    a.querySelectorAll("[data-uid]").forEach((card) => {
      const uid = +card.dataset.uid;
      card.querySelector("[data-grant]").onclick = async () => {
        const dv = card.querySelector("[data-days]").value, trial = dv.startsWith("t");
        try { await post("/api/admin/grant", { user_id: uid, days: +(trial ? dv.slice(1) : dv), trial, note: card.querySelector("[data-note]").value }); toast(T(trial ? "trial_given" : "granted")); adUsers($("#uq").value); }
        catch (e) { toast(friendlyErr(e)); }
      };
      const rv = card.querySelector("[data-revoke]");
      if (rv) rv.onclick = async () => { await post("/api/admin/revoke", { user_id: uid }); toast(T("revoked")); adUsers($("#uq").value); };
      card.querySelector("[data-msg]").onclick = () => { S.adminTab = "msg"; S.msgTo = uid; VIEWS.admin(); };
      card.querySelector("[data-file]").onclick = () => { haptic(); openUserFile(uid); };
    });
  }

  async function adMsg() {
    const segs = T("segs");
    $("#admin").innerHTML = `<div class="card form"><label for="mt">${T("msg_to")}</label>
      <select id="mt"><option value="user" ${S.msgTo ? "selected" : ""}>${T("msg_one")}</option>${Object.entries(segs).map(([k, v]) => `<option value="${k}">${v}</option>`).join("")}</select>
      <input id="mu" class="mt8" inputmode="numeric" dir="ltr" placeholder="user id" value="${S.msgTo || ""}">
      <label for="mx">${T("msg_text")}</label><textarea id="mx" maxlength="4000"></textarea>
      <button class="btn block" id="ms">${T("msg_send")}</button></div>`;
    const mt = $("#mt"), mu = $("#mu"); mu.hidden = mt.value !== "user";
    mt.onchange = () => { mu.hidden = mt.value !== "user"; };
    const ms = $("#ms");
    ms.onclick = async () => {
      const text = $("#mx").value.trim(); if (!text) return;
      const body = mt.value === "user" ? { text, user_id: +mu.value } : { text, segment: mt.value };
      if (mt.value !== "user" && ms.dataset.armed !== "1") {
        ms.dataset.armed = "1"; ms.textContent = T("confirm_send").replace("{n}", segs[mt.value]);
        setTimeout(() => { ms.dataset.armed = ""; ms.textContent = T("msg_send"); }, 4000); return;
      }
      ms.dataset.armed = ""; ms.disabled = true;
      try { const r = await post("/api/admin/message", body); toast(T("msg_queued").replace("{n}", r.queued)); $("#mx").value = ""; S.msgTo = null; }
      catch (e) { toast(friendlyErr(e)); }
      ms.disabled = false; ms.textContent = T("msg_send");
    };
  }

  async function adContent() {
    const c = await api("/api/admin/content");
    const ip = await api("/api/admin/interp").catch(() => ({ entries: 0 }));
    const rs = await api("/api/admin/resellers").catch(() => ({ items: [], default: [] }));
    $("#admin").innerHTML = `<section class="card form"><h3>${T("interp_h")}</h3>
      <p class="${ip.entries ? "" : "warn"}"><b class="num">${ip.entries}</b> ${T("interp_n")}${ip.version ? ` · <span class="num">v${esc(ip.version)}</span>` : ""}${dbLangs(ip)}</p>
      <p class="${ip.compat && ip.compat.entries ? "" : "warn"}">${T("compat_db")}: <b class="num">${(ip.compat || {}).entries || 0}</b> ${T("interp_n")}${ip.compat && ip.compat.version ? ` · <span class="num">v${esc(ip.compat.version)}</span>` : ""}${dbLangs(ip.compat)}</p>
      <p class="${ip.acg && ip.acg.entries ? "" : "warn"}">${T("acg_db")}: <b class="num">${(ip.acg || {}).entries || 0}</b> ${T("interp_n")}${ip.acg && ip.acg.version ? ` · <span class="num">v${esc(ip.acg.version)}</span>` : ""}${dbLangs(ip.acg)}</p>
      <label class="switch mt8"><input type="checkbox" id="acgon" ${ip.acg_on ? "checked" : ""}> ${T("acg_on")}</label>
      <p class="${ip.timing && ip.timing.entries ? "" : "warn"}">${T("timing_db")}: <b class="num">${(ip.timing || {}).entries || 0}</b> ${T("interp_n")}${ip.timing && ip.timing.version ? ` · <span class="num">v${esc(ip.timing.version)}</span>` : ""}${dbLangs(ip.timing)}</p>
      <label class="switch mt8"><input type="checkbox" id="trson" ${ip.transits_on ? "checked" : ""}> ${T("transits_on")}</label>
      <button class="btn ghost mt8" id="trtest" ${ip.timing && ip.timing.entries ? "" : "disabled"}>${T("transits_test")}</button>
      <label for="ipf">${T("interp_up")}</label><input id="ipf" type="file" accept=".sqlite,.db,.json,.gz,.bin">
      <button class="btn mt8" id="ipu">${T("save")}</button></section>
      <p class="warn ${c.has_today ? "ok" : ""}">${c.has_today ? "✅ " + T("today_ok") : "⚠️ " + T("today_missing")}</p>
      <div class="card form"><label for="du">${T("daily_url")}</label><input id="du" dir="ltr" value="${esc(c.daily_url)}">
      <label for="wu">${T("weekly_url")}</label><input id="wu" dir="ltr" value="${esc(c.weekly_url)}">
      <label for="due">${T("daily_url_en")}</label><input id="due" dir="ltr" value="${esc(c.daily_url_en || "")}">
      <label for="wue">${T("weekly_url_en")}</label><input id="wue" dir="ltr" value="${esc(c.weekly_url_en || "")}">
      <details class="mt8"${FEEDS_RUKK.some((k) => c[k]) ? " open" : ""}><summary>${T("feeds_rukk_h")}</summary><p class="muted small">${T("feeds_rukk_sub")}</p>
      ${FEEDS_RUKK.map((k) => `<label for="f_${k}">${T(k)}</label><input id="f_${k}" dir="ltr" value="${esc(c[k] || "")}">`).join("")}</details>
      <label for="pr">${T("price")}</label><input id="pr" type="number" min="1" max="10000" value="${c.premium_stars}">
      <label for="spr">${T("syn_price")}</label><input id="spr" type="number" min="1" max="10000" value="${c.syn_report_stars}">
      <div class="row mt8"><button class="btn" id="cs">${T("save")}</button><button class="btn ghost" id="cf2">${T("fetch_now")}</button></div></div>
      <section class="card form"><h3>${T("gift_h")}</h3><p class="muted small">${T("gift_sub")}</p>
      <input id="gfu" dir="ltr" placeholder="https://t.me/…" value="${esc(c.gift_url || "")}">
      <div class="row mt8"><button class="btn" id="gfs">${T("save")}</button></div>
      <label class="switch mt8"><input type="checkbox" id="dnon" ${c.donate_nudge ? "checked" : ""}> ${T("dn_on")}</label>
      <p class="muted small">${T("dn_sub")}</p>
      <label class="switch mt8"><input type="checkbox" id="hnon" ${c.daily_nudge ? "checked" : ""}> ${T("hn_on")}</label>
      <p class="muted small">${T("hn_sub")}</p></section>
      <section class="card form"><h3>${T("rs_h")}</h3><p class="muted small">${T("rs_sub")}</p>
      <textarea id="rsj" dir="ltr" rows="10" spellcheck="false">${esc(JSON.stringify(rs.items, null, 1))}</textarea>
      <div class="row mt8"><button class="btn" id="rss">${T("save")}</button><button class="btn ghost" id="rsd">${T("rs_reset")}</button></div></section>
      <section class="card"><h3>${T("bk_h")}</h3><p class="muted small">${T("bk_sub")}</p><button class="btn ghost" id="bkn">${T("bk_now")}</button>
      <p class="muted small mt8">${T("bk_db_sub")}</p><button class="btn ghost" id="bkdb">${T("bk_db_now")}</button></section>
      <section class="card"><h3>${T("fetched_days")}</h3>${c.days.length ? `<ul class="plain">${c.days.map((d) => `<li class="num">${d.day} <small class="muted">· ${d.fetched_at.slice(0, 16).replace("T", " ")}</small></li>`).join("")}</ul>` : `<p class="muted small">${T("no_items")}</p>`}</section>`;
    $("#cs").onclick = async () => {
      try { await post("/api/admin/settings", { daily_url: $("#du").value, weekly_url: $("#wu").value, daily_url_en: $("#due").value, weekly_url_en: $("#wue").value, ...Object.fromEntries(FEEDS_RUKK.map((k) => [k, $("#f_" + k).value.trim()])), premium_stars: +$("#pr").value, syn_report_stars: +$("#spr").value }); toast(T("saved")); }
      catch (e) { toast(friendlyErr(e)); }
    };
    $("#gfs").onclick = async () => {
      try { const r = await post("/api/admin/settings", { gift_url: $("#gfu").value }); if (r.gift_url !== undefined) $("#gfu").value = r.gift_url; toast(T("saved")); }
      catch (e) { toast(e.message === "gift_url" ? T("gift_bad") : friendlyErr(e)); }
    };
    $("#dnon").onchange = async (e) => {
      try { await post("/api/admin/settings", { donate_nudge: e.target.checked }); toast(T("saved")); }
      catch (err) { e.target.checked = !e.target.checked; toast(friendlyErr(err)); }
    };
    $("#hnon").onchange = async (e) => {
      try { await post("/api/admin/settings", { daily_nudge: e.target.checked }); toast(T("saved")); }
      catch (err) { e.target.checked = !e.target.checked; toast(friendlyErr(err)); }
    };
    $("#ipu").onclick = async () => {
      const f = $("#ipf").files[0]; if (!f) return;
      const b = $("#ipu"); b.disabled = true; b.innerHTML = `<span class="spinner"></span>`;
      const fd = new FormData(); fd.append("file", f, f.name);
      const headers = {}; if (DEV) headers.Authorization = "dev " + DEV; else if (tg && tg.initData) headers.Authorization = "tma " + tg.initData;
      try {
        const r = await fetch("/api/admin/interp/upload", { method: "POST", body: fd, headers });
        const d = await r.json(); if (!r.ok) throw new Error(d.detail || r.status);
        toast(T("interp_ok").replace("{n}", d.imported) + (d.kind === "compat" ? " · " + T("compat_db") : d.kind === "acg" ? " · " + T("acg_db") : d.kind === "timing" ? " · " + T("timing_db") : "")); adContent();
      } catch (e) { toast(friendlyErr(e)); b.disabled = false; b.textContent = T("save"); }
    };
    $("#acgon").onchange = async (e) => {
      const on = e.target.checked;
      try { await post("/api/admin/places/public", { on }); toast(T("saved")); }
      catch (err) { e.target.checked = !on; toast(friendlyErr(err)); }
    };
    $("#trson").onchange = async (e) => {
      const on = e.target.checked;
      try { await post("/api/admin/transits/public", { on }); toast(T("saved")); }
      catch (err) { e.target.checked = !on; toast(friendlyErr(err)); }
    };
    $("#trtest").onclick = async () => {
      const b = $("#trtest"); b.disabled = true; b.innerHTML = `<span class="spinner"></span>`;
      try { const r = await post("/api/admin/transits/test"); toast(T("transits_sent").replace("{n}", r.items)); } catch (e) { toast(friendlyErr(e)); }
      b.disabled = false; b.textContent = T("transits_test");
    };
    $("#rss").onclick = async () => {
      try { const r = await post("/api/admin/resellers", { items: JSON.parse($("#rsj").value) }); $("#rsj").value = JSON.stringify(r.items, null, 1); toast(T("saved")); }
      catch (e) { toast(friendlyErr(e)); }
    };
    $("#rsd").onclick = () => { $("#rsj").value = JSON.stringify(rs.default, null, 1); };
    $("#bkn").onclick = async () => {
      const b = $("#bkn"); b.disabled = true;
      try { const r = await api("/api/admin/backup", { method: "POST", body: "{}", timeout: 180000 }); toast(T("bk_ok").replace("{n}", r.counts.users)); } catch (e) { toast(friendlyErr(e)); }
      b.disabled = false;
    };
    $("#bkdb").onclick = async () => {
      const b = $("#bkdb"); b.disabled = true;
      try { const r = await api("/api/admin/backup/content", { method: "POST", body: "{}", timeout: 180000 }); toast(T("bk_db_ok").replace("{n}", Object.keys(r.sent).length)); } catch (e) { toast(friendlyErr(e)); }
      b.disabled = false;
    };
    $("#cf2").onclick = async () => { const r = await post("/api/admin/fetch"); toast(Object.keys(r).filter((k) => r[k] != "no url").map((k) => `${k}: ${r[k].split(":")[0]}`).join(" · ")); adContent(); };
  }

  /* A yes/no question before anything is deleted (Telegram's own dialog inside the app). */
  function ask(text) {
    return new Promise((res) => {
      try { if (tg && tg.showConfirm && tg.isVersionAtLeast && tg.isVersionAtLeast("6.2")) return tg.showConfirm(text, (ok) => res(!!ok)); } catch (e) {}
      res(window.confirm(text));
    });
  }
  function fmtDur(secs) {
    const m = Math.round((secs || 0) / 60), h = Math.floor(m / 60);
    return h ? T("dur_h").replace("{h}", h).replace("{m}", m % 60) : T("dur_m").replace("{m}", Math.max(m, secs ? 1 : 0));
  }
  const shortTime = (iso) => (iso || "").slice(0, 16).replace("T", " ");
  function openUserFile(uid) { S.adminTab = "users"; S.adUser = uid; S.adBk = null; VIEWS.admin(); }

  async function adFeedback() {
    const show = S.fbShow || "all";
    const r = await api(`/api/admin/feedback?show=${show}`);
    const a = $("#admin"); if (!a) return;
    const c = r.counts || {};
    a.innerHTML = `<div class="seg" id="fbshow">${["all", "open", "replied"].map((k) =>
        `<button data-v="${k}" aria-pressed="${show === k}">${T("fb_" + k)} <span class="num">${fmtNum(c[k])}</span></button>`).join("")}</div>
      ${c.replied ? `<button class="btn small ghost danger mt8" id="fbdelall">${T("fb_del_all").replace("{n}", fmtNum(c.replied))}</button>` : ""}
      <div class="list">${r.items.map((f) => `<div class="card" data-fid="${f.id}"><div class="row between"><b>${esc(f.first_name || "—")} ${f.username ? `<span class="muted" dir="ltr">@${esc(f.username)}</span>` : ""}</b>
      <small class="muted num">${shortTime(f.created_at)}</small></div><p class="pre">${esc(f.text)}</p>
      ${f.replied_at ? `<p class="small"><span class="pill">${T("fb_replied_badge")} · <span class="num">${shortTime(f.replied_at)}</span></span></p>
        ${f.reply ? `<p class="small muted pre">${T("fb_your_reply")}: ${esc(f.reply)}</p>` : ""}`
        : `<textarea data-rtext maxlength="3500" placeholder="${T("fb_reply_ph")}"></textarea>`}
      <div class="row wrap mt8">
        ${f.replied_at ? "" : `<button class="btn small" data-rsend>${T("fb_send")}</button>`}
        <button class="btn small ghost" data-mark="${f.replied_at ? 0 : 1}">${T(f.replied_at ? "fb_unmark" : "fb_mark")}</button>
        ${f.user_id ? `<button class="btn small ghost" data-file="${f.user_id}">${T("u_details")}</button>` : ""}
        <button class="btn small ghost danger" data-del>${T("fb_delete")}</button></div></div>`).join("") || `<p class="muted">${T("no_items")}</p>`}</div>`;
    $("#fbshow").onclick = (e) => { const b = e.target.closest("button"); if (!b) return; haptic(); S.fbShow = b.dataset.v; adFeedback(); };
    const all = $("#fbdelall");
    if (all) all.onclick = async () => {
      if (!(await ask(T("fb_del_all_confirm").replace("{n}", c.replied)))) return;
      try { const x = await post("/api/admin/feedback/delete_replied"); toast(T("deleted_n").replace("{n}", x.deleted)); adFeedback(); } catch (e) { toast(friendlyErr(e)); }
    };
    a.querySelectorAll("[data-fid]").forEach((card) => {
      const id = card.dataset.fid;
      const send = card.querySelector("[data-rsend]");
      if (send) send.onclick = async () => {
        const text = card.querySelector("[data-rtext]").value.trim(); if (!text) return;
        send.disabled = true;
        try { await post(`/api/admin/feedback/${id}/reply`, { text }); toast(T("fb_sent")); haptic("medium"); adFeedback(); }
        catch (e) { toast(friendlyErr(e)); send.disabled = false; }
      };
      card.querySelector("[data-mark]").onclick = async (e) => {
        try { await post(`/api/admin/feedback/${id}/replied`, { on: e.target.dataset.mark === "1" }); adFeedback(); } catch (er) { toast(friendlyErr(er)); }
      };
      card.querySelector("[data-del]").onclick = async () => {
        if (!(await ask(T("fb_del_confirm")))) return;
        try { await api(`/api/admin/feedback/${id}`, { method: "DELETE" }); card.remove(); toast(T("deleted_n").replace("{n}", 1)); } catch (e) { toast(friendlyErr(e)); }
      };
      const fl = card.querySelector("[data-file]");
      if (fl) fl.onclick = () => openUserFile(+fl.dataset.file);
    });
  }

  /* One user's file: account, plan, daily horoscope, estimated time, features, recent actions. */
  async function adUserDetail(uid) {
    const d = await api(`/api/admin/users/${uid}`);
    const a = $("#admin"); if (!a) return;
    const u = d.user, ac = d.activity, dl = d.daily;
    const back = `<button class="btn small ghost" id="udback">← ${T("ud_back")}</button>`;
    const row = (k, v) => v === null || v === undefined || v === "" ? "" : `<div class="row between small"><span class="muted">${k}</span><span>${v}</span></div>`;
    const src = d.source || {};
    const srcTxt = esc((T("srcs") || {})[src.kind] || src.kind) + (src.title ? ` · ${esc(src.title)}` : "") + (src.by ? ` · ${esc(src.by)}` : "")
      + (src.raw ? ` <span class="muted num" dir="ltr">${esc(src.raw)}</span>` : "");
    const max = Math.max(60, ...ac.series.map((x) => x.seconds));
    const W = 320, H = 96, bw = W / ac.series.length;
    const bars = ac.series.map((x, i) => { const h = (x.seconds / max) * (H - 30);
      return `<rect x="${i * bw + 3}" y="${H - 16 - h}" width="${bw - 6}" height="${Math.max(h, x.seconds ? 2 : 0.5)}" rx="3"><title>${x.day}: ${fmtDur(x.seconds)}</title></rect>
        ${x.opens ? `<circle cx="${i * bw + bw / 2}" cy="${H - 22 - h}" r="3" class="dot"></circle>` : ""}`; }).join("");
    const axis = [0, ac.series.length - 1].map((i) => `<text x="${i * bw + bw / 2}" y="${H - 2}" text-anchor="middle">${ac.series[i].day.slice(5)}</text>`).join("");
    const pct = ac.daily_sent ? Math.round((ac.daily_opened / ac.daily_sent) * 100) : 0;
    const evName = (n) => (T("ev") || {})[n] || n;
    const cnt = Object.entries(d.counts).filter(([k, v]) => v && k !== "stars" && k !== "payments" && (T("uc") || {})[k]);
    a.innerHTML = `${back}
      <section class="card"><div class="row between"><div><h3>${esc(u.first_name || "—")} ${u.username ? `<span class="muted" dir="ltr">@${esc(u.username)}</span>` : ""}</h3>
        <div class="muted small num">${u.id}</div></div>${u.blocked ? `<span class="pill off">${T("ud_blocked")}</span>` : ""}</div>
        ${row(T("ud_joined"), `<span class="num">${shortTime(u.created_at)}</span>`)}${row(T("ud_seen"), `<span class="num">${shortTime(u.last_seen)}</span>`)}
        ${row(T("ud_source"), srcTxt)}${d.invited_by ? row(T("ud_invited_by"), esc((d.invited_by.first_name || "") + (d.invited_by.username ? " @" + d.invited_by.username : "")) + ` <span class="muted num">${d.invited_by.inviter_id}</span>`) : ""}
        ${row(T("ud_lang"), esc(u.lang))}${row(T("ud_res"), u.country ? esc(countryName(u.country)) : "")}${row(T("ud_tz"), esc(u.tz || ""))}
        ${row(T("ud_plan"), d.premium_until ? `✨ ${T("premium_until")} <span class="num">${d.premium_until.slice(0, 10)}</span>` : T("ud_free"))}
        ${d.founder ? row("🌟", T("ud_founder").replace("{n}", d.founder)) : ""}
        ${d.counts.stars ? row("⭐", T("ud_paid").replace("{s}", fmtNum(d.counts.stars)).replace("{n}", d.counts.payments)) : ""}
        ${u.report_credits ? row("📄", T("ud_credits").replace("{n}", u.report_credits)) : ""}
        ${d.main ? row(T("ud_main"), `${d.main.sun !== null && d.main.sun !== undefined ? `${T("ud_sun")}: ${esc(sn(d.main.sun))} · ` : ""}${esc([d.main.city, d.main.country ? countryName(d.main.country) : ""].filter(Boolean).join("، "))}`) : ""}
        ${d.weekly ? row(T("ud_weekly"), T(d.weekly.enabled ? "ud_on" : "ud_off")) : ""}
        <div class="row wrap mt8"><button class="btn small ghost" id="udmsg">${T("message_user")}</button></div></section>
      <section class="card"><h3>${T("ud_time")}</h3>
        ${ac.days || ac.total_seconds ? `<div class="kpis three">${kpi(ac.days, T("ud_days30"))}${kpi(ac.sessions, T("ud_sessions"))}
          <div class="kpi"><b class="num">${fmtDur(ac.days ? ac.seconds / ac.days : 0)}</b><small>${T("ud_avg")}</small></div></div>
          <p class="small">${T("ud_actions").replace("{a}", fmtNum(ac.app)).replace("{b}", fmtNum(ac.bot))} · ${T("ud_total")}: <b>${fmtDur(ac.total_seconds)}</b></p>
          <h4>${T("ud_chart14")}</h4><svg viewBox="0 0 ${W} ${H}" class="spark" role="img" aria-label="${T("ud_chart14")}">${bars}<g class="axis">${axis}</g></svg>`
          : `<p class="muted small">${T("ud_nodata")}</p>`}
        <p class="muted small">${T("ud_time_note")}${ac.since ? " " + T("ud_since").replace("{d}", ac.since) : ""}</p></section>
      <section class="card"><h3>${T("ud_daily")}</h3>
        <p class="small">${dl && dl.subscribed ? T("ud_daily_on").replace("{sign}", esc(sn(dl.sign))).replace("{time}", esc(dl.send_time)).replace("{tz}", esc(dl.tz)) : T("ud_daily_off")}</p>
        ${ac.daily_sent ? `<p class="small">${T("ud_daily_rate").replace("{s}", ac.daily_sent).replace("{o}", ac.daily_opened).replace("{p}", pct)}</p>` : ""}
        <p class="muted small">${T("ud_daily_note")}</p></section>
      ${cnt.length ? `<section class="card"><h3>${T("ud_counts")}</h3><div class="row wrap">${cnt.map(([k, v]) => `<span class="pill"><span class="num">${fmtNum(v)}</span> ${esc(T("uc")[k])}</span>`).join("")}</div></section>` : ""}
      <section class="card"><h3>${T("ud_features")}</h3>${d.features.length ? listBars(d.features.map((f) => ({ name: evName(f.name), n: f.n })), "name") : `<p class="muted small">${T("no_items")}</p>`}</section>
      <section class="card"><h3>${T("ud_recent")}</h3>${d.recent.length ? `<ul class="flags">${d.recent.map((e) => `<li>${esc(evName(e.name))}${e.meta ? ` <small class="muted">${esc(e.meta)}</small>` : ""} <small class="muted num">${shortTime(e.at)}</small></li>`).join("")}</ul>` : `<p class="muted small">${T("no_items")}</p>`}</section>
      ${back.replace('id="udback"', 'id="udback2"')}`;
    const goBack = () => { haptic(); S.adUser = null; VIEWS.admin(); };
    $("#udback").onclick = goBack; $("#udback2").onclick = goBack;
    $("#udmsg").onclick = () => { S.adminTab = "msg"; S.msgTo = uid; S.adUser = null; VIEWS.admin(); };
  }

  /* Personal-reading requests: one row per person, their messages, a reply box, deletes. */
  async function adBookings() {
    const r = await api("/api/admin/bookings");
    const a = $("#admin"); if (!a) return;
    const kinds = T("bk_kinds") || {};
    a.innerHTML = `<section class="card form"><label class="switch"><input type="checkbox" id="bkcopy" ${r.tg_copy ? "checked" : ""}> ${T("bk_tg_copy")}</label>
        <p class="muted small">${T("bk_tg_copy_note")}</p>
        ${r.old_left ? `<p class="small">${T("bk_old").replace("{n}", fmtNum(r.old_left))}</p><p class="muted small">${T("bk_old_note")}</p>
          <button class="btn small ghost" id="bkimport">${T("bk_old_btn")}</button><p class="small" id="bkprog"></p>` : ""}</section>
      <div class="list">${r.items.map((b) => `<div class="card bk-item" data-bk="${b.user_id}" role="button" tabindex="0">
        <div class="row between"><b>${esc(b.first_name || "—")} ${b.username ? `<span class="muted" dir="ltr">@${esc(b.username)}</span>` : ""}</b>
          ${b.unread ? `<span class="pill gold">${T("bk_unread").replace("{n}", b.unread)}</span>` : ""}</div>
        ${b.topic ? `<div class="small">${esc(kinds.request || "")}: ${esc(b.topic)}</div>` : ""}
        ${b.preview ? `<div class="muted small clamp">${esc(b.preview)}</div>` : ""}
        <div class="muted small num">${shortTime(b.last_at)} · ${fmtNum(b.msgs)} · ${T(b.open ? "bk_open_chat" : "bk_closed")}</div></div>`).join("") || `<p class="muted">${T("no_items")}</p>`}</div>`;
    $("#bkcopy").onchange = async (e) => {
      try { await post("/api/admin/bookings/settings", { tg_copy: e.target.checked }); toast(T("saved")); } catch (er) { toast(friendlyErr(er)); e.target.checked = !e.target.checked; }
    };
    const imp = $("#bkimport");
    if (imp) imp.onclick = async () => {
      imp.disabled = true;
      try {
        let st = await post("/api/admin/bookings/import_old");
        const prog = $("#bkprog");
        while (st && st.running) {
          if (prog) prog.textContent = T("bk_old_progress").replace("{d}", st.done || 0).replace("{t}", st.total || 0);
          await new Promise((res) => setTimeout(res, 3000));
          if (S.adminTab !== "bk" || S.adBk) return;
          st = await api("/api/admin/bookings/import_old");
        }
        toast(T("bk_old_done").replace("{a}", (st && st.added) || 0).replace("{m}", (st && st.missing) || 0));
        if (S.adminTab === "bk" && !S.adBk) adBookings();
      } catch (e) { toast(friendlyErr(e)); imp.disabled = false; }
    };
    a.querySelectorAll("[data-bk]").forEach((el) => {
      const open = () => { haptic(); S.adBk = +el.dataset.bk; VIEWS.admin(); };
      el.onclick = open; el.onkeydown = (e) => { if (e.key === "Enter") open(); };
    });
  }

  const _blobs = [];
  async function fileUrl(id) {
    const headers = {};
    if (DEV) headers.Authorization = "dev " + DEV; else if (tg && tg.initData) headers.Authorization = "tma " + tg.initData;
    const r = await fetch(`/api/admin/bookings/file/${id}`, { headers });
    if (!r.ok) { let d = ""; try { d = (await r.json()).detail; } catch (e) {} throw netErr("http", r.status, d); }
    const u = URL.createObjectURL(await r.blob()); _blobs.push(u); return u;
  }

  async function adBookingThread(uid) {
    while (_blobs.length) URL.revokeObjectURL(_blobs.pop());
    const t = await api(`/api/admin/bookings/${uid}`);
    const a = $("#admin"); if (!a) return;
    const kinds = T("bk_kinds") || {};
    const media = (m) => m.has_file ? `<div class="row wrap mt8">${["photo", "voice", "video", "video_note", "audio", "sticker"].includes(m.kind) ? `<button class="btn small ghost" data-show="${m.id}" data-kind="${m.kind}">${T("bk_show")}</button>` : ""}
        ${m.can_copy ? `<button class="btn small ghost" data-totg="${m.id}">${T("bk_to_tg")}</button>` : ""}</div><div data-media="${m.id}"></div>`
      : (m.can_copy && m.kind !== "text" && m.kind !== "request" ? `<button class="btn small ghost mt8" data-totg="${m.id}">${T("bk_to_tg")}</button>` : "");
    a.innerHTML = `<button class="btn small ghost" id="bkback">← ${T("bk_back")}</button>
      <section class="card"><div class="row between"><h3>${esc(t.first_name || "—")} ${t.username ? `<span class="muted" dir="ltr">@${esc(t.username)}</span>` : ""}</h3>
        <span class="muted small num">${t.user_id}</span></div>
        ${t.topic ? `<p class="small">${esc(kinds.request || "")}: ${esc(t.topic)}</p>` : ""}
        <div class="row wrap"><button class="btn small ghost" id="bkfile">${T("u_details")}</button>
          ${t.username ? `<button class="btn small ghost" id="bkopen">@${esc(t.username)}</button>` : ""}
          <button class="btn small ghost danger" id="bkdel">${T("bk_del_thread")}</button></div></section>
      <div class="bk-thread">${t.messages.map((m) => `<div class="bubble ${m.dir === "out" ? "out" : "in"}${m.kind === "request" ? " req" : ""}" data-mid="${m.id}">
        <div class="row between"><small class="muted">${m.dir === "out" ? T("bk_you") : esc(t.first_name || "")}${kinds[m.kind] ? " · " + esc(kinds[m.kind]) : ""}</small>
          <button class="x" data-mdel="${m.id}" aria-label="${T("fb_delete")}">✕</button></div>
        ${m.body ? `<p class="pre">${esc(m.body)}</p>` : ""}${m.file_name ? `<p class="small muted" dir="auto">${esc(m.file_name)}</p>` : ""}
        ${media(m)}<small class="muted num">${shortTime(m.created_at)}</small></div>`).join("") || `<p class="muted">${T("bk_none_msgs")}</p>`}</div>
      <section class="card form"><textarea id="bkreply" maxlength="4000" placeholder="${T("bk_reply_ph")}"></textarea>
        <button class="btn block" id="bksend">${T("bk_send")}</button></section>`;
    const back = () => { haptic(); S.adBk = null; VIEWS.admin(); };
    $("#bkback").onclick = back;
    $("#bkfile").onclick = () => openUserFile(uid);
    const op = $("#bkopen"); if (op) op.onclick = () => openTg(`https://t.me/${t.username}`);
    $("#bkdel").onclick = async () => {
      if (!(await ask(T("bk_del_thread_confirm").replace("{name}", t.first_name || t.user_id)))) return;
      try { await api(`/api/admin/bookings/${uid}`, { method: "DELETE" }); toast(T("deleted_n").replace("{n}", t.messages.length)); back(); } catch (e) { toast(friendlyErr(e)); }
    };
    const send = $("#bksend");
    send.onclick = async () => {
      const text = $("#bkreply").value.trim(); if (!text) return;
      send.disabled = true;
      try { await post(`/api/admin/bookings/${uid}/reply`, { text }); toast(T("bk_sent")); haptic("medium"); adBookingThread(uid); }
      catch (e) { toast(friendlyErr(e)); send.disabled = false; }
    };
    a.querySelectorAll("[data-mdel]").forEach((b) => b.onclick = async () => {
      if (!(await ask(T("bk_del_msg_confirm")))) return;
      try { await api(`/api/admin/bookings/msg/${b.dataset.mdel}`, { method: "DELETE" }); b.closest(".bubble").remove(); } catch (e) { toast(friendlyErr(e)); }
    });
    a.querySelectorAll("[data-totg]").forEach((b) => b.onclick = async () => {
      b.disabled = true;
      try { await post(`/api/admin/bookings/msg/${b.dataset.totg}/to_telegram`); toast(T("bk_to_tg_ok")); } catch (e) { toast(friendlyErr(e)); }
      b.disabled = false;
    });
    a.querySelectorAll("[data-show]").forEach((b) => b.onclick = async () => {
      b.disabled = true;
      const box = a.querySelector(`[data-media="${b.dataset.show}"]`);
      try {
        const u = await fileUrl(b.dataset.show), k = b.dataset.kind;
        box.innerHTML = k === "photo" || k === "sticker" ? `<img src="${u}" alt="" class="bk-img">`
          : k === "voice" || k === "audio" ? `<audio controls src="${u}"></audio>` : `<video controls playsinline src="${u}" class="bk-img"></video>`;
        b.remove();
      } catch (e) { toast(friendlyErr(e)); b.disabled = false; }
    });
    const th = a.querySelector(".bk-thread"); if (th && th.lastElementChild) th.lastElementChild.scrollIntoView({ block: "nearest" });
  }

  async function adChats() {
    const rows = await api("/api/admin/chats", { timeout: 60000 });
    const act = rows.filter((c) => c.active);
    const sum = (k) => act.reduce((n, c) => n + (c[k] || 0), 0);
    const n = (v) => v === null || v === undefined ? "—" : fmtNum(v);
    $("#admin").innerHTML = `<div class="kpis three">${kpi(act.length, T("ch_active"))}${kpi(sum("members"), T("ch_members"))}${kpi(sum("joined"), T("ch_joined"))}</div>
      <p class="muted small">${T("ch_note")}</p>
      <div class="list">${rows.map((c) => `<div class="card chat-card"><div class="row between"><b>${esc(c.title || c.chat_id)}</b>
      <span class="pill ${c.active ? "" : "off"}">${T("ch_kind")[c.kind] || esc(c.kind)} · ${c.active ? "✓" : "✕"}</span></div>
      <div class="chat-stats"><span><b class="num">${n(c.members)}</b><small>${T("ch_members")}</small></span>
        <span><b class="num">${n(c.joined)}</b><small>${T("ch_joined")}</small></span>
        <span><b class="num">${n(c.joined7)}</b><small>${T("ch_joined7")}</small></span></div>
      <p class="muted small num">${c.send_time} ${esc(c.tz)} · ${c.lang} · ${T("ch_last")} ${c.last_sent || "—"} · ${T("ch_since")} ${c.created_at.slice(0, 10)}</p>
      <p class="small">${T("ch_owner")}: <b>${esc(c.owner || "—")}</b> ${c.owner_username ? `<span class="muted" dir="ltr">@${esc(c.owner_username)}</span>` : ""}${c.owner_blocked ? ` <span class="pill off">${T("ch_owner_blocked")}</span>` : ""}</p>
      <div class="row wrap mt8">${c.added_by ? `<button class="btn ghost small" data-msg="${c.added_by}">${T("ch_contact")}</button>` : ""}
        ${c.owner_username ? `<button class="btn ghost small" data-open="https://t.me/${esc(c.owner_username)}">${T("ch_open_owner")}</button>` : ""}
        ${c.username ? `<button class="btn ghost small" data-open="https://t.me/${esc(c.username)}">${T("ch_open_chat")}</button>` : ""}</div></div>`).join("") || `<p class="muted">${T("no_items")}</p>`}</div>`;
    $("#admin").querySelectorAll("[data-msg]").forEach((b) => b.onclick = () => { haptic(); S.adminTab = "msg"; S.msgTo = +b.dataset.msg; VIEWS.admin(); });
    $("#admin").querySelectorAll("[data-open]").forEach((b) => b.onclick = () => { haptic(); openTg(b.dataset.open); });
  }

  return { render: renderAdmin };
};
