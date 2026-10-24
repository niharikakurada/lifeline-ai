/* LIVE AVATAR — scripted voice conversation (multi-language).
   - Reads language from window.LIFELINE_LANG (server-injected) or localStorage fallback.
   - Uses Web Speech API for TTS + STT.
   - NEVER diagnoses; only collects structured answers.
   - Emergency keyword in any answer aborts and escalates immediately.
   - Falls back to typing whenever speech isn't available.
*/
(function () {
  "use strict";

  const $ = (s, r = document) => r.querySelector(s);

  const avatar       = $("#live-avatar");
  const statusEl     = $("#avatar-status");
  const transcript   = $("#transcript");
  const startBtn     = $("#start-btn");
  const skipBtn      = $("#skip-btn");
  const fallbackBox  = $("#fallback");
  const fallbackIn   = $("#fallback-input");
  const fallbackSend = $("#fallback-send");
  const worseBtn     = $("#worse-btn");
  const submitForm   = $("#avatar-submit-form");
  const payloadIn    = $("#avatar-payload");
  const modeLabel    = $("#mode-label");

  if (!avatar || !submitForm) return; // Not on the avatar page

  // ---------- Translations ----------
  const STRINGS = {
    en: {
      locale: "en-IN",
      intro: "Hello. I will ask you a few quick questions. Please answer after I stop talking.",
      q_name: "Hello, I am your health assistant. May I know your name, please?",
      q_age: "Thank you. How old are you?",
      q_complaint: "What is the main problem today?",
      q_duration: "How long have you had this problem?",
      q_history: "Do you have any long-term conditions, like diabetes or high blood pressure?",
      q_medications: "Are you taking any medicines right now?",
      thanks: "Thank you. I am sending your details to the safety check now. Please wait.",
      emergency: "I heard something serious. Please stay here — staff have been alerted right now.",
      you_prefix: "You: ",
      no_answer: "(No answer — moving on.)",
      mic_unavailable: "(Microphone unavailable — please type instead.)",
      status_speaking: "Speaking…",
      status_listening: "Listening… ",
      status_preparing: "Getting ready…",
      status_sending: "Sending your details for safety check…",
      status_emergency: "⚠ Emergency sign detected — alerting staff now.",
      hint_name: "Say or type your name.",
      hint_age: "Age in years.",
      hint_complaint: "For example: fever, cough, pain.",
      hint_duration: "For example: two days, one week.",
      hint_yesno: "Say 'no' if none.",
      mode_label_prefix: "Language: ",
      mode_label_suffix: " — voice mode. Speak when I pause.",
    },
    hi: {
      locale: "hi-IN",
      intro: "नमस्ते। मैं आपसे कुछ छोटे सवाल पूछूंगा। मेरे रुकने के बाद जवाब दीजिए।",
      q_name: "नमस्ते, मैं आपका स्वास्थ्य सहायक हूँ। क्या आप अपना नाम बता सकते हैं?",
      q_age: "धन्यवाद। आपकी उम्र कितनी है?",
      q_complaint: "आज मुख्य समस्या क्या है?",
      q_duration: "यह समस्या कितने समय से है?",
      q_history: "क्या आपको मधुमेह या उच्च रक्तचाप जैसी दीर्घकालिक बीमारी है?",
      q_medications: "क्या आप अभी कोई दवा ले रहे हैं?",
      thanks: "धन्यवाद। मैं आपकी जानकारी सुरक्षा जाँच को भेज रहा हूँ। कृपया प्रतीक्षा करें।",
      emergency: "मैंने कुछ गंभीर सुना है। कृपया यहीं रुकिए — स्टाफ को अभी सूचित किया गया है।",
      you_prefix: "आप: ",
      no_answer: "(कोई जवाब नहीं — आगे बढ़ रहे हैं।)",
      mic_unavailable: "(माइक्रोफ़ोन उपलब्ध नहीं — कृपया टाइप करें।)",
      status_speaking: "बोल रहा हूँ…",
      status_listening: "सुन रहा हूँ… ",
      status_preparing: "तैयार हो रहा हूँ…",
      status_sending: "आपकी जानकारी सुरक्षा जाँच को भेज रहा हूँ…",
      status_emergency: "⚠ आपातकालीन संकेत — स्टाफ को अभी सूचित कर रहा हूँ।",
      hint_name: "अपना नाम बोलें या टाइप करें।",
      hint_age: "उम्र वर्षों में।",
      hint_complaint: "जैसे: बुखार, खांसी, दर्द।",
      hint_duration: "जैसे: दो दिन, एक हफ्ता।",
      hint_yesno: "'नहीं' कहें।",
      mode_label_prefix: "भाषा: ",
      mode_label_suffix: " — वॉइस मोड। मेरे रुकने पर बोलिए।",
    },
    te: {
      locale: "te-IN",
      intro: "నమస్కారం. నేను మీకు కొన్ని చిన్న ప్రశ్నలు అడుగుతాను. నేను మాట్లాడటం ఆపిన తర్వాత సమాధానం చెప్పండి.",
      q_name: "నమస్కారం, నేను మీ ఆరోగ్య సహాయకుడిని. మీ పేరు చెప్పగలరా?",
      q_age: "ధన్యవాదాలు. మీ వయస్సు ఎంత?",
      q_complaint: "ఈ రోజు ప్రధాన సమస్య ఏమిటి?",
      q_duration: "ఈ సమస్య ఎంత కాలంగా ఉంది?",
      q_history: "మీకు షుగర్ (మధుమేహం) లేదా రక్తపోటు వంటి దీర్ఘకాలిక సమస్యలు ఉన్నాయా?",
      q_medications: "మీరు ఇప్పుడు ఏవైనా మందులు తీసుకుంటున్నారా?",
      thanks: "ధన్యవాదాలు. మీ వివరాలను భద్రతా తనిఖీకి పంపుతున్నాను. దయచేసి వేచి ఉండండి.",
      emergency: "నేను తీవ్రమైన విషయం విన్నాను. దయచేసి ఇక్కడే ఉండండి — సిబ్బందికి ఇప్పుడే తెలియజేయబడింది.",
      you_prefix: "మీరు: ",
      no_answer: "(సమాధానం లేదు — కొనసాగుతున్నాం.)",
      mic_unavailable: "(మైక్రోఫోన్ అందుబాటులో లేదు — దయచేసి టైప్ చేయండి.)",
      status_speaking: "మాట్లాడుతున్నాను…",
      status_listening: "వింటున్నాను… ",
      status_preparing: "సిద్ధమవుతున్నాను…",
      status_sending: "మీ వివరాలను భద్రతా తనిఖీకి పంపుతున్నాను…",
      status_emergency: "⚠ అత్యవసర సంకేతం — సిబ్బందికి ఇప్పుడే తెలియజేస్తున్నాను.",
      hint_name: "మీ పేరు చెప్పండి లేదా టైప్ చేయండి.",
      hint_age: "సంవత్సరాలలో వయస్సు.",
      hint_complaint: "ఉదా: జ్వరం, దగ్గు, నొప్పి.",
      hint_duration: "ఉదా: రెండు రోజులు, ఒక వారం.",
      hint_yesno: "'లేదు' అని చెప్పండి.",
      mode_label_prefix: "భాష: ",
      mode_label_suffix: " — వాయిస్ మోడ్. నేను ఆపినప్పుడు మాట్లాడండి.",
    },
  };

  // ---------- LANGUAGE DETECTION (fixed) ----------
  // Priority: server-injected window.LIFELINE_LANG > localStorage > "en"
  let langKey = "en";
  if (window.LIFELINE_LANG && ["hi", "te", "en"].indexOf(window.LIFELINE_LANG) !== -1) {
    langKey = window.LIFELINE_LANG;
  } else {
    try {
      const saved = localStorage.getItem("lifeline_lang");
      if (saved === "hi" || saved === "te" || saved === "en") langKey = saved;
    } catch (e) {}
  }

  console.log("[AVATAR] langKey =", langKey,
              "| window.LIFELINE_LANG =", window.LIFELINE_LANG);

  const T = STRINGS[langKey] || STRINGS.en;
  const LANG_LOCALE = T.locale;

  // ---------- Voice availability check (improved) ----------
  function pickVoice() {
    if (!window.speechSynthesis) return null;
    const voices = window.speechSynthesis.getVoices() || [];
    const target = LANG_LOCALE.toLowerCase();      // "te-in"
    const prefix = target.split("-")[0];           // "te"

    // 1) exact locale
    let v = voices.find((x) => x.lang && x.lang.toLowerCase() === target);
    if (v) return v;
    // 2) any te-* locale
    v = voices.find((x) => x.lang && x.lang.toLowerCase().startsWith(prefix + "-"));
    if (v) return v;
    // 3) plain "te"
    v = voices.find((x) => x.lang && x.lang.toLowerCase() === prefix);
    if (v) return v;

    // 4) name-based hints
    const nameHints = {
      te: ["telugu", "shrut", "shruti", "mohan"],
      hi: ["hindi", "swara", "madhur", "hemant"],
      en: ["india", "neerja", "prabhat", "ravi"],
    };
    const hints = nameHints[prefix] || [];
    for (let i = 0; i < hints.length; i++) {
      v = voices.find((x) => x.name && x.name.toLowerCase().indexOf(hints[i]) !== -1);
      if (v) return v;
    }
    return null;
  }

  let chosenVoice = null;
  function refreshVoice() {
    chosenVoice = pickVoice();
    console.log("[AVATAR] refreshVoice →", {
      langKey: langKey,
      locale: LANG_LOCALE,
      chosenVoice: chosenVoice ? chosenVoice.name : "(none)",
      totalVoices: window.speechSynthesis ? window.speechSynthesis.getVoices().length : 0,
    });
    if (modeLabel) {
      const pretty = langKey === "te" ? "TELUGU" : (langKey === "hi" ? "HINDI" : "ENGLISH");
      modeLabel.textContent = T.mode_label_prefix + pretty + T.mode_label_suffix;
    }
  }
  if (window.speechSynthesis) {
    refreshVoice();
    window.speechSynthesis.onvoiceschanged = refreshVoice;
  }

  // ---------- Script ----------
  const SCRIPT = [
    { key: "name",        text: T.q_name,        hint: T.hint_name },
    { key: "age",         text: T.q_age,         hint: T.hint_age },
    { key: "complaint",   text: T.q_complaint,   hint: T.hint_complaint },
    { key: "duration",    text: T.q_duration,    hint: T.hint_duration },
    { key: "history",     text: T.q_history,     hint: T.hint_yesno },
    { key: "medications", text: T.q_medications, hint: T.hint_yesno },
  ];

  const EMERGENCY_KEYWORDS = [
    "chest pain", "chest tightness",
    "cannot breathe", "can't breathe", "cant breathe",
    "severe breathless", "gasping",
    "unconscious", "fainted", "not responding",
    "heavy bleeding", "bleeding heavily",
    "vomiting blood", "severe pain",
    "सीने में दर्द", "छाती में दर्द", "सांस नहीं", "साँस नहीं",
    "बेहोश", "खून बह", "तेज दर्द",
    "ఛాతీ నొప్పి", "గుండె నొప్పి", "శ్వాస ఆడటం లేదు", "శ్వాస తీసుకోలేను",
    "స్పృహ తప్ప", "రక్తం కారుతోంది", "తీవ్ర నొప్పి",
  ];

  const collected = {};
  let running = false;
  let typedResolver = null;

  function setState(state) { avatar.setAttribute("data-state", state); }
  function setStatus(text)  { if (statusEl) statusEl.textContent = text; }

  function bubble(text, who) {
    if (!transcript) return;
    const d = document.createElement("div");
    d.className = "chat-bubble " + (who || "bot");
    const p = document.createElement("p");
    p.textContent = text;
    d.appendChild(p);
    transcript.appendChild(d);
    transcript.scrollTop = transcript.scrollHeight;
  }

  // ---------- TTS ----------
  function speak(text) {
    return new Promise((resolve) => {
      if (!window.speechSynthesis) return resolve();
      try {
        window.speechSynthesis.cancel();
        const u = new SpeechSynthesisUtterance(text);
        u.lang = LANG_LOCALE;
        u.rate = 0.95;
        u.pitch = 1.0;
        if (chosenVoice) u.voice = chosenVoice;
        console.log("[TTS] speak →", {
          lang: u.lang,
          voice: u.voice ? u.voice.name : "(default)",
          text: text.slice(0, 40) + "…",
        });
        u.onend = resolve;
        u.onerror = resolve;
        window.speechSynthesis.speak(u);
      } catch (e) { resolve(); }
    });
  }

  // ---------- STT ----------
  function listenOnce(timeoutMs) {
    return new Promise((resolve, reject) => {
      const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
      if (!SR) return reject(new Error("no_stt"));
      const rec = new SR();
      rec.lang = LANG_LOCALE;
      rec.interimResults = false;
      rec.maxAlternatives = 1;
      let done = false;

      const timer = setTimeout(() => {
        try { rec.stop(); } catch (e) {}
        if (!done) { done = true; resolve(""); }
      }, timeoutMs || 9000);

      rec.onresult = (ev) => {
        clearTimeout(timer);
        if (done) return; done = true;
        resolve(ev.results[0][0].transcript || "");
      };
      rec.onerror = (ev) => {
        clearTimeout(timer);
        if (done) return; done = true;
        reject(new Error(ev.error || "speech_error"));
      };

      try { rec.start(); }
      catch (e) { clearTimeout(timer); if (!done) { done = true; reject(e); } }
    });
  }

  // ---------- Typing fallback ----------
  function waitForTyped() {
    return new Promise((resolve) => {
      if (!fallbackBox) return resolve("");
      fallbackBox.hidden = false;
      fallbackIn.value = "";
      fallbackIn.focus();
      typedResolver = (val) => {
        fallbackBox.hidden = true;
        typedResolver = null;
        resolve(val);
      };
    });
  }

  if (fallbackSend) {
    fallbackSend.addEventListener("click", () => {
      if (typedResolver) typedResolver((fallbackIn.value || "").trim());
    });
  }
  if (fallbackIn) {
    fallbackIn.addEventListener("keydown", (ev) => {
      if (ev.key === "Enter" && typedResolver) {
        ev.preventDefault();
        typedResolver((fallbackIn.value || "").trim());
      }
    });
  }

  function detectEmergency(text) {
    const t = (text || "").toLowerCase();
    for (let i = 0; i < EMERGENCY_KEYWORDS.length; i++) {
      if (t.indexOf(EMERGENCY_KEYWORDS[i].toLowerCase()) !== -1) return EMERGENCY_KEYWORDS[i];
    }
    return null;
  }

  async function escalateNow(reason) {
    setState("alarm");
    setStatus(T.status_emergency);
    bubble(reason, "alarm");
    await speak(T.emergency);
    submitToBackend(true);
  }

  function submitToBackend(forceEmergency) {
    const payload = {
      name: collected.name || "",
      age: collected.age || "",
      complaint: collected.complaint || "",
      duration: collected.duration || "",
      history: collected.history || "",
      medications: collected.medications || "",
      force_emergency: !!forceEmergency,
      transcript: JSON.stringify(collected),
      lang: langKey,
    };
    payloadIn.value = JSON.stringify(payload);
    submitForm.submit();
  }

  async function runConversation() {
    if (running) return;
    running = true;
    startBtn.style.display = "none";
    skipBtn.style.display = "inline-flex";

    setState("speaking");
    setStatus(T.status_speaking);
    await speak(T.intro);

    for (const q of SCRIPT) {
      setState("speaking");
      setStatus(T.status_speaking);
      bubble(q.text, "bot");
      await speak(q.text);

      setState("listening");
      setStatus(T.status_listening + (q.hint || ""));

      let answer = "";
      try {
        answer = await listenOnce(9000);
      } catch (err) {
        setState("idle");
        setStatus(T.mic_unavailable);
        bubble(T.mic_unavailable, "bot");
        answer = await waitForTyped();
      }

      answer = (answer || "").trim();

      if (answer) {
        collected[q.key] = answer;
        bubble(T.you_prefix + answer, "user");
      } else {
        collected[q.key] = "";
        bubble(T.no_answer, "system");
      }

      const hit = detectEmergency(answer);
      if (hit) {
        await escalateNow(reasonForEmergency(hit));
        return;
      }
    }

    setState("speaking");
    setStatus(T.status_sending);
    await speak(T.thanks);
    submitToBackend(false);
  }

  function reasonForEmergency(kw) {
    if (langKey === "hi") return "आपातकालीन शब्द मिला: " + kw;
    if (langKey === "te") return "అత్యవసర పదం కనుగొనబడింది: " + kw;
    return "Emergency keyword detected: " + kw;
  }

  // ---------- Buttons ----------
  if (startBtn) {
    startBtn.addEventListener("click", () => {
      try {
        const warm = new SpeechSynthesisUtterance(" ");
        warm.volume = 0;
        window.speechSynthesis.speak(warm);
      } catch (e) {}
      runConversation();
    });
  }

  if (skipBtn) {
    skipBtn.addEventListener("click", () => {
      if (typedResolver) typedResolver("");
      window.location.href = "/assistant";
    });
  }

  if (worseBtn) {
    worseBtn.addEventListener("click", () => {
      collected.complaint = (collected.complaint || "") + " | patient pressed 'getting worse'";
      escalateNow(reasonForEmergency("patient_pressed_worse"));
    });
  }
})();