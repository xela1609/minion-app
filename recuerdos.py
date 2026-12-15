"""Álbum «Recuerdos»: fotos de una carpeta PRIVADA de tu Google Drive (vía tu Apps Script).

La foto no se comparte con nadie: el servidor la pide al script con tu clave, la reduce y se la
enseña a la app. Render gratis no tiene disco, así que se guarda un poco en memoria mientras corre.
"""
import asyncio
import base64
import io
import random
from collections import OrderedDict
from datetime import date

import google_calendar as gc

_cache = OrderedDict()          # (id, tamaño) -> bytes JPEG
_MAX_CACHE = 80
TAMANOS = {"mini": 360, "medio": 640, "grande": 1100}
MAXIMO_DIA = 10


def configurado():
    return gc.configurado()


def foto_desde_script(item):
    try:
        fecha = date.fromisoformat(str(item.get("fecha", "")))
    except ValueError:
        return None
    if not item.get("id"):
        return None
    return {"id": item["id"], "fecha": fecha, "pie": (item.get("pie") or "").strip(),
            "fav": bool(item.get("fav"))}


async def listar():
    r = await asyncio.to_thread(gc._llamar, {"accion": "recuerdos"})
    fotos = [foto_desde_script(i) for i in r.get("fotos", [])]
    fotos = [f for f in fotos if f]
    fotos.sort(key=lambda f: f["fecha"], reverse=True)
    return fotos


def reducir(datos, lado):
    """Gira según EXIF y reduce al lado largo indicado; devuelve JPEG en bytes."""
    from PIL import Image, ImageOps
    with Image.open(io.BytesIO(datos)) as im:
        im = ImageOps.exif_transpose(im).convert("RGB")
        im.thumbnail((lado, lado))
        sal = io.BytesIO()
        im.save(sal, "JPEG", quality=80, optimize=True)
        return sal.getvalue()


async def foto(id_foto, tamano="mini"):
    clave = (id_foto, tamano)
    if clave in _cache:
        _cache.move_to_end(clave)
        return _cache[clave]
    r = await asyncio.to_thread(gc._llamar, {"accion": "foto", "id": id_foto})
    try:
        original = base64.b64decode(r["datos"])
        datos = await asyncio.to_thread(reducir, original, TAMANOS.get(tamano, 360))
    except Exception as e:
        raise gc.ErrorCalendario(f"No pude leer la foto: {e}") from e
    _cache[clave] = datos
    while len(_cache) > _MAX_CACHE:
        _cache.popitem(last=False)
    return datos


def del_dia(fotos, hoy=None, maximo=MAXIMO_DIA):
    """Las fotos de hoy (hasta `maximo`): primero las favoritas que cumplen años hoy, luego al azar.

    - Una favorita cuya fecha cae hoy (mismo día y mes, de un año anterior) sale la primera y lleva
      `anios` = cuántos años han pasado.
    - El resto se elige al azar, pero con una semilla que depende del día: durante el día no cambia
      y es la misma en todos los móviles. No hace falta guardar nada.
    """
    if not fotos:
        return []
    hoy = hoy or date.today()
    aniv = sorted((dict(f, anios=hoy.year - f["fecha"].year) for f in fotos
                   if f.get("fav") and (f["fecha"].month, f["fecha"].day) == (hoy.month, hoy.day)
                   and f["fecha"].year < hoy.year), key=lambda f: (f["fecha"], f["id"]))
    usadas = {f["id"] for f in aniv}
    resto = sorted((f for f in fotos if f["id"] not in usadas), key=lambda f: f["id"])
    random.Random(hoy.toordinal() * 7919).shuffle(resto)
    return (aniv + resto)[:maximo]
