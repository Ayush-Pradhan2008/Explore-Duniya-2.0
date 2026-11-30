/* ==========================================================================
   Explore Duniya — app shell logic
   ========================================================================== */
(() => {
  "use strict";

  const $  = (s, r = document) => r.querySelector(s);
  const $$ = (s, r = document) => Array.from(r.querySelectorAll(s));
  const CFG = window.APP_CFG || {};
  const state = {
    authed: !!CFG.authed,
    admin: !!CFG.admin,
    name: CFG.name || "",
    email: CFG.email || "",
    pkgs: [],
    filter: "all",
    current: null,
    chatGreeted: false,
  };

  /* ------------------------------ helpers ---------------------------- */
  async function api(url, { method = "GET", body } = {}) {
    const opts = { method, headers: { "Content-Type": "application/json", "X-CSRF-Token": CFG.csrf || "" } };
    if (body !== undefined) opts.body = JSON.stringify(body);
    const res = await fetch(url, opts);
    let data = {};
    try { data = await res.json(); } catch (_) {}
    return { status: res.status, data };
  }

  const rupees = (n) => "₹" + Number(n).toLocaleString("en-IN");

  function initials(str) {
    const parts = String(str).trim().split(/\s+/).filter(Boolean);
    if (!parts.length) return "E";
    if (parts.length === 1) return parts[0].slice(0, 2).toUpperCase();
    return (parts[0][0] + parts[1][0]).toUpperCase();
  }

  const esc = (s) => String(s).replace(/[&<>"']/g, (c) =>
    ({ "&": "&", "<": "<", ">": ">", '"': "'", "'": "'" }[c]));

  /* the app UI stays object-free: strip pictographs from bot copy */
  const stripEmoji = (s) =>
    String(s)
      .replace(/[\u{1F000}-\u{1FAFF}\u{2190}-\u{21FF}\u{2300}-\u{23FF}\u{25A0}-\u{27BF}\u{2B00}-\u{2BFF}\u{FE00}-\u{FE0F}\u{200D}]/gu, "")
      .replace(/[ \t]{2,}/g, " ")
      .replace(/\n{3,}/g, "\n\n")
      .trim();

  function toast(title, msg = "", kind = "") {
    const wrap = $("#toasts");
    const el = document.createElement("div");
    el.className = "toast " + kind;
    el.innerHTML = `<i></i><div><b></b><p></p></div>`;
    el.querySelector("b").textContent = title;
    el.querySelector("p").textContent = msg;
    wrap.appendChild(el);
    setTimeout(() => { el.classList.add("out"); setTimeout(() => el.remove(), 380); }, 5200);
  }

  function err(boxId, msg) {
    const box = $(boxId);
    if (!box) return;
    if (!msg) { box.hidden = true; box.textContent = ""; return; }
    box.hidden = false; box.textContent = msg;
    box.style.animation = "none"; void box.offsetWidth; box.style.animation = "";
  }

  /* ------------------------------- theme ----------------------------- */
  const themeBtn = $("#themeBtn");
  const themeMeta = document.querySelector('meta[name="theme-color"]');
  const THEME_COLOR = { light: "#4f46e5", dark: "#15161b" };

  function applyTheme(t, animate) {
    document.documentElement.dataset.theme = t;
    try { localStorage.setItem("ed_theme", t); } catch (e) {}
    if (themeMeta) themeMeta.setAttribute("content", THEME_COLOR[t]);
    if (animate && themeBtn) {
      themeBtn.classList.remove("spin");
      void themeBtn.offsetWidth;
      themeBtn.classList.add("spin");
    }
  }
  applyTheme(document.documentElement.dataset.theme || "light", false);
  themeBtn.addEventListener("click", () => {
    applyTheme(document.documentElement.dataset.theme === "dark" ? "light" : "dark", true);
  });

  /* ------------------------------ app bar ---------------------------- */
  const appbar = $(".appbar");
  addEventListener("scroll", () => appbar.classList.toggle("stuck", scrollY > 6), { passive: true });

  /* --------------------------- navigation ---------------------------- */
  function movePill(container, selector) {
    const pill = container.querySelector(".seg-pill, .tab-pill");
    const active = container.querySelector(selector);
    if (!pill || !active) return;
    pill.style.width = active.offsetWidth + "px";
    pill.style.transform = `translateX(${active.offsetLeft - 4}px)`;
  }

  function showScreen(name) {
    $$(".screen").forEach((s) => s.classList.toggle("on", s.id === "s-" + name));
    $$(".tab").forEach((t) => t.classList.toggle("on", t.dataset.screen === name));
    movePill($("#tabbar"), ".tab.on");
    const scroller = $(".screens");
    if (scroller) scroller.scrollTop = 0;
    window.scrollTo({ top: 0, behavior: "smooth" });
    if (name === "trips") loadTrips();
    if (name === "me") renderAccount();
    if (name === "chat") greetChat();
  }

  $$(".tab").forEach((t) => t.addEventListener("click", () => showScreen(t.dataset.screen)));

  /* segmented controls */
  function wireSegmented(box, onPick) {
    if (!box) return;
    const segs = $$(".seg", box);
    segs.forEach((s) => s.addEventListener("click", () => {
      segs.forEach((x) => x.classList.remove("on"));
      s.classList.add("on");
      movePill(box, ".seg.on");
      onPick(s);
    }));
    requestAnimationFrame(() => movePill(box, ".seg.on"));
  }

  wireSegmented($("#segmented"), (s) => { state.filter = s.dataset.filter; renderPackages(); });

  wireSegmented($("#authSeg"), (s) => {
    const login = s.dataset.auth === "login";
    $("#loginForm").hidden = !login;
    $("#signupForm").hidden = login;
    err("#lErr", ""); err("#sErr", "");
  });

  /* ---------------------------- greeting ---------------------------- */
  (function greet() {
    const h = new Date().getHours();
    const part = h < 12 ? "Good morning" : h < 17 ? "Good afternoon" : "Good evening";
    $("#greeting").textContent = state.authed
      ? `${part}, ${state.name.split(" ")[0]}`
      : part;
  })();

  /* --------------------------- packages ----------------------------- */
  async function loadPackages() {
    const { status, data } = await api("/api/packages");
    if (status !== 200 || !data.ok) { toast("Couldn't load trips", data.error || "Try again.", "bad"); return; }
    state.pkgs = data.packages;
    $("#pkgCount").textContent = `${data.packages.length} curated trips, transparent per-person pricing.`;
    renderPackages();
  }

  function renderPackages() {
    const list = $("#pkgList");
    const rows = state.pkgs.filter((p) => state.filter === "all" || p.country === state.filter);
    if (!rows.length) {
      list.innerHTML = `<div class="empty"><h3>Nothing here yet</h3>
        <p>No packages in this region right now.</p></div>`;
      return;
    }
    list.innerHTML = rows.map((p, i) => `
      <button class="row" data-id="${p.id}" style="animation-delay:${i * 45}ms">
        <span class="tile t${p.id % 4}">${esc(initials(p.name))}</span>
        <span class="row-main">
          <b>${esc(p.name)}</b>
          <span>${esc(p.location)}</span>
          <span class="tagline">
            <span class="tag">${esc(p.duration)}</span>
            <span class="tag">${esc(p.country)}</span>
          </span>
        </span>
        <span class="row-end">
          <span class="price">${rupees(p.price_per_person)}<i>per person</i></span>
          <span class="chev"><svg viewBox="0 0 24 24"><path d="m9 6 6 6-6 6"/></svg></span>
        </span>
      </button>`).join("");

    $$(".row", list).forEach((r) =>
      r.addEventListener("click", () => openBooking(+r.dataset.id)));
  }

  /* -------------------------- booking sheet -------------------------- */
  const sheet = $("#bookSheet");
  let price = 0;

  function openSheet() { sheet.classList.add("open"); sheet.setAttribute("aria-hidden", "false"); document.body.style.overflow = "hidden"; }
  function closeSheet() {
    sheet.classList.remove("open"); sheet.setAttribute("aria-hidden", "true");
    document.body.style.overflow = ""; $("#paneBook").classList.add("on"); $("#paneDone").classList.remove("on");
  }
  $$("[data-close]", sheet).forEach((b) => b.addEventListener("click", closeSheet));
  addEventListener("keydown", (e) => { if (e.key === "Escape" && sheet.classList.contains("open")) closeSheet(); });

  function openBooking(id) {
    const p = state.pkgs.find((x) => x.id === id);
    if (!p) return;
    state.current = p;
    price = p.price_per_person;

    $("#bTile").textContent = initials(p.name);
    $("#bTile").className = "tile t" + (p.id % 4);
    $("#bName").textContent = p.name;
    $("#bLoc").textContent = p.location;
    $("#bDur").textContent = p.duration;
    $("#bTime").textContent = p.best_time || "Year round";
    $("#bRate").textContent = rupees(p.price_per_person) + " / person";
    $("#bEmail").textContent = state.authed ? state.email : "your registered email";

    const dateEl = $("#bDate");
    const t = new Date(); t.setDate(t.getDate() + 7);
    const iso = t.toISOString().slice(0, 10);
    dateEl.min = new Date().toISOString().slice(0, 10);
    dateEl.value = iso;

    $("#adults").value = 1; $("#kids").value = 0;
    $("#bConfirm").hidden = !state.authed;
    $("#bSignIn").hidden = state.authed;
    calc();
    openSheet();
  }

  function calc() {
    const a = +$("#adults").value, k = +$("#kids").value, n = a + k;
    $("#bPax").textContent = n;
    $("#bTotal").textContent = rupees(price * n);
    [$("#bPax"), $("#bTotal")].forEach((el) =>
      el.animate([{ transform: "scale(1.12)" }, { transform: "scale(1)" }], { duration: 220, easing: "ease-out" }));
  }

  $$(".ctl button").forEach((b) => b.addEventListener("click", () => {
    const inp = b.parentElement.querySelector("input");
    const next = Math.max(0, Math.min(60, +inp.value + (+b.dataset.s)));
    inp.value = next;
    inp.animate([{ opacity: .4 }, { opacity: 1 }], { duration: 200 });
    calc();
  }));

  $("#bSignIn").addEventListener("click", () => { closeSheet(); showScreen("me"); });

  $("#bConfirm").addEventListener("click", async () => {
    const btn = $("#bConfirm");
    btn.disabled = true; btn.textContent = "Confirming…";
    const { status, data } = await api("/api/bookings", {
      method: "POST",
      body: {
        package_id: state.current.id,
        travel_date: $("#bDate").value,
        males: +$("#adults").value,
        females: 0,
        children: +$("#kids").value,
      },
    });
    btn.disabled = false; btn.textContent = "Confirm booking";

    if (status !== 200 || !data.ok) { toast("Couldn't book", data.error || "Try again.", "bad"); return; }

    const b = data.booking, m = data.email;
    $("#doneMsg").textContent = `Receipt ${m.sent ? "sent to" : "prepared for"} ${b.email_to}.`;
    $("#doneCode").textContent = b.code;
    $("#donePkg").textContent = b.package;
    $("#doneDate").textContent = b.date;
    $("#donePax").textContent = String(b.travellers);
    $("#doneTotal").textContent = rupees(b.total);
    $("#doneMail").textContent = m.sent ? "Emailed" : (m.mode === "simulated" ? "Simulated (SMTP off)" : m.message);

    $("#paneBook").classList.remove("on");
    $("#paneDone").classList.add("on");
    loadTrips(true);
  });

  $("#doneTrips").addEventListener("click", () => { closeSheet(); showScreen("trips"); });

  /* ----------------------------- trips ------------------------------ */
  let tripsLoaded = false;
  async function loadTrips(force) {
    if (!state.authed) { renderTrips([]); return; }
    if (tripsLoaded && !force) return;
    const { status, data } = await api("/api/bookings/me");
    if (status !== 200 || !data.ok) { toast("Couldn't load trips", data.error || "", "bad"); return; }
    tripsLoaded = true;
    renderTrips(data.bookings);
  }

  function renderTrips(rows) {
    const list = $("#tripList");
    const total = rows.reduce((s, r) => s + r.total_cost, 0);
    $("#tripsSub").textContent = state.authed
      ? `${rows.length} booking${rows.length === 1 ? "" : "s"} · ${rupees(total)} total`
      : "Log in to see your itinerary.";

    if (!rows.length) {
      list.innerHTML = state.authed
        ? `<div class="empty"><h3>No trips yet</h3>
             <p>Your future itineraries will appear here.</p>
             <button class="btn primary" id="goBrowse">Browse trips</button></div>`
        : `<div class="empty"><h3>You're not signed in</h3>
             <p>Log in to see everything booked against your email.</p>
             <button class="btn primary" id="goLogin">Log in</button></div>`;
      const g = $("#goBrowse"); if (g) g.addEventListener("click", () => showScreen("home"));
      const l = $("#goLogin"); if (l) l.addEventListener("click", () => showScreen("me"));
      return;
    }

    list.innerHTML = rows.map((r, i) => `
      <div class="row" data-id="${r.id}" style="animation-delay:${i * 45}ms">
        <span class="tile t${r.id % 4}">${esc(initials(r.package_name))}</span>
        <span class="row-main">
          <b>${esc(r.package_name)}</b>
          <span>${esc(r.code)} · ${esc(r.travel_date)} · ${r.total_travellers} travellers</span>
          <span class="tagline">
            <span class="tag">${esc(r.status)}</span>
            <span class="tag">receipt: ${r.email_status === "sent" ? "emailed" : esc(r.email_status)}</span>
          </span>
        </span>
        <span class="row-end">
          <span class="price">${rupees(r.total_cost)}<i>total</i></span>
        </span>
      </div>`).join("") +
      `<button class="btn text block" id="cancelLast" style="margin-top:4px">Cancel a booking</button>`;

    list.querySelectorAll(".row").forEach((row) =>
      row.addEventListener("click", () => cancelBooking(+row.dataset.id)));
    const cb = $("#cancelLast");
    if (cb) cb.addEventListener("click", () => {
      const first = rows[0];
      if (first) cancelBooking(first.id);
    });
  }

  async function cancelBooking(id) {
    if (!confirm("Cancel this booking?")) return;
    const { status, data } = await api(`/api/bookings/${id}`, { method: "DELETE" });
    if (status === 200 && data.ok) {
      toast("Booking cancelled", data.message, "ok");
      loadTrips(true);
      renderAccount();
    } else {
      toast("Couldn't cancel", data.error || "Try again.", "bad");
    }
  }

  /* ----------------------------- account ---------------------------- */
  function avatarText() { return initials(state.name || "Guest"); }

  function renderAccount() {
    $("#meGuest").hidden = state.authed;
    $("#meUser").hidden = !state.authed;
    const av = $("#avatar");
    av.hidden = !state.authed;
    if (state.authed) av.textContent = avatarText();
    if (!state.authed) return;

    $("#pAvatar").textContent = avatarText();
    $("#pName").textContent = state.name;
    $("#pEmail").textContent = state.email;
    $("#pSigned").textContent = state.email;
    $("#pAdmin").hidden = !state.admin;
    loadStats();
  }

  async function loadStats() {
    const { data } = await api("/api/bookings/me");
    if (!data.ok) return;
    const rows = data.bookings;
    $("#pTrips").textContent = rows.length;
    $("#pSpent").textContent = rupees(rows.reduce((s, r) => s + r.total_cost, 0));
  }

  $("#loginForm").addEventListener("submit", async (e) => {
    e.preventDefault(); err("#lErr", "");
    const btn = $("#loginForm button[type=submit]");
    btn.disabled = true; btn.textContent = "Checking…";
    const { status, data } = await api("/api/login", {
      method: "POST", body: { email: $("#lEmail").value, password: $("#lPass").value },
    });
    btn.disabled = false; btn.textContent = "Continue";
    if (status !== 200 || !data.ok) { err("#lErr", data.error || "Login failed."); return; }
    state.authed = true; state.name = data.name; state.email = data.email; state.admin = !!data.is_admin;
    $("#greeting").textContent = `Welcome back, ${state.name.split(" ")[0]}`;
    toast("Signed in", state.admin ? "Admin tools are available below." : "Your trips are ready.", "ok");
    renderAccount(); loadTrips(true);
  });

  $("#signupForm").addEventListener("submit", async (e) => {
    e.preventDefault(); err("#sErr", "");
    const btn = $("#signupForm button[type=submit]");
    btn.disabled = true; btn.textContent = "Creating…";
    const { status, data } = await api("/api/signup", {
      method: "POST",
      body: {
        name: $("#sName").value, age: $("#sAge").value, email: $("#sEmail").value,
        password: $("#sPass").value, confirm: $("#sConfirm").value,
      },
    });
    btn.disabled = false; btn.textContent = "Create account";
    if (status !== 200 || !data.ok) { err("#sErr", data.error || "Could not sign up."); return; }
    state.authed = true; state.name = data.name; state.email = data.email;
    $("#greeting").textContent = `Welcome, ${state.name.split(" ")[0]}`;
    toast("Account created", `${data.email} is your unique ID.`, "ok");
    renderAccount(); loadTrips(true);
  });

  $("#logoutBtn").addEventListener("click", async () => {
    await api("/api/logout", { method: "POST" });
    state.authed = false; state.admin = false; state.name = ""; state.email = "";
    tripsLoaded = false;
    $("#lEmail").value = ""; $("#lPass").value = "";
    $("#greeting").textContent = "Welcome";
    renderAccount(); renderTrips([]);
    toast("Signed out", "", "");
    showScreen("home");
  });

  /* ------------------------------ chat ------------------------------ */
  function msg(kind, text) {
    const log = $("#chatLog");
    const el = document.createElement("div");
    el.className = "msg " + kind;
    el.textContent = kind === "bot" ? stripEmoji(text) : text;
    log.appendChild(el);
    log.scrollTop = log.scrollHeight;
    return el;
  }

  function setChips(list) {
    const box = $("#chips");
    box.innerHTML = "";
    (list || []).slice(0, 5).forEach((c) => {
      const b = document.createElement("button");
      b.className = "chip"; b.type = "button"; b.textContent = c;
      b.addEventListener("click", () => send(c));
      box.appendChild(b);
    });
  }

  function greetChat() {
    if (state.chatGreeted) return;
    state.chatGreeted = true;
    setTimeout(() => {
      msg("sys", "Travel desk is online");
      setTimeout(() => {
        msg("bot", "Hello. Ask me about packages, prices, seasons, or how to book and cancel.");
        setChips(["Show packages", "Price of Ladakh", "How do I book?"]);
      }, 320);
    }, 160);
  }

  async function send(text) {
    const input = $("#chatInput");
    const m = (text || input.value).trim();
    if (!m) return;
    input.value = "";
    setChips([]);
    msg("me", m);

    const log = $("#chatLog");
    const t = document.createElement("div");
    t.className = "typing"; t.innerHTML = "<i></i><i></i><i></i>";
    log.appendChild(t); log.scrollTop = log.scrollHeight;

    const started = Date.now();
    try {
      const { data } = await api("/api/chat", { method: "POST", body: { message: m } });
      const wait = Math.max(0, 380 - (Date.now() - started));
      setTimeout(() => {
        t.remove();
        if (!data.ok) { msg("bot", "Something went wrong. Please try again."); return; }
        msg("bot", data.reply);
        setChips(data.chips);
      }, wait);
    } catch (_) {
      t.remove();
      msg("bot", "Can't reach the server. Is the backend running?");
    }
  }
  $("#chatForm").addEventListener("submit", (e) => { e.preventDefault(); send(); });

  /* --------------------------- install / sw -------------------------- */
  if ("serviceWorker" in navigator) {
    addEventListener("load", () => navigator.serviceWorker.register("/static/sw.js").catch(() => {}));
  }

  let deferred = null;
  const installBar = $("#installBar");
  addEventListener("beforeinstallprompt", (e) => {
    e.preventDefault(); deferred = e;
    if (sessionStorage.getItem("ed_install_dismissed") !== "1") {
      setTimeout(() => { if (deferred) installBar.hidden = false; }, 4500);
    }
  });
  $("#installYes").addEventListener("click", async () => {
    installBar.hidden = true;
    if (!deferred) return;
    deferred.prompt();
    try { await deferred.userChoice; } catch (_) {}
    deferred = null;
  });
  $("#installNo").addEventListener("click", () => {
    installBar.hidden = true;
    try { sessionStorage.setItem("ed_install_dismissed", "1"); } catch (_) {}
  });

  /* ------------------------------- boot ------------------------------ */
  renderAccount();
  loadPackages();
  loadTrips();
  requestAnimationFrame(() => { movePill($("#tabbar"), ".tab.on"); movePill($("#segmented"), ".seg.on"); });
  addEventListener("resize", () => {
    movePill($("#tabbar"), ".tab.on");
    movePill($("#segmented"), ".seg.on");
    const a = $("#authSeg"); if (a) movePill(a, ".seg.on");
  });
})();
