"""Voz de Bob. El servidor deja las frases en una cola y un pequeño script de la página
(web_overrides/voz.js) las lee con la voz del propio móvil, con el tono subido, como un Minion.

Flet no puede hablar por sí solo, así que el puente es este: Python -> cola -> la página pregunta
cada segundo y medio «¿hay algo que decir?» -> lo lee. Cada móvil tiene su propio identificador.
"""
import asyncio
import json
import urllib.error
import urllib.request
from datetime import date
import hashlib
import logging
import re
import time
from collections import OrderedDict

import config

log = logging.getLogger("voz")

_cola = {}                     # id de dispositivo -> [(hora, texto)]
_conversando = {}              # id -> True si está activa la conversación por voz
_oido = {}                     # id -> textos que ella ha dicho y aún no se han leído
_escuchando = {}               # id -> True mientras el móvil tiene el micrófono abierto
_fallo = {}                    # id -> motivo del último error del micrófono
_textos = OrderedDict()        # clave -> texto (para pedir su audio)
_audios = OrderedDict()        # clave -> bytes mp3 ya generado
_tareas = {}                   # clave -> tarea que está generando el audio
_fallos_seguidos = 0
_pausa_hasta = 0.0             # si la voz neuronal falla varias veces seguidas, se aparca un rato
_MAX_AUDIOS = 80
_CADUCA = 60                   # una frase que nadie recogió en un minuto se descarta
_MAX = 12
_SIN_ADORNOS = re.compile("[\U00010000-\U0010ffff\u2600-\u27bf\u2b50\ufe0f\u200d*_#`~]")


_ACCION = re.compile(r"\*[^*]{1,60}\*")                     # *se ríe*, *suspira*...
_SIN_VOCALES = re.compile(r"\b[bcdfghjklmnñpqrstvwxz]{2,}\b", re.I)   # Zzz, mmm, brr, shh, xD...
_LETRAS_REPETIDAS = re.compile(r"([A-Za-zÁÉÍÓÚÜÑáéíóúüñ])\1{2,}")      # holaaa, noooo, Papoiii
_PUNTOS = re.compile(r"\.{2,}|…")


def limpiar(texto):
    """Prepara el texto para que suene natural al leerlo en voz alta.

    - Quita emojis, marcas de formato y gestos entre asteriscos (*se ríe*).
    - Quita sonidos sin vocales (Zzz, mmm, shh, xD): leídos tal cual suenan raro.
    - Una letra repetida 3 o más veces se queda en una (holaaa -> hola, Papoiii -> Papoi).
    - Los puntos suspensivos pasan a ser una pausa corta y los paréntesis se quitan.
    """
    t = texto or ""
    t = _ACCION.sub(" ", t)
    t = _SIN_ADORNOS.sub("", t)
    t = _SIN_VOCALES.sub(" ", t)
    t = _LETRAS_REPETIDAS.sub(r"\1", t)
    t = t.replace("(", ", ").replace(")", ", ")
    t = _PUNTOS.sub(", ", t)
    t = re.sub(r"\s+", " ", t)
    t = re.sub(r"(\s*[,;:])+(\s*[,;:])", r"\2", t)             # comas seguidas
    t = re.sub(r"\s+([,.;:!?])", r"\1", t).strip(" ,;:-")
    if not re.search(r"[A-Za-zÁÉÍÓÚÜÑáéíóúüñ0-9]", t):
        return ""
    return t[:400]


def neuronal_activo():
    return bool(getattr(config, "VOZ_NEURAL", True)) and time.time() >= _pausa_hasta


def _clave(texto):
    voz_n = getattr(config, "VOZ_NEURAL_VOZ", "es-ES-AlvaroNeural")
    return hashlib.sha1(f"{voz_n}|{texto}".encode("utf-8")).hexdigest()[:20]


async def _generar(clave, texto):
    """Genera el mp3 con edge-tts. Devuelve bytes o None si falla."""
    global _fallos_seguidos, _pausa_hasta
    try:
        import edge_tts
        comunicar = edge_tts.Communicate(
            texto, getattr(config, "VOZ_NEURAL_VOZ", "es-ES-AlvaroNeural"),
            rate=getattr(config, "VOZ_NEURAL_VELOCIDAD", "+0%"),
            pitch=getattr(config, "VOZ_NEURAL_TONO", "+0Hz"))

        async def juntar():
            trozos = []
            async for c in comunicar.stream():
                if c.get("type") == "audio":
                    trozos.append(c["data"])
            return b"".join(trozos)

        datos = await asyncio.wait_for(juntar(), timeout=20)
        if not datos:
            raise RuntimeError("audio vacío")
        _fallos_seguidos = 0
        _audios[clave] = datos
        while len(_audios) > _MAX_AUDIOS:
            _audios.popitem(last=False)
        return datos
    except Exception as e:
        _fallos_seguidos += 1
        log.warning("voz neuronal falló (%s): %s", _fallos_seguidos, e)
        if _fallos_seguidos >= 3:
            _pausa_hasta = time.time() + 600      # 10 minutos con la voz del móvil
            _fallos_seguidos = 0
        return None
    finally:
        _tareas.pop(clave, None)


async def audio(clave):
    """mp3 de una frase (la genera si hace falta). None si no se pudo."""
    if clave in _audios:
        _audios.move_to_end(clave)
        return _audios[clave]
    texto = _textos.get(clave)
    if not texto:
        return None
    tarea = _tareas.get(clave)
    if tarea is None:
        tarea = _tareas[clave] = asyncio.ensure_future(_generar(clave, texto))
    return await asyncio.shield(tarea)


def hablar(dispositivo, texto):
    texto = limpiar(texto)
    if not dispositivo or not texto:
        return
    clave = _clave(texto)
    _textos[clave] = texto
    while len(_textos) > 200:
        _textos.popitem(last=False)
    cola = _cola.setdefault(dispositivo, [])
    cola.append((time.time(), texto, clave))
    del cola[:-_MAX]
    if neuronal_activo() and clave not in _audios and clave not in _tareas:
        try:                                       # empieza a generar el audio ya, para que esté listo
            _tareas[clave] = asyncio.get_running_loop().create_task(_generar(clave, texto))
        except RuntimeError:
            pass


def conversacion(dispositivo, activa):
    """Activa o desactiva el modo conversación de ese móvil."""
    _conversando[dispositivo] = bool(activa)
    if not activa:
        _oido.pop(dispositivo, None)
        _escuchando.pop(dispositivo, None)
    else:
        _fallo.pop(dispositivo, None)


def recibir(dispositivo, texto="", estado="", error=""):
    """Lo que manda el móvil: lo que ella dijo, si el micro está abierto o un error."""
    if texto:
        _oido.setdefault(dispositivo, []).append(texto.strip()[:500])
    if estado:
        _escuchando[dispositivo] = estado == "escuchando"
    if error:
        _fallo[dispositivo] = error


def tomar_oido(dispositivo):
    return _oido.pop(dispositivo, [])


def esta_escuchando(dispositivo):
    return _escuchando.get(dispositivo, False)


def tomar_fallo(dispositivo):
    return _fallo.pop(dispositivo, "")


def pendientes(dispositivo):
    """Frases por decir (y las vacía)."""
    ahora = time.time()
    cola = _cola.pop(dispositivo, [])
    return {
        # "dichos" sigue siendo una lista de textos (compatible con cualquier voz.js, vieja o nueva);
        # las claves de sus audios van aparte, en el mismo orden.
        "dichos": [t for h, t, k in cola if ahora - h <= _CADUCA],
        "audios": [k for h, t, k in cola if ahora - h <= _CADUCA],
        "neuronal": neuronal_activo(),
        "tono": float(getattr(config, "VOZ_TONO", 1.8)),
        "velocidad": float(getattr(config, "VOZ_VELOCIDAD", 1.12)),
        "idioma": getattr(config, "VOZ_IDIOMA", "es-ES"),
        "voz_movil": getattr(config, "VOZ_MOVIL_NOMBRE", ""),
        "conversacion": _conversando.get(dispositivo, False),
    }


_RE_VOZ = re.compile(r"^[a-z]{2}-[A-Z]{2}-[A-Za-z]+Neural$")
_RE_TONO = re.compile(r"^[+-]\d{1,3}Hz$")
_RE_VEL = re.compile(r"^[+-]\d{1,3}%$")


async def probar(motor, texto, voz_edge="", tono="", velocidad=""):
    """Prueba aislada de edge-tts, con ajustes opcionales. Devuelve (bytes|None, mensaje)."""
    texto = limpiar(texto) or "Hola Brujita, soy Bob. ¿Me oyes bien?"
    try:
        import edge_tts
        voz_edge = voz_edge if _RE_VOZ.match(voz_edge or "") else getattr(config, "VOZ_NEURAL_VOZ", "es-ES-AlvaroNeural")
        tono = tono if _RE_TONO.match(tono or "") else getattr(config, "VOZ_NEURAL_TONO", "+0Hz")
        velocidad = velocidad if _RE_VEL.match(velocidad or "") else getattr(config, "VOZ_NEURAL_VELOCIDAD", "+0%")
        comunicar = edge_tts.Communicate(texto, voz_edge, rate=velocidad, pitch=tono)
        trozos = []
        async for c in comunicar.stream():
            if c.get("type") == "audio":
                trozos.append(c["data"])
        datos = b"".join(trozos)
        return (datos or None), ("ok" if datos else "audio vacío")
    except Exception as e:
        return None, f"{type(e).__name__}: {e}"
