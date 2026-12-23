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

  // ---- Oído: reconocimiento de voz (modo conversación) ----
  var Reconocimiento = window.SpeechRecognition || window.webkitSpeechRecognition;
  var rec = null, escuchando = false, arrancando = false, hablando = 0, ultimoId = "";

  function mandar(datos) {
    datos.id = ultimoId;
    try {
      fetch("/api/voz/oido", { method: "POST", headers: { "Content-Type": "application/json" },
                               body: JSON.stringify(datos) }).catch(function () {});
    } catch (e) {}
  }

  function pararEscucha() {
    if (rec) { try { rec.abort(); } catch (e) {} }
    escuchando = false; arrancando = false;
  }

  function empezarEscucha(idioma) {
    if (escuchando || arrancando || hablando > 0) return;
    if (!Reconocimiento) { mandar({ error: "no-soportado" }); return; }
    arrancando = true;
    rec = new Reconocimiento();
    rec.lang = idioma || "es-ES";
    rec.interimResults = false;
    rec.continuous = false;
    rec.maxAlternatives = 1;
    rec.onstart = function () { escuchando = true; arrancando = false; mandar({ estado: "escuchando" }); };
    rec.onresult = function (ev) {
      var r = ev.results[ev.results.length - 1];
      var t = r && r[0] && r[0].transcript ? r[0].transcript.trim() : "";
      if (t) mandar({ texto: t });
    };
    rec.onerror = function (ev) {
      arrancando = false;
      if (ev.error === "no-speech" || ev.error === "aborted") return;   // silencio: se reintenta
      mandar({ error: ev.error || "error" });
    };
    rec.onend = function () { escuchando = false; arrancando = false; mandar({ estado: "quieto" }); };
    try { rec.start(); } catch (e) { arrancando = false; mandar({ error: "no-arranca" }); }
  }

  // ---- Voz: leer en voz alta ----
  function decir(texto, datos) {
    pararEscucha();                       // Bob no debe oírse a sí mismo
    var u = new SpeechSynthesisUtterance(texto);
    u.lang = datos.idioma || "es-ES";
    var voz = elegirVoz(u.lang);
    if (voz) u.voice = voz;
    u.pitch = Math.max(0.1, Math.min(2, datos.tono || 1.8));       // agudo, como un Minion
    u.rate = Math.max(0.5, Math.min(2, datos.velocidad || 1.1));
    hablando++;
    var fin = function () { hablando = Math.max(0, hablando - 1); };
    u.onend = fin; u.onerror = fin;
    sintesis.speak(u);
  }

  var ocupado = false;
  function preguntar() {
    if (ocupado || document.hidden || !desbloqueado) return;
    var id = idDispositivo();
    if (!id) return;
    ultimoId = id;
    ocupado = true;
    fetch("/api/voz/pendiente?id=" + encodeURIComponent(id), { cache: "no-store" })
      .then(function (r) { return r.ok ? r.json() : null; })
      .then(function (d) {
        if (!d) return;
        (d.dichos || []).forEach(function (t) { decir(t, d); });
        if (d.conversacion) empezarEscucha(d.idioma);
        else if (escuchando || arrancando) pararEscucha();
      })
      .catch(function () {})
      .then(function () { ocupado = false; });
  }
  setInterval(preguntar, 1500);
  if (sintesis.onvoiceschanged !== undefined) sintesis.onvoiceschanged = function () {};
})();
