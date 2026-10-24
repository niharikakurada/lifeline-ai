/* On-screen virtual keyboard with English, Hindi, Telugu layouts.
   - Auto-opens on text field focus on kiosk pages (/patient/new, /assistant, /avatar)
   - Language tabs at the top; remembers last used
   - Floating toggle button (bottom-right) on every page
   - Works with input[type=text|number|search] and textarea
*/
(function () {
  "use strict";

  const AUTO_PAGES = ["/patient/new", "/assistant", "/avatar"];
  const shouldAutoShow = AUTO_PAGES.some((p) => window.location.pathname.startsWith(p));

  // ---------- Layouts ----------
  const NUMBER_ROW = ["1","2","3","4","5","6","7","8","9","0",".",","];

  const LAYOUTS = {
    en: {
      label: "A",
      rows: [
        NUMBER_ROW,
        ["q","w","e","r","t","y","u","i","o","p"],
        ["a","s","d","f","g","h","j","k","l"],
        ["z","x","c","v","b","n","m","-","'"],
      ],
    },
    hi: {
      label: "अ",
      rows: [
        NUMBER_ROW,
        ["अ","आ","इ","ई","उ","ऊ","ए","ऐ","ओ","औ"],
        ["ा","ि","ी","ु","ू","े","ै","ो","ौ","ं"],
        ["क","ख","ग","घ","ङ","च","छ","ज","झ","ञ"],
        ["ट","ठ","ड","ढ","ण","त","थ","द","ध","न"],
        ["प","फ","ब","भ","म","य","र","ल","व","श"],
        ["ष","स","ह","ळ","क्ष","त्र","ज्ञ","श्र","्","़"],
      ],
    },
    te: {
      label: "అ",
      rows: [
        NUMBER_ROW,
        ["అ","ఆ","ఇ","ఈ","ఉ","ఊ","ఋ","ఎ","ఏ","ఐ","ఒ","ఓ","ఔ"],
        ["ా","ి","ీ","ు","ూ","ృ","ె","ే","ై","ొ","ో","ౌ","ం"],
        ["క","ఖ","గ","ఘ","ఙ","చ","ఛ","జ","ఝ","ఞ","ట"],
        ["ఠ","డ","ఢ","ణ","త","థ","ద","ధ","న","ప","ఫ"],
        ["బ","భ","మ","య","ర","ల","వ","శ","ష","స","హ"],
        ["ళ","క్ష","ఱ","్","ఁ","ః","ౘ","ౙ"],
      ],
    },
  };

  // ---------- State ----------
  const LANG_KEY = "lifeline_lang";
  const VK_LANG_KEY = "lifeline_vk_lang";

  let currentLang =
    window.LIFELINE_LANG ||
    localStorage.getItem(VK_LANG_KEY) ||
    localStorage.getItem(LANG_KEY) ||
    "en";
  if (!LAYOUTS[currentLang]) currentLang = "en";

  let activeField = null;
  let wrap = null;

  // ---------- Build DOM ----------
  function build() {
    wrap = document.createElement("div");
    wrap.id = "vk-wrap";
    wrap.className = "vk-wrap";
    wrap.hidden = true;
    wrap.setAttribute("role", "region");
    wrap.setAttribute("aria-label", "On-screen keyboard");

    // Header: language tabs + close button
    const head = document.createElement("div");
    head.className = "vk-head";

    const tabs = document.createElement("div");
    tabs.className = "vk-tabs";
    ["en", "hi", "te"].forEach((code) => {
      const b = document.createElement("button");
      b.type = "button";
      b.className = "vk-tab";
      b.dataset.lang = code;
      b.textContent = LAYOUTS[code].label;
      b.addEventListener("click", () => switchLang(code));
      tabs.appendChild(b);
    });

    const closeBtn = document.createElement("button");
    closeBtn.type = "button";
    closeBtn.className = "vk-close";
    closeBtn.textContent = "✕";
    closeBtn.setAttribute("aria-label", "Close keyboard");
    closeBtn.addEventListener("click", hide);

    head.appendChild(tabs);
    head.appendChild(closeBtn);

    const body = document.createElement("div");
    body.className = "vk-body";

    wrap.appendChild(head);
    wrap.appendChild(body);
    document.body.appendChild(wrap);

    renderKeys();

    // Floating toggle button
    const toggle = document.createElement("button");
    toggle.type = "button";
    toggle.id = "vk-toggle";
    toggle.className = "vk-toggle";
    toggle.setAttribute("aria-label", "Open keyboard");
    toggle.textContent = "⌨";
    toggle.addEventListener("click", () => {
      if (wrap.hidden) {
        // If no field is active, focus the first visible text field
        if (!activeField) {
          const first = document.querySelector(
            'input[type="text"], input[type="number"], input[type="search"], textarea'
          );
          if (first) first.focus();
        }
        show(activeField);
      } else {
        hide();
      }
    });
    document.body.appendChild(toggle);
  }

  function renderKeys() {
    const body = wrap.querySelector(".vk-body");
    body.innerHTML = "";
    const layout = LAYOUTS[currentLang];

    layout.rows.forEach((row) => {
      const r = document.createElement("div");
      r.className = "vk-row";
      row.forEach((ch) => {
        const k = document.createElement("button");
        k.type = "button";
        k.className = "vk-key";
        k.textContent = ch;
        k.addEventListener("click", () => {
          insertChar(ch);
          if (activeField) activeField.focus();
        });
        r.appendChild(k);
      });
      body.appendChild(r);
    });

    // Bottom row
    const bottom = document.createElement("div");
    bottom.className = "vk-row vk-bottom";

    const space = document.createElement("button");
    space.type = "button";
    space.className = "vk-key vk-key-space";
    space.textContent = "Space";
    space.addEventListener("click", () => {
      insertChar(" ");
      if (activeField) activeField.focus();
    });

    const back = document.createElement("button");
    back.type = "button";
    back.className = "vk-key vk-key-back";
    back.textContent = "⌫";
    back.setAttribute("aria-label", "Backspace");
    back.addEventListener("click", () => {
      backspace();
      if (activeField) activeField.focus();
    });

    const enter = document.createElement("button");
    enter.type = "button";
    enter.className = "vk-key vk-key-enter";
    enter.textContent = "⏎ Enter";
    enter.addEventListener("click", () => {
      if (activeField) {
        activeField.dispatchEvent(new KeyboardEvent("keydown", { key: "Enter", bubbles: true }));
        activeField.dispatchEvent(new KeyboardEvent("keyup", { key: "Enter", bubbles: true }));
      }
    });

    bottom.appendChild(space);
    bottom.appendChild(back);
    bottom.appendChild(enter);
    body.appendChild(bottom);

    // Highlight active tab
    wrap.querySelectorAll(".vk-tab").forEach((t) => {
      t.classList.toggle("active", t.dataset.lang === currentLang);
    });
  }

  function switchLang(code) {
    if (!LAYOUTS[code]) return;
    currentLang = code;
    try { localStorage.setItem(VK_LANG_KEY, code); } catch (e) {}
    renderKeys();
    if (activeField) activeField.focus();
  }

  // ---------- Typing ----------
  function insertChar(ch) {
    if (!activeField) return;
    const el = activeField;
    const start = el.selectionStart != null ? el.selectionStart : (el.value || "").length;
    const end = el.selectionEnd != null ? el.selectionEnd : (el.value || "").length;
    const val = el.value || "";
    el.value = val.slice(0, start) + ch + val.slice(end);
    const pos = start + ch.length;
    try { el.setSelectionRange(pos, pos); } catch (e) {}
    el.dispatchEvent(new Event("input", { bubbles: true }));
  }

  function backspace() {
    if (!activeField) return;
    const el = activeField;
    const start = el.selectionStart != null ? el.selectionStart : (el.value || "").length;
    const end = el.selectionEnd != null ? el.selectionEnd : (el.value || "").length;
    const val = el.value || "";
    if (start === end && start > 0) {
      el.value = val.slice(0, start - 1) + val.slice(end);
      try { el.setSelectionRange(start - 1, start - 1); } catch (e) {}
    } else {
      el.value = val.slice(0, start) + val.slice(end);
      try { el.setSelectionRange(start, start); } catch (e) {}
    }
    el.dispatchEvent(new Event("input", { bubbles: true }));
  }

  // ---------- Show / Hide ----------
  function show(field) {
    if (!wrap) build();
    if (field) activeField = field;
    wrap.hidden = false;
    document.body.classList.add("vk-open");
  }

  function hide() {
    if (wrap) wrap.hidden = true;
    document.body.classList.remove("vk-open");
    // Keep activeField so re-open returns to it
  }

  // ---------- Attach ----------
  function attach() {
    const fields = document.querySelectorAll(
      'input[type="text"], input[type="number"], input[type="search"], textarea'
    );
    fields.forEach((f) => {
      if (f.dataset.vkAttached === "1") return;
      f.dataset.vkAttached = "1";
      f.addEventListener("focus", () => {
        activeField = f;
        if (shouldAutoShow) show(f);
      });
      // Prevent iOS from scrolling weirdly
      f.setAttribute("autocomplete", f.getAttribute("autocomplete") || "off");
    });
  }

  // ---------- Boot ----------
  function boot() {
    if (!wrap) build();
    // build() creates the toggle button; ensure it exists on every page
    attach();

    // Observe DOM for new fields (e.g. dynamically shown fallback input)
    const mo = new MutationObserver(() => attach());
    mo.observe(document.body, { childList: true, subtree: true });
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", boot);
  } else {
    boot();
  }

  // Expose for debugging / programmatic control
  window.VirtualKeyboard = { show, hide, switchLang };
})();