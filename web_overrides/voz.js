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

  // Reproductor único (la voz neuronal llega como mp3). En iPhone hay que "desbloquearlo" con un toque.
  var reproductor = new Audio();
  reproductor.preload = "auto";
  var SILENCIO = "data:audio/wav;base64,UklGRiQAAABXQVZFZm10IBAAAAABAAEAQB8AAEAfAAABAAgAZGF0YQAAAAA=";

  // iPhone/Safari solo deja hablar después de un toque del usuario: se "desbloquea" con el primero
  function desbloquear() {
    if (desbloqueado) return;
    desbloqueado = true;
    try { var u = new SpeechSynthesisUtterance(" "); u.volume = 0; sintesis.speak(u); } catch (e) {}
    try { reproductor.src = SILENCIO; var p = reproductor.play(); if (p && p.catch) p.catch(function () {}); } catch (e) {}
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
  var fila = [], reproduciendo = false;

  function leerConVozMovil(texto, datos, listo) {
    var u = new SpeechSynthesisUtterance(texto);
    u.lang = datos.idioma || "es-ES";
    var voz = elegirVoz(u.lang);
    if (voz) u.voice = voz;
    u.pitch = Math.max(0.1, Math.min(2, datos.tono || 1.1));
    u.rate = Math.max(0.5, Math.min(2, datos.velocidad || 1.05));
    u.onend = listo; u.onerror = listo;
    sintesis.speak(u);
  }

  function leerItem(item, datos, listo) {
    var acabado = false;
    function fin() { if (acabado) return; acabado = true; clearTimeout(seguro); listo(); }
    var seguro = setTimeout(fin, 60000);              // por si algo se cuelga
    function respaldo() {                             // la voz neuronal falló: voz del móvil
      if (acabado) return;
      reproductor.onended = reproductor.onerror = null;
      leerConVozMovil(item.texto, datos, fin);
    }
    if (datos.neuronal && item.audio) {
      reproductor.onended = fin;
      reproductor.onerror = respaldo;
      reproductor.src = "/api/voz/audio?k=" + encodeURIComponent(item.audio);
      var p = reproductor.play();
      if (p && p.catch) p.catch(respaldo);
    } else {
      leerConVozMovil(item.texto, datos, fin);
    }
  }

  function siguiente(datos) {
    if (reproduciendo) return;
    var item = fila.shift();
    if (!item) { hablando = 0; return; }
    reproduciendo = true; hablando = fila.length + 1;
    pararEscucha();                                   // Bob no debe oírse a sí mismo
    leerItem(item, datos, function () { reproduciendo = false; siguiente(datos); });
  }

  function decir(item, datos) {
    if (typeof item === "string") item = { texto: item, audio: "" };
    fila.push(item);
    hablando = fila.length + (reproduciendo ? 1 : 0);
    siguiente(datos);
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
