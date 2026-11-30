/* ==========================================================================
   Explore Duniya 2.0 - main front-end
   ========================================================================== */
(() => {
  "use strict";

  const $  = (s, r = document) => r.querySelector(s);
  const $$ = (s, r = document) => Array.from(r.querySelectorAll(s));
  const CSRF = (document.querySelector('meta[name="csrf-token"]') || {}).content || "";
  const AUTHED = document.body.dataset.authed === "1";

  /* ------------------------------ api ---------------------------------- */
  async function api(url, { method = "GET", body } = {}) {
    const opts = {
      method,
      headers: { "Content-Type": "application/json", "X-CSRF-Token": CSRF },
    };
    if (body !== undefined) opts.body = JSON.stringify(body);
    const res = await fetch(url, opts);
    let data = {};
    try { data = await res.json(); } catch (_) { /* no body */ }
    return { status: res.status, data };
  }

  /* ------------------------------ theme --------------------------------- */
  const themeBtn = $("#themeBtn");
  const THEMES = ["light", "dark"];
  const currentTheme = () => document.documentElement.dataset.theme === "dark" ? "dark" : "light";

  function applyTheme(t) {
    document.documentElement.dataset.theme = t;
    try { localStorage.setItem("ed_site_theme", t); } catch (e) {}
    if (themeBtn) {
      themeBtn.setAttribute("aria-label", t === "dark" ? "Switch to light theme" : "Switch to dark theme");
      themeBtn.classList.remove("flip");
      void themeBtn.offsetWidth;         /* restart the animation */
      themeBtn.classList.add("flip");
    }
  }
  applyTheme(currentTheme());
  if (themeBtn) {
    themeBtn.addEventListener("click", () => {
      applyTheme(currentTheme() === "dark" ? "light" : "dark");
    });
  }

  /* ----------------------------- toasts -------------------------------- */
  const toastWrap = $("#toastWrap");
  function toast(title, message = "", type = "info", icon = "ℹ️") {
    if (!toastWrap) return;
    const el = document.createElement("div");
    el.className = `toast t-${type}`;
    el.innerHTML = `
      <span class="t-ico">${icon}</span>
      <div class="t-body"><b></b><p></p></div>
      <button class="t-x" aria-label="dismiss">✕</button>`;
    el.querySelector("b").textContent = title;
    el.querySelector("p").textContent = message;
    toastWrap.appendChild(el);
    requestAnimationFrame(() => el.classList.add("in"));
    const kill = () => { el.classList.remove("in"); setTimeout(() => el.remove(), 500); };
    el.querySelector(".t-x").addEventListener("click", kill);
    setTimeout(kill, 6000);
    return el;
  }
  window.toast = toast;

  /* ---------------------------- reveal --------------------------------- */
  const io = new IntersectionObserver((entries) => {
    entries.forEach((e) => {
      if (!e.isIntersecting) return;
      const d = parseInt(e.target.dataset.d || "0", 10);
      setTimeout(() => e.target.classList.add("show"), d);
      io.unobserve(e.target);
    });
  }, { threshold: 0.12, rootMargin: "0px 0px -40px 0px" });
  $$(".reveal").forEach((el) => io.observe(el));

  /* --------------------------- counters -------------------------------- */
  const cio = new IntersectionObserver((entries) => {
    entries.forEach((e) => {
      if (!e.isIntersecting) return;
      const el = e.target;
      const to = parseFloat(el.dataset.to || "0");
      const dec = parseInt(el.dataset.dec || "0", 10);
      const dur = 1400;
      const t0 = performance.now();
      const tick = (t) => {
        const p = Math.min((t - t0) / dur, 1);
        const eased = 1 - Math.pow(1 - p, 3);
        const v = to * eased;
        el.textContent = dec ? v.toFixed(dec) : Math.round(v).toLocaleString("en-IN");
        if (p < 1) requestAnimationFrame(tick);
      };
      requestAnimationFrame(tick);
      cio.unobserve(el);
    });
  }, { threshold: 0.5 });
  $$(".count").forEach((el) => cio.observe(el));

  /* ------------------------------ nav ---------------------------------- */
  const nav = $("#nav");
  addEventListener("scroll", () => nav && nav.classList.toggle("stuck", scrollY > 24), { passive: true });

  const burger = $("#burger"), navLinks = $("#navLinks");
  if (burger) {
    burger.addEventListener("click", () => {
      burger.classList.toggle("on");
      navLinks.classList.toggle("open");
    });
    $$("#navLinks a").forEach((a) =>
      a.addEventListener("click", () => { burger.classList.remove("on"); navLinks.classList.remove("open"); })
    );
  }

  const logoutBtn = $("#logoutBtn");
  if (logoutBtn) logoutBtn.addEventListener("click", async () => {
    await api("/api/logout", { method: "POST" });
    toast("Logged out", "See you soon, traveller! 👋", "info", "👋");
    setTimeout(() => (location.href = "/"), 700);
  });

  /* --------------------------- password eye ---------------------------- */
  $$("[data-eye]").forEach((btn) => btn.addEventListener("click", () => {
    const inp = btn.parentElement.querySelector("input");
    const show = inp.type === "password";
    inp.type = show ? "text" : "password";
    btn.textContent = show ? "🙈" : "👁️";
  }));

  /* ------------------------- hero parallax ---------------------------- */
  const heroArt = $(".hero-art");
  if (heroArt && matchMedia("(pointer:fine)").matches) {
    addEventListener("mousemove", (e) => {
      const x = (e.clientX / innerWidth - 0.5) * 18;
      const y = (e.clientY / innerHeight - 0.5) * 18;
      heroArt.style.setProperty("--px", `${x}px`);
      heroArt.style.setProperty("--py", `${y}px`);
      $$(".fly-card", heroArt).forEach((c, i) => {
        const f = (i + 1) * 5;
        c.style.translate = `${x / f}px ${y / f}px`;
      });
      const main = $(".art-main", heroArt);
      if (main) main.style.translate = `${-x / 2.4}px ${-y / 2.4}px`;
    }, { passive: true });
  }

  /* -------------------------- package filter --------------------------- */
  const chips = $$(".chip-btn");
  chips.forEach((c) => c.addEventListener("click", () => {
    chips.forEach((x) => x.classList.remove("on"));
    c.classList.add("on");
    const f = c.dataset.filter;
    $$("#pkgGrid .pkg").forEach((card, i) => {
      const hit = f === "all" || card.dataset.country === f;
      if (hit) {
        card.style.display = "";
        card.style.animation = "none";
        requestAnimationFrame(() => {
          card.style.animation = `fadeUp .5s cubic-bezier(.22,.8,.26,1) ${i * 55}ms both`;
        });
      } else {
        card.style.display = "none";
      }
    });
  }));

  /* =========================== booking modal ========================== */
  const modal   = $("#bookModal");
  const form    = $("#bookForm");
  let  price    = 0;
  let  pkgName  = "";
  let  pkgId    = null;

  function openModal() { modal.classList.add("open"); modal.setAttribute("aria-hidden", "false"); document.body.style.overflow = "hidden"; }
  function closeModal() { modal.classList.remove("open"); modal.setAttribute("aria-hidden", "true"); document.body.style.overflow = ""; }

  function totals() {
    const m = +$("#males").value, f = +$("#females").value, c = +$("#children").value;
    const n = m + f + c;
    $("#bmTrav").textContent = n;
    $("#bmTotal").textContent = "₹" + (price * n).toLocaleString("en-IN");
    $("#bmTrav").animate([{ transform: "scale(1.3)" }, { transform: "scale(1)" }], { duration: 260, easing: "ease-out" });
    $("#bmTotal").animate([{ opacity: 0.4, transform: "translateY(-6px)" }, { opacity: 1, transform: "none" }], { duration: 260, easing: "ease-out" });
  }

  $$(".book-btn").forEach((btn) => btn.addEventListener("click", () => {
    pkgId   = btn.dataset.id;
    pkgName = btn.dataset.name;
    price   = +btn.dataset.price;
    $("#bmEmoji").textContent = btn.dataset.emoji;
    $("#bmName").textContent  = btn.dataset.name;
    $("#bmLoc").textContent   = "📍 " + btn.dataset.loc;
    $("#bmPrice").value       = "₹" + price.toLocaleString("en-IN") + " / person";
    const loginMsg = $("#bmLoginMsg");
    if (loginMsg) loginMsg.hidden = AUTHED;
    if (form) form.dataset.ready = AUTHED ? "1" : "0";
    $("#males").value = 1; $("#females").value = 0; $("#children").value = 0;
    totals();
    openModal();
  }));

  if (modal) {
    $$("[data-close]", modal).forEach((b) => b.addEventListener("click", closeModal));
    modal.addEventListener("click", (e) => { if (e.target === modal) closeModal(); });
    addEventListener("keydown", (e) => { if (e.key === "Escape" && modal.classList.contains("open")) closeModal(); });
  }

  $$(".cnt-ctl button").forEach((b) => b.addEventListener("click", () => {
    const inp = document.getElementById(b.dataset.t);
    const next = Math.max(0, Math.min(60, +inp.value + (+b.dataset.step)));
    inp.value = next;
    inp.animate([{ transform: "scale(1.25)" }, { transform: "scale(1)" }], { duration: 200 });
    totals();
  }));

  if (form) form.addEventListener("submit", async (e) => {
    e.preventDefault();
    if (form.dataset.ready === "0") {
      toast("Login required", "Sign up or log in first — bookings are tied to your email. 🔑", "error", "🔒");
      setTimeout(() => (location.href = "/login"), 1200);
      return;
    }
    const btn = $("#bmSubmit");
    const label = btn.innerHTML;
    btn.disabled = true;
    btn.innerHTML = "Confirming…";

    const { status, data } = await api("/api/bookings", {
      method: "POST",
      body: {
        package_id: +pkgId,
        travel_date: $("#bmDate").value,
        males: +$("#males").value,
        females: +$("#females").value,
        children: +$("#children").value,
      },
    });

    btn.disabled = false;
    btn.innerHTML = label;

    if (status !== 200 || !data.ok) {
      toast("Couldn't book", data.error || "Something went wrong.", "error", "⚠️");
      return;
    }

    closeModal();
    confetti();
    const b = data.booking;
    const em = data.email;
    toast(
      `🎉 ${b.package} booked!`,
      `Ref ${b.code} · ${b.date} · ${b.travellers} traveller(s) · ₹${b.total.toLocaleString("en-IN")}\n` +
      (em.sent
        ? `Receipt sent to ${em.to}`
        : `Receipt for ${em.to} — ${em.mode === "simulated" ? "simulated (SMTP not configured yet)" : em.message}`),
      "success",
      "✅"
    );
  });

  /* -------------------------- cancel booking -------------------------- */
  document.addEventListener("click", async (e) => {
    const btn = e.target.closest(".cancel-btn");
    if (!btn) return;
    const id = btn.dataset.id || (btn.closest("[data-id]") || {}).dataset?.id;
    if (!id) return;
    if (!confirm("Cancel this booking? This cannot be undone.")) return;
    btn.disabled = true; btn.textContent = "Cancelling…";
    const { status, data } = await api(`/api/bookings/${id}`, { method: "DELETE" });
    if (status === 200 && data.ok) {
      toast("Booking cancelled", data.message, "success", "🗑️");
      const row = document.querySelector(`[data-bkg="${id}"]`);
      const card = document.querySelector(`.bkg[data-id="${id}"]`);
      if (row) { row.style.transition = "all .45s"; row.style.opacity = "0"; row.style.transform = "translateX(-40px)"; setTimeout(() => row.remove(), 450); }
      if (card) { card.style.transition = "all .45s"; card.style.opacity = "0"; card.style.transform = "translateX(-60px)"; setTimeout(() => card.remove(), 450); }
      setTimeout(() => { if (!document.querySelector(".bkg") && location.pathname === "/bookings") location.reload(); }, 700);
    } else {
      toast("Cancellation failed", data.error || "Try again.", "error", "⚠️");
      btn.disabled = false; btn.textContent = "Cancel booking";
    }
  });

  /* ============================== auth ================================ */
  function showErr(id, msg) {
    const box = $(id); if (!box) return;
    if (!msg) { box.hidden = true; box.textContent = ""; return; }
    box.hidden = false; box.textContent = msg;
    box.style.animation = "none"; void box.offsetWidth; box.style.animation = "";
  }

  const loginForm = $("#loginForm");
  if (loginForm) loginForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    showErr("#lErr", "");
    const btn = loginForm.querySelector("button[type=submit]");
    btn.disabled = true; btn.textContent = "Checking…";
    const { status, data } = await api("/api/login", {
      method: "POST",
      body: { email: $("#lEmail").value, password: $("#lPass").value },
    });
    btn.disabled = false; btn.innerHTML = 'Log in <span class="btn-ico">→</span>';

    if (status !== 200 || !data.ok) { showErr("#lErr", data.error || "Login failed."); return; }
    toast(`Welcome back, ${data.name.split(" ")[0]}!`, data.is_admin ? "Admin unlocked — the Admin menu is now visible. 🛠️" : "You're logged in.", "success", "🙌");
    setTimeout(() => (location.href = window.NEXT_URL || "/"), 900);
  });

  const pw = $("#sPass");
  if (pw) pw.addEventListener("input", () => {
    const v = pw.value;
    let s = 0;
    if (v.length >= 6) s++;
    if (v.length >= 10) s++;
    if (/[A-Z]/.test(v) && /[a-z]/.test(v)) s++;
    if (/\d/.test(v)) s++;
    if (/[^A-Za-z0-9]/.test(v)) s++;
    const bar = $("#pwMeter"), lab = $("#pwLabel");
    const pct = Math.min(s * 20, 100);
    bar.style.width = pct + "%";
    const cols = ["#ff5d8f", "#ff7a59", "#ffb020", "#3fa9ff", "#00c2a8"];
    bar.style.background = cols[Math.max(0, s - 1)];
    lab.textContent = ["too weak", "weak", "okay", "good", "strong", "very strong"][s];
    lab.style.color = cols[Math.max(0, s - 1)];
  });

  const signupForm = $("#signupForm");
  if (signupForm) signupForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    showErr("#sErr", "");
    const body = {
      name: $("#sName").value, age: $("#sAge").value,
      email: $("#sEmail").value, password: $("#sPass").value,
      confirm: $("#sConfirm").value,
    };
    const btn = signupForm.querySelector("button[type=submit]");
    btn.disabled = true; btn.textContent = "Creating…";
    const { status, data } = await api("/api/signup", { method: "POST", body });
    btn.disabled = false; btn.innerHTML = 'Create account <span class="btn-ico">→</span>';

    if (status !== 200 || !data.ok) { showErr("#sErr", data.error || "Could not sign up."); return; }
    confetti();
    toast(`Account created, ${data.name.split(" ")[0]}!`, `${data.email} is now your unique ID. 🔑`, "success", "🎉");
    setTimeout(() => (location.href = "/"), 1100);
  });

  /* ============================== admin ============================== */
  const tabs = $$("#adminTabs .tab");
  tabs.forEach((t) => t.addEventListener("click", () => {
    tabs.forEach((x) => x.classList.remove("on"));
    t.classList.add("on");
    $$(".tab-panel").forEach((p) => p.classList.toggle("on", p.dataset.panel === t.dataset.tab));
  }));

  const pkgModal = $("#pkgModal");
  const addBtn = $("#addPkgBtn");
  if (addBtn && pkgModal) {
    addBtn.addEventListener("click", () => {
      pkgModal.classList.add("open"); pkgModal.setAttribute("aria-hidden", "false");
      document.body.style.overflow = "hidden";
    });
    const close = () => { pkgModal.classList.remove("open"); pkgModal.setAttribute("aria-hidden", "true"); document.body.style.overflow = ""; };
    $$("[data-close]", pkgModal).forEach((b) => b.addEventListener("click", close));
    pkgModal.addEventListener("click", (e) => { if (e.target === pkgModal) close(); });

    $("#pkgForm").addEventListener("submit", async (e) => {
      e.preventDefault();
      showErr("#pErr", "");
      const btn = $("#pkgForm button[type=submit]");
      btn.disabled = true; btn.textContent = "Saving…";
      const { status, data } = await api("/api/admin/packages", {
        method: "POST",
        body: {
          name: $("#pName").value, location: $("#pLoc").value, country: $("#pCountry").value,
          duration: $("#pDur").value, price: $("#pPrice").value, best_time: $("#pTime").value,
          emoji: $("#pEmoji").value, description: $("#pDesc").value,
        },
      });
      btn.disabled = false; btn.innerHTML = 'Save package <span class="btn-ico">→</span>';
      if (status !== 200 || !data.ok) { showErr("#pErr", data.error || "Could not save."); return; }
      toast("Package added", data.message, "success", "➕");
      setTimeout(() => location.reload(), 800);
    });
  }

  document.addEventListener("click", async (e) => {
    const btn = e.target.closest(".pkg-del");
    if (!btn) return;
    if (!confirm(`Delete "${btn.dataset.name}"? Existing bookings must be removed first.`)) return;
    btn.disabled = true;
    const { status, data } = await api(`/api/admin/packages/${btn.dataset.id}`, { method: "DELETE" });
    if (status === 200 && data.ok) {
      toast("Package removed", data.message, "success", "🗑️");
      const row = btn.closest("tr");
      row.style.transition = "all .4s"; row.style.opacity = "0";
      setTimeout(() => row.remove(), 420);
    } else {
      toast("Can't delete", data.error || "Something went wrong.", "error", "⚠️");
      btn.disabled = false;
    }
  });

  /* ============================= confetti ============================= */
  function confetti() {
    const cv = document.createElement("canvas");
    cv.style.cssText = "position:fixed;inset:0;z-index:200;pointer-events:none";
    document.body.appendChild(cv);
    cv.width = innerWidth; cv.height = innerHeight;
    const ctx = cv.getContext("2d");
    const colors = ["#ff7a59", "#7c5cff", "#00c2a8", "#ffb020", "#ff5d8f", "#3fa9ff"];
    const parts = Array.from({ length: 140 }, () => ({
      x: cv.width / 2 + (Math.random() - 0.5) * 240,
      y: cv.height / 2 - 60,
      vx: (Math.random() - 0.5) * 15,
      vy: Math.random() * -15 - 5,
      w: Math.random() * 9 + 5,
      h: Math.random() * 6 + 4,
      c: colors[(Math.random() * colors.length) | 0],
      r: Math.random() * Math.PI,
      vr: (Math.random() - 0.5) * 0.4,
      life: 1,
    }));
    let frame = 0;
    (function loop() {
      ctx.clearRect(0, 0, cv.width, cv.height);
      let alive = false;
      parts.forEach((p) => {
        if (p.life <= 0) return;
        alive = true;
        p.vy += 0.38; p.x += p.vx; p.y += p.vy; p.vx *= 0.99;
        p.r += p.vr; p.life -= 0.009;
        ctx.save();
        ctx.globalAlpha = Math.max(p.life, 0);
        ctx.translate(p.x, p.y); ctx.rotate(p.r);
        ctx.fillStyle = p.c;
        ctx.fillRect(-p.w / 2, -p.h / 2, p.w, p.h);
        ctx.restore();
      });
      if (alive && frame++ < 340) requestAnimationFrame(loop);
      else cv.remove();
    })();
  }

  /* expose for chatbot */
  window.ED = { api, toast, AUTHED };
})();
