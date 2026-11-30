/* ==========================================================================
   Explore Duniya 2.0 - AI travel buddy (rule-based, DB aware)
   ========================================================================== */
(() => {
  "use strict";

  const btn    = document.getElementById("buddyBtn");
  const panel  = document.getElementById("buddy");
  const closeB = document.getElementById("buddyClose");
  const log    = document.getElementById("buddyLog");
  const chips  = document.getElementById("buddyChips");
  const form   = document.getElementById("buddyForm");
  const input  = document.getElementById("buddyInput");

  if (!btn || !panel) return;

  let greeted = false;

  /* ------------------------------- open ------------------------------- */
  function setOpen(open) {
    panel.classList.toggle("open", open);
    if (open) {
      input.focus({ preventScroll: true });
      if (!greeted) { greeted = true; greet(); }
    }
  }

  btn.addEventListener("click", () => setOpen(!panel.classList.contains("open")));
  closeB.addEventListener("click", () => setOpen(false));
  addEventListener("keydown", (e) => { if (e.key === "Escape") setOpen(false); });

  /* first-run nudge */
  const tip = document.createElement("div");
  tip.className = "buddy-open-tip";
  tip.textContent = "Need help planning? Ask me! 💬";
  document.body.appendChild(tip);
  let tipTimer = setTimeout(() => {
    tip.style.transition = "all .5s cubic-bezier(.22,.8,.26,1)";
    tip.style.opacity = "0"; tip.style.transform = "translateY(14px)";
    setTimeout(() => tip.remove(), 600);
  }, 7000);
  tip.addEventListener("click", () => { clearTimeout(tipTimer); tip.remove(); setOpen(true); });
  btn.addEventListener("click", () => { clearTimeout(tipTimer); if (tip.isConnected) tip.remove(); });

  /* ----------------------------- messages ----------------------------- */
  function add(kind, text) {
    const el = document.createElement("div");
    el.className = "msg " + kind;
    el.textContent = text;
    log.appendChild(el);
    log.scrollTop = log.scrollHeight;
    return el;
  }

  function setChips(list) {
    chips.innerHTML = "";
    (list || []).slice(0, 5).forEach((c) => {
      const b = document.createElement("button");
      b.className = "bchip";
      b.type = "button";
      b.textContent = c;
      b.addEventListener("click", () => send(c));
      chips.appendChild(b);
    });
  }

  function typing() {
    const el = document.createElement("div");
    el.className = "typing";
    el.innerHTML = "<i></i><i></i><i></i>";
    log.appendChild(el);
    log.scrollTop = log.scrollHeight;
    return el;
  }

  function greet() {
    setTimeout(() => {
      add("sys", "🤖 Travel Buddy joined the chat");
      setTimeout(() => {
        add("bot", "Namaste! 👋 I'm your Explore Duniya travel buddy.\nAsk me about packages, prices, seasons, how to book or cancel — anything on this site.");
        setChips(["Show packages", "Price of Ladakh", "How do I book?"]);
      }, 380);
    }, 250);
  }

  /* ------------------------------- send ------------------------------- */
  async function send(text) {
    const msg = (text || input.value).trim();
    if (!msg) return;
    input.value = "";
    setChips([]);
    add("me", msg);

    const t = typing();
    const started = Date.now();
    try {
      const res = await fetch("/api/chat", {
        method: "POST",
        headers: { "Content-Type": "application/json", "X-CSRF-Token": (document.querySelector('meta[name="csrf-token"]') || {}).content || "" },
        body: JSON.stringify({ message: msg }),
      });
      const data = await res.json();
      const wait = Math.max(0, 420 - (Date.now() - started));
      setTimeout(() => {
        t.remove();
        if (!data.ok) {
          add("bot", "Oops — I tripped over my own luggage 🧳. Try again?");
          setChips(["Show packages", "Contact support"]);
          return;
        }
        add("bot", data.reply);
        setChips(data.chips);
      }, wait);
    } catch (_) {
      t.remove();
      add("bot", "I can't reach the server right now 📡. Is the Flask app still running?");
    }
  }

  form.addEventListener("submit", (e) => { e.preventDefault(); send(); });

  /* let other parts of the page jump into the chat (e.g. CTA links) */
  window.openBuddy = (seed) => { setOpen(true); if (seed) setTimeout(() => send(seed), 650); };
})();
