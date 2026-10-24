/* Web Speech API wrapper with graceful fallback.
   Exposes:
     Voice.speak(text)
     Voice.listen(onResult, onError)
     Voice.supported -> {tts: bool, stt: bool}
*/
(function () {
  const synth = window.speechSynthesis;
  const SR = window.SpeechRecognition || window.webkitSpeechRecognition;

  const ttsSupported = !!synth;
  const sttSupported = !!SR;

  const Voice = {
    supported: { tts: ttsSupported, stt: sttSupported },

    speak(text) {
      if (!ttsSupported || !text) return false;
      try {
        synth.cancel();
        const u = new SpeechSynthesisUtterance(text);
        u.rate = 0.95; u.pitch = 1.0; u.lang = "en-IN";
        synth.speak(u);
        return true;
      } catch (e) {
        console.warn("TTS failed", e);
        return false;
      }
    },

    listen(onResult, onError) {
      if (!sttSupported) {
        if (onError) onError("Speech recognition not supported by this browser.");
        return null;
      }
      const rec = new SR();
      rec.lang = "en-IN";
      rec.interimResults = false;
      rec.maxAlternatives = 1;
      rec.onresult = (ev) => {
        const text = ev.results[0][0].transcript;
        if (onResult) onResult(text);
      };
      rec.onerror = (ev) => { if (onError) onError(ev.error || "speech_error"); };
      try { rec.start(); } catch (e) { if (onError) onError(String(e)); }
      return rec;
    },
  };

  window.Voice = Voice;
})();