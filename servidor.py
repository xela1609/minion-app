"""Servidor web: la app de Flet + rutas propias para los avisos push."""
import asyncio
import json
import os

import flet as ft
import flet_web.fastapi as ff
from fastapi import Request
from fastapi.responses import JSONResponse, Response

import avisos
import config
import voz
import voz as _voz_mod


_HTML_LAB = r"""<!doctype html><meta charset=utf-8>
<meta name=viewport content='width=device-width,initial-scale=1'>
<title>Laboratorio de voz</title>
<style>
body{font:16px sans-serif;padding:16px;max-width:560px;margin:auto;background:#fffbe6;color:#222}
h2{margin:0 0 8px} h3{margin:22px 0 6px;border-top:2px solid #f5c400;padding-top:14px}
label{display:block;margin-top:10px;font-weight:600} select,input[type=text],button{width:100%;font-size:17px;padding:10px;box-sizing:border-box}
input[type=range]{width:100%} button{margin-top:10px;background:#f5c400;border:0;border-radius:10px;font-weight:700}
pre{background:#fff;border:1px solid #ddd;padding:10px;white-space:pre-wrap;font-size:14px;user-select:all}
small{color:#666}
</style>
<h2>Laboratorio de voz de Bob</h2>
<small>Prueba aquí y, cuando te guste, copia las líneas a config.py.</small>
<label>Frase de prueba</label>
<input type=text id=txt value="Hola Brujita, soy Bob. ¿Me oyes bien? Te he echado mucho de menos.">

<h3>1 · edge-tts (voz natural)</h3>
<label>Voz</label><select id=ev></select>
<label>Tono: <span id=etv></span> Hz</label><input type=range id=et min=-40 max=40 step=1>
<label>Velocidad: <span id=evv></span> %</label><input type=range id=ev2 min=-40 max=40 step=1>
<button id=eb>▶ Reproducir edge-tts</button>
<pre id=eo></pre>

<h3>2 · Voz del móvil (respaldo)</h3>
<label>Voz</label><select id=mv></select>
<label>Tono: <span id=mtv></span></label><input type=range id=mt min=0.1 max=2 step=0.05>
<label>Velocidad: <span id=mvv></span></label><input type=range id=mr min=0.5 max=2 step=0.05>
<button id=mb>▶ Reproducir voz del móvil</button>
<pre id=mo></pre>

<script>
var C = __CFG__;
function $(i){return document.getElementById(i);}
var EDGE=["es-ES-AlvaroNeural","es-ES-ElviraNeural","es-ES-XimenaNeural","es-MX-JorgeNeural","es-MX-DaliaNeural","es-AR-TomasNeural","es-AR-ElenaNeural","es-CO-GonzaloNeural","es-CO-SalomeNeural","es-US-AlonsoNeural","es-US-PalomaNeural","es-CL-LorenzoNeural"];
EDGE.forEach(function(v){var o=document.createElement("option");o.value=o.textContent=v;$("ev").appendChild(o);});
function num(t){return parseInt(String(t).replace(/[^0-9+-]/g,""))||0;}
$("ev").value=C.edge_voz; if(!$("ev").value){var o=document.createElement("option");o.value=o.textContent=C.edge_voz;$("ev").appendChild(o);$("ev").value=C.edge_voz;}
$("et").value=num(C.edge_tono); $("ev2").value=num(C.edge_vel);
function sg(n){return (n>=0?"+":"")+n;}
function edgeActual(){return {v:$("ev").value,t:sg(+$("et").value)+"Hz",r:sg(+$("ev2").value)+"%"};}
function edgeTexto(){var e=edgeActual();$("etv").textContent=sg(+$("et").value);$("evv").textContent=sg(+$("ev2").value);
  $("eo").textContent='VOZ_NEURAL_VOZ = "'+e.v+'"\nVOZ_NEURAL_TONO = "'+e.t+'"\nVOZ_NEURAL_VELOCIDAD = "'+e.r+'"';}
["ev","et","ev2"].forEach(function(i){$(i).oninput=edgeTexto;}); edgeTexto();

var audio=new Audio();
function sonar(url,out,boton){
  boton.disabled=true; var ini=boton.textContent; boton.textContent="Generando...";
  fetch(url).then(function(r){ if(!r.ok) return r.text().then(function(t){throw new Error(t);}); return r.blob(); })
   .then(function(b){ audio.src=URL.createObjectURL(b); return audio.play(); })
   .catch(function(e){ out.textContent="Error: "+e.message; })
   .then(function(){ boton.disabled=false; boton.textContent=ini; });
}
$("eb").onclick=function(){var e=edgeActual();
  sonar("?motor=edge&texto="+encodeURIComponent($("txt").value)+"&voz="+encodeURIComponent(e.v)+"&tono="+encodeURIComponent(e.t)+"&velocidad="+encodeURIComponent(e.r),$("eo"),$("eb"));};

var S=window.speechSynthesis;
$("mt").value=C.movil_tono; $("mr").value=C.movil_vel;
function cargarVoces(){
  var v=(S&&S.getVoices())||[], sel=$("mv"), previa=sel.value; sel.innerHTML="";
  var o=document.createElement("option"); o.value=""; o.textContent="(automática: la primera en español)"; sel.appendChild(o);
  v.filter(function(x){return x.lang&&x.lang.toLowerCase().indexOf("es")===0;}).forEach(function(x){
    var o=document.createElement("option"); o.value=x.name; o.textContent=x.name+" ["+x.lang+"]"; sel.appendChild(o);});
  sel.value=previa||C.movil_nombre||""; movilTexto();
}
function movilTexto(){ $("mtv").textContent=$("mt").value; $("mvv").textContent=$("mr").value;
  $("mo").textContent='VOZ_MOVIL_NOMBRE = "'+$("mv").value+'"\nVOZ_TONO = '+$("mt").value+'\nVOZ_VELOCIDAD = '+$("mr").value; }
["mv","mt","mr"].forEach(function(i){$(i).oninput=movilTexto;});
if(S){ S.onvoiceschanged=cargarVoces; cargarVoces(); }
$("mb").onclick=function(){
  if(!S){$("mo").textContent+="\n\nEste navegador no tiene voz.";return;}
  var u=new SpeechSynthesisUtterance($("txt").value); u.lang=C.movil_idioma;
  var vs=S.getVoices()||[]; for(var i=0;i<vs.length;i++){ if(vs[i].name===$("mv").value){ try{u.voice=vs[i];}catch(e){} break;} }
  u.pitch=+$("mt").value; u.rate=+$("mr").value; S.cancel(); S.speak(u);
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
    async def voz_prueba(motor: str = "", texto: str = "", tono: str = "",
                         velocidad: str = "", voz: str = ""):
        if motor != "edge":
            cfg = {"edge_voz": getattr(config, "VOZ_NEURAL_VOZ", "es-ES-AlvaroNeural"),
                   "edge_tono": getattr(config, "VOZ_NEURAL_TONO", "+0Hz"),
                   "edge_vel": getattr(config, "VOZ_NEURAL_VELOCIDAD", "+0%"),
                   "movil_tono": float(getattr(config, "VOZ_TONO", 1.1)),
                   "movil_vel": float(getattr(config, "VOZ_VELOCIDAD", 1.05)),
                   "movil_idioma": getattr(config, "VOZ_IDIOMA", "es-ES"),
                   "movil_nombre": getattr(config, "VOZ_MOVIL_NOMBRE", "")}
            return Response(_HTML_LAB.replace("__CFG__", json.dumps(cfg)), media_type="text/html; charset=utf-8",
                            headers={"Cache-Control": "no-store"})
        datos, msg = await _voz_mod.probar(motor, texto, voz, tono, velocidad)
        if not datos:
            return Response(f"Fallo en {motor}: {msg}", status_code=500, media_type="text/plain; charset=utf-8")
        return Response(datos, media_type="audio/mpeg", headers={"Cache-Control": "no-store"})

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
