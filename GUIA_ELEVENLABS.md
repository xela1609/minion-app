# Voz de Bob con ElevenLabs (opcional, la mejor calidad)

Cadena de voces: **ElevenLabs → edge-tts → voz del móvil**. Si una falla, pasa a la siguiente y Bob no se queda mudo.

## Pasos
1. Crea cuenta en https://elevenlabs.io (plan **Free**, **sin tarjeta**). Sin tarjeta, si se acaban los créditos
   la API simplemente falla y Bob sigue con edge-tts; no te cobran nada.
2. **Elige una voz** (menú Voces / «My voices» o voces por defecto) y copia su **Voice ID**.
   Ojo: en el plan gratis suelen valer las voces por defecto de la cuenta; algunas de la biblioteca pública
   pueden exigir plan de pago. Si una voz da error, prueba otra.
3. **Crea una API key** (Developers > API Keys). Si la pantalla te deja restringirla, dale solo permiso de
   *Text to Speech* y, si hay opción, un límite de créditos. Cópiala (solo se ve una vez).
4. En **Render > Environment** añade:
   - `ELEVEN_API_KEY` = tu clave (NUNCA en GitHub ni en el chat)
   - `ELEVEN_VOICE_ID` = el Voice ID
   - (opcional) `ELEVEN_MAX_CARACTERES_DIA` = tope de letras al día (por defecto 400)
5. Sube a GitHub `config.py` y `voz.py` y redespliega. Para comprobar: Logs de Render; si ElevenLabs falla
   saldrá «ElevenLabs falló: ... 401 / 402 / 429».

## Créditos
- El plan Free trae unos 10.000 créditos al mes. Con el modelo `eleven_flash_v2_5` (el de por defecto) una letra
  gasta aproximadamente medio crédito, así que salen unas 20.000 letras al mes (dato de una guía de terceros;
  mira tu consumo real en el panel de ElevenLabs).
- El tope diario (`ELEVEN_MAX_CARACTERES_DIA`) protege los créditos: al pasarse, ese día usa edge-tts.
  Con 400 al día son unas 8-10 frases al día con ElevenLabs.
- Las frases repetidas no vuelven a gastar créditos mientras el servidor siga encendido (caché en memoria).
- El plan gratis no incluye licencia comercial: vale para un regalo personal, no para venderlo.

## Seguridad
- La clave solo vive en las variables de entorno de Render. `config.py` la deja vacía.
- Si se filtra, bórrala y crea otra en ElevenLabs; actualiza la variable en Render.
