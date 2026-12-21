"""Voz de Bob. El servidor deja las frases en una cola y un pequeño script de la página
(web_overrides/voz.js) las lee con la voz del propio móvil, con el tono subido, como un Minion.

Flet no puede hablar por sí solo, así que el puente es este: Python -> cola -> la página pregunta
cada segundo y medio «¿hay algo que decir?» -> lo lee. Cada móvil tiene su propio identificador.
"""
import re
import time

import config

_cola = {}                     # id de dispositivo -> [(hora, texto)]
_CADUCA = 60                   # una frase que nadie recogió en un minuto se descarta
_MAX = 12
_SIN_ADORNOS = re.compile("[\U00010000-\U0010ffff\u2600-\u27bf\u2b50\ufe0f\u200d*_#`~]")


def limpiar(texto):
    """Quita emojis y marcas de formato (que el móvil leería en voz alta) y recorta."""
    texto = _SIN_ADORNOS.sub("", texto or "")
    texto = re.sub(r"\s+", " ", texto).strip()
    return texto[:400]


def hablar(dispositivo, texto):
    texto = limpiar(texto)
    if not dispositivo or not texto:
        return
    cola = _cola.setdefault(dispositivo, [])
    cola.append((time.time(), texto))
    del cola[:-_MAX]


def pendientes(dispositivo):
    """Frases por decir (y las vacía)."""
    ahora = time.time()
    cola = _cola.pop(dispositivo, [])
    return {
        "dichos": [t for h, t in cola if ahora - h <= _CADUCA],
        "tono": float(getattr(config, "VOZ_TONO", 1.8)),
        "velocidad": float(getattr(config, "VOZ_VELOCIDAD", 1.12)),
        "idioma": getattr(config, "VOZ_IDIOMA", "es-ES"),
    }
