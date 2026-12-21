// Voz de Bob: lee en voz alta, con la voz del móvil y el tono subido, lo que el servidor le encola.
(function () {
  "use strict";
  var sintesis = window.speechSynthesis;
  if (!sintesis || typeof SpeechSynthesisUtterance === "undefined") return;   // navegador sin voz

  var CLAVE = "minion_voz_id_v1";   // la guarda la app (Flet añade "flutter." delante en la web)
  var desbloqueado = false;

  function idDispositivo() {
    var claves = ["flutter." + CLAVE, CLAVE];
    for (var i = 0; i < claves.length; i++) {
      try {
        var v = localStorage.getItem(claves[i]);
        if (!v) continue;
        try { v = JSON.parse(v); } catch (e) {}
        if (v && typeof v === "string") return v;
      } catch (e) {}
    }
    return "";
  }

  // iPhone/Safari solo deja hablar después de un toque del usuario: se "desbloquea" con el primero
  function desbloquear() {
    if (desbloqueado) return;
    desbloqueado = true;
    try { var u = new SpeechSynthesisUtterance(" "); u.volume = 0; sintesis.speak(u); } catch (e) {}
  }
  ["pointerdown", "touchend", "click", "keydown"].forEach(function (ev) {
    window.addEventListener(ev, desbloquear, { once: true, passive: true, capture: true });
  });

  function elegirVoz(idioma) {
    var voces = sintesis.getVoices() || [], base = idioma.split("-")[0].toLowerCase();
    var exacta = voces.filter(function (v) { return v.lang && v.lang.toLowerCase().replace("_", "-") === idioma.toLowerCase(); });
    var parecida = voces.filter(function (v) { return v.lang && v.lang.toLowerCase().indexOf(base) === 0; });
    return (exacta[0] || parecida[0] || null);
  }

  function decir(texto, datos) {
    var u = new SpeechSynthesisUtterance(texto);
    u.lang = datos.idioma || "es-ES";
    var voz = elegirVoz(u.lang);
    if (voz) u.voice = voz;
    u.pitch = Math.max(0.1, Math.min(2, datos.tono || 1.8));       // agudo, como un Minion
    u.rate = Math.max(0.5, Math.min(2, datos.velocidad || 1.1));
    sintesis.speak(u);
  }

  var ocupado = false;
  function preguntar() {
    if (ocupado || document.hidden || !desbloqueado) return;
    var id = idDispositivo();
    if (!id) return;
    ocupado = true;
    fetch("/api/voz/pendiente?id=" + encodeURIComponent(id), { cache: "no-store" })
      .then(function (r) { return r.ok ? r.json() : null; })
      .then(function (d) {
        if (!d || !d.dichos) return;
        d.dichos.forEach(function (t) { decir(t, d); });
      })
      .catch(function () {})
      .then(function () { ocupado = false; });
  }
  setInterval(preguntar, 1500);
  if (sintesis.onvoiceschanged !== undefined) sintesis.onvoiceschanged = function () {};
})();
