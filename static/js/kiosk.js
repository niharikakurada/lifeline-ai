/* Kiosk interactions — all UI strings come from window.LIFELINE_T */
(function () {
  const $ = (s, r = document) => r.querySelector(s);
  const $$ = (s, r = document) => Array.from(r.querySelectorAll(s));

  const T = window.LIFELINE_T || {};
  const LANG = window.LIFELINE_LANG || "en";

  // Welcome screen: show mode card when Get Started is clicked
  const btnToMode = $("#to-mode");
  const screenWelcome = $("#screen-welcome");
  const screenMode = $("#screen-mode");
  if (btnToMode && screenWelcome && screenMode) {
    btnToMode.addEventListener("click", () => {
      screenWelcome.hidden = true;
      screenMode.hidden = false;
      window.scrollTo({ top: 0, behavior: "smooth" });
    });
  }

  // Mode buttons
  $$(".mode-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      const mode = btn.dataset.mode || "manual";
      try { localStorage.setItem("lifeline_mode", mode); } catch (e) {}
      const target = (mode === "avatar") ? "/avatar" : "/patient/new";
      setTimeout(() => { window.location.href = target; }, 220);
    });
  });

  // Voice / staff side-buttons
  const voiceBtn = $("#voice-assist");
  if (voiceBtn) {
    voiceBtn.addEventListener("click", () => {
      const ok = window.Voice && window.Voice.speak(T.welcome_lede || "Welcome");
      if (!ok) alert("Voice is not supported by this browser.");
    });
  }
  const staffBtn = $("#staff-assist");
  if (staffBtn) {
    staffBtn.addEventListener("click", () => {
      alert(T.call_staff_btn || "Staff called");
    });
  }

  // ----- Assistant chat -----
  const chatLog = $("#chat-log");
  const input = $("#assistant_input");
  const sendBtn = $("#send-answer");
  const repeatBtn = $("#repeat-question");
  const dontKnow = $("#dont-know");
  const voiceTgl = $("#voice-toggle");
  const finishBtn = $("#finish-btn");
  const notesField = $("#assistant_notes");
  const assessForm = $("#assess-form");

  const collected = [];
  let lastQuestion = T.assistant_intro || "What is the main problem?";

  function bubble(text, who) {
    if (!chatLog) return;
    const div = document.createElement("div");
    div.className = "chat-bubble " + (who || "bot");
    const p = document.createElement("p");
    p.textContent = text;
    div.appendChild(p);
    chatLog.appendChild(div);
    chatLog.scrollTop = chatLog.scrollHeight;
  }

  function ask(text, speak) {
    lastQuestion = text;
    bubble(text, "bot");
    if (speak && window.Voice) window.Voice.speak(text);
  }

  function record(answer) {
    collected.push(answer);
    bubble(answer, "user");
  }

  if (sendBtn) {
    sendBtn.addEventListener("click", () => {
      const text = (input.value || "").trim();
      if (!text) return;
      record(text);
      input.value = "";
      ask("Thank you.", false);
    });
  }
  if (repeatBtn) repeatBtn.addEventListener("click", () => ask(lastQuestion, false));
  if (dontKnow) dontKnow.addEventListener("click", () => record(T.dont_know_btn || "I don't know"));

  if (voiceTgl) {
    voiceTgl.addEventListener("click", () => {
      if (!window.Voice || !window.Voice.supported.stt) {
        alert("Speech recognition is not supported. Please type instead.");
        return;
      }
      bubble("Listening…", "bot");
      window.Voice.listen(
        (t) => { input.value = t; bubble(t, "user"); collected.push(t); },
        (err) => bubble("Could not hear you. Please type instead.", "bot")
      );
    });
  }

  $$(".chip").forEach((c) => {
    c.addEventListener("click", () => record(c.dataset.symptom));
  });

  if (finishBtn) {
    finishBtn.addEventListener("click", () => {
      notesField.value = collected.join(". ");
      assessForm.submit();
    });
  }

  // ----- Queue Guardian -----
  function openQG() {
    const m = $("#qg-modal");
    if (m) { m.hidden = false; const ta = m.querySelector("textarea"); if (ta) ta.focus(); }
  }
  function closeQG() {
    const m = $("#qg-modal");
    if (m) m.hidden = true;
  }

  const gw = $("#getting-worse");
  if (gw) gw.addEventListener("click", openQG);
  const gwa = $("#getting-worse-again");
  if (gwa) gwa.addEventListener("click", openQG);
  const qgc = $("#qg-cancel");
  if (qgc) qgc.addEventListener("click", closeQG);

  const qgForm = $("#qg-form");
  if (qgForm) {
    qgForm.addEventListener("submit", async (e) => {
      e.preventDefault();
      const fd = new FormData(qgForm);
      try {
        const r = await fetch("/reassess", { method: "POST", body: fd });
        const j = await r.json();
        const out = $("#qg-result");
        if (out) out.textContent = j.message || "Recorded.";
        setTimeout(closeQG, 2500);
      } catch (err) {
        const out = $("#qg-result");
        if (out) out.textContent = "Could not send. Please tell staff directly.";
      }
    });
  }
})();