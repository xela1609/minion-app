"""Avisos push (notificaciones en el móvil) con Web Push, gratis.

- El móvil se suscribe desde la página /avisos.html (botón «Activar avisos»).
- Las suscripciones se guardan en tu Google (Apps Script), porque Render gratis no tiene disco.
- Cada día, a la hora configurada, el servidor avisa de las fechas especiales de hoy.
Claves VAPID: variables VAPID_PRIVATE y VAPID_PUBLIC (ver GUIA_PUSH.md).
"""
import asyncio
import json
import logging
import os
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

import config
import google_calendar as gc

log = logging.getLogger("avisos")
ZONA = ZoneInfo(getattr(config, "ZONA_HORARIA", "Europe/Madrid"))
HORA_AVISO = int(os.environ.get("PUSH_HORA", getattr(config, "PUSH_HORA", 9)))
CONTACTO = os.environ.get("VAPID_CONTACTO", "mailto:avisos@example.com")
_subs_cache = []


def configurado():
    return bool(os.environ.get("VAPID_PRIVATE") and os.environ.get("VAPID_PUBLIC")
                and gc.configurado())


def clave_publica():
    return os.environ.get("VAPID_PUBLIC", "")


# ---------- suscripciones (guardadas en Google) ----------
async def guardar_suscripcion(sub):
    r = await asyncio.to_thread(gc._llamar, {"accion": "push_guardar", "sub": json.dumps(sub)})
    return r.get("total", 0)


async def leer_suscripciones(ultimo=None):
    p = {"accion": "push_leer"}
    if ultimo:
        p["ultimo"] = ultimo
    r = await asyncio.to_thread(gc._llamar, p)
    return r.get("subs", []), r.get("ultimo", "")


async def quitar_suscripcion(endpoint):
    await asyncio.to_thread(gc._llamar, {"accion": "push_quitar", "endpoint": endpoint})


# ---------- envío ----------
def _enviar_uno(sub, titulo, texto):
    from py_vapid import Vapid
    from pywebpush import webpush, WebPushException
    vapid = Vapid.from_raw(os.environ["VAPID_PRIVATE"].encode())
    datos = json.dumps({"titulo": titulo, "texto": texto, "url": "/"}, ensure_ascii=False)
    try:
        webpush(subscription_info=sub, data=datos, vapid_private_key=vapid,
                vapid_claims={"sub": CONTACTO}, ttl=3600 * 12)
        return "ok"
    except WebPushException as e:
        codigo = getattr(e.response, "status_code", None)
        log.warning("push falló (%s): %s", codigo, e)
        return "caducada" if codigo in (404, 410) else f"error {codigo}"
    except Exception as e:          # sin red, clave mal formada...
        log.warning("push falló: %s", e)
        return "error"


async def enviar_a_todos(titulo, texto):
    """Devuelve (enviados, fallos). Quita las suscripciones caducadas."""
    subs, _ = await leer_suscripciones()
    ok = fallos = 0
    for sub in subs:
        res = await asyncio.to_thread(_enviar_uno, sub, titulo, texto)
        if res == "ok":
            ok += 1
        else:
            fallos += 1
            if res == "caducada":
                await quitar_suscripcion(sub.get("endpoint", ""))
    return ok, fallos


# ---------- qué avisar hoy ----------
async def avisos_de(dia):
    """Textos de aviso para un día: fechas de config.py + fechas especiales creadas en Google."""
    textos, vistos = [], set()
    for f in getattr(config, "FECHAS", []):
        if f["dia"] == dia.day and f["mes"] == dia.month:
            vistos.add(f["nombre"].lower())
            textos.append(f.get("mensaje") or f"Hoy es {f['nombre']}")
    if gc.configurado():
        try:
            for e in await gc.listar_rango(dia, dia):
                if e.get("especial") and e["titulo"].lower() not in vistos:
                    textos.append(f"Hoy es {e['titulo']}")
        except gc.ErrorCalendario as e:
            log.warning("No pude leer Google para los avisos: %s", e)
    return textos


async def revisar_y_avisar():
    ahora = datetime.now(ZONA)
    if not (HORA_AVISO <= ahora.hour < HORA_AVISO + 3):
        return
    hoy = ahora.date().isoformat()
    _, ultimo = await leer_suscripciones()
    if ultimo == hoy:
        return
    _, _ = await leer_suscripciones(ultimo=hoy)     # marca el día como hecho antes de enviar
    for texto in await avisos_de(ahora.date()):
        await enviar_a_todos(config.NOMBRE_APP, texto)


async def bucle_diario():
    await asyncio.sleep(20)
    while True:
        try:
            if configurado():
                await revisar_y_avisar()
        except Exception as e:      # el bucle nunca debe morir
            log.warning("Error en los avisos: %s", e)
        await asyncio.sleep(600)
