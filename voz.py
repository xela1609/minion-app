"""Voz de Bob. El servidor deja las frases en una cola y un pequeño script de la página
(web_overrides/voz.js) las lee con la voz del propio móvil, con el tono subido, como un Minion.

Flet no puede hablar por sí solo, así que el puente es este: Python -> cola -> la página pregunta
cada segundo y medio «¿hay algo que decir?» -> lo lee. Cada móvil tiene su propio identificador.
"""
import re
import time

import config

_cola = {}                     # id de dispositivo -> [(hora, texto)]
_conversando = {}              # id -> True si está activa la conversación por voz
_oido = {}                     # id -> textos que ella ha dicho y aún no se han leído
_escuchando = {}               # id -> True mientras el móvil tiene el micrófono abierto
_fallo = {}                    # id -> motivo del último error del micrófono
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


def hablar(dispositivo, texto):
    texto = limpiar(texto)
    if not dispositivo or not texto:
        return
    cola = _cola.setdefault(dispositivo, [])
    cola.append((time.time(), texto))
    del cola[:-_MAX]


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
        "dichos": [t for h, t in cola if ahora - h <= _CADUCA],
        "tono": float(getattr(config, "VOZ_TONO", 1.8)),
        "velocidad": float(getattr(config, "VOZ_VELOCIDAD", 1.12)),
        "idioma": getattr(config, "VOZ_IDIOMA", "es-ES"),
        "conversacion": _conversando.get(dispositivo, False),
    }
