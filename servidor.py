"""Servidor web: la app de Flet + rutas propias para los avisos push."""
import asyncio
import os

import flet as ft
import flet_web.fastapi as ff
from fastapi import Request
from fastapi.responses import JSONResponse, Response

import avisos
import config
import voz


_HTML_MOVIL = """<!doctype html><meta charset=utf-8>
<meta name=viewport content='width=device-width,initial-scale=1'>
<body style='font:18px sans-serif;padding:20px'>
<h3>Voz del móvil</h3>
<button id=b style='font-size:22px;padding:14px'>Hablar</button>
<pre id=o style='white-space:pre-wrap;font-size:14px'></pre>
<script>
var idioma="%s", tono=%s, vel=%s, o=document.getElementById("o");
function voces(){return speechSynthesis.getVoices()||[];}
function elegir(){
  var b=idioma.split("-")[0].toLowerCase(), v=voces();
  var ex=v.filter(function(x){return x.lang&&x.lang.toLowerCase().replace("_","-")===idioma.toLowerCase();});
  var pa=v.filter(function(x){return x.lang&&x.lang.toLowerCase().indexOf(b)===0;});
  return ex[0]||pa[0]||null;
}
document.getElementById("b").onclick=function(){
  var v=elegir(), u=new SpeechSynthesisUtterance("Hola Brujita, soy Bob. ¿Me oyes bien?");
  u.lang=idioma; if(v)u.voice=v; u.pitch=tono; u.rate=vel;
  o.textContent="Voz elegida: "+(v?v.name+" ("+v.lang+")":"ninguna")+"\nVoces en total: "+voces().length+"\n\n"+
    voces().map(function(x){return x.name+" ["+x.lang+"]";}).join("\n");
  speechSynthesis.cancel(); speechSynthesis.speak(u);
};
</script>"""


def crear_app(main, no_cdn=None):
    if no_cdn is None:      # SIN_CDN=1 sirve el motor gráfico desde el propio servidor (pruebas)
        no_cdn = bool(os.environ.get("SIN_CDN"))
    tareas = []

    async def al_arrancar():
        tareas.append(asyncio.create_task(avisos.bucle_diario()))

    app = ff.FastAPI(on_startup=[al_arrancar])

    @app.get("/api/voz/pendiente")
    async def voz_pendiente(id: str = ""):
        return voz.pendientes(id)

    @app.get("/api/voz/audio")
    async def voz_audio(k: str = ""):
        datos = await voz.audio(k)
        if not datos:
            return Response(status_code=404)
        return Response(datos, media_type="audio/mpeg", headers={"Cache-Control": "max-age=3600"})

    @app.get("/api/voz/prueba")
    async def voz_prueba(motor: str = "", texto: str = ""):
        if motor == "movil":
            return Response(_HTML_MOVIL % (config.VOZ_IDIOMA, config.VOZ_TONO, config.VOZ_VELOCIDAD),
                            media_type="text/html")
        if motor not in ("edge", "eleven"):
            return Response(
                "<meta name=viewport content='width=device-width,initial-scale=1'>"
                "<body style='font:20px sans-serif;padding:20px'><h3>Prueba de voz</h3>"
                "<p><a href='?motor=edge'>Probar edge-tts</a></p>"
                "<p><a href='?motor=eleven'>Probar ElevenLabs</a></p>"
                "<p><a href='?motor=movil'>Probar voz del móvil</a></p>",
                media_type="text/html")
        datos, msg = await voz.probar(motor, texto)
        if not datos:
            return Response(f"Fallo en {motor}: {msg}", status_code=500, media_type="text/plain; charset=utf-8")
        return Response(datos, media_type="audio/mpeg")

    @app.post("/api/voz/oido")
    async def voz_oido(peticion: Request):
        try:
            d = await peticion.json()
            voz.recibir(str(d.get("id", "")), str(d.get("texto", "")),
                        str(d.get("estado", "")), str(d.get("error", "")))
        except Exception:
            return JSONResponse({"ok": False}, 400)
        return {"ok": True}

    @app.get("/api/push/clave")
    async def clave():
        return {"clave": avisos.clave_publica(), "activo": avisos.configurado()}

    @app.post("/api/push/suscribir")
    async def suscribir(peticion: Request):
        if not avisos.configurado():
            return JSONResponse({"ok": False, "error": "Faltan las claves VAPID o Google."}, 503)
        try:
            sub = await peticion.json()
            if not sub.get("endpoint"):
                raise ValueError
            total = await avisos.guardar_suscripcion(sub)
        except Exception as e:
            return JSONResponse({"ok": False, "error": f"No se pudo guardar: {e}"}, 400)
        return {"ok": True, "total": total}

    @app.get("/api/push/probar")
    async def probar(clave: str = ""):
        if clave != config.GOOGLE_SCRIPT_CLAVE.strip() or not clave:
            return JSONResponse({"ok": False, "error": "Clave incorrecta."}, 403)
        ok, fallos = await avisos.enviar_a_todos(config.NOMBRE_APP, "Prueba de aviso: ¡funciona! 💛")
        return {"ok": True, "enviados": ok, "fallos": fallos}

    app.mount("/", ff.app(main, no_cdn=no_cdn))
    return app
