# Voz de Bob

## Que Bob hable (voz neuronal, suena a persona)
El servidor genera el audio con **edge-tts** (las voces neuronales de Microsoft; gratis y sin clave) y la
página lo reproduce. Si por cualquier motivo falla, Bob usa la voz del propio móvil (más robótica) y no
se queda mudo. Si falla 3 veces seguidas, la voz neuronal se aparca 10 minutos.
- Ajustes en `config.py`:
  - `VOZ_NEURAL_VOZ`: `es-ES-AlvaroNeural` (hombre, por defecto), `es-ES-ElviraNeural` (mujer),
    `es-MX-JorgeNeural`, `es-AR-TomasNeural`...
  - `VOZ_NEURAL_TONO`: `"+0Hz"` natural; `"+8Hz"` algo más agudo; `"-8Hz"` más grave.
  - `VOZ_NEURAL_VELOCIDAD`: `"+0%"` normal, `"+5%"` algo más viva.
  - `VOZ_NEURAL = False` para usar solo la voz del móvil.
  - `VOZ_TONO` y `VOZ_VELOCIDAD` solo afectan al respaldo con la voz del móvil.
- Botón de **altavoz** arriba a la derecha en la pantalla del Minion: silencia / activa la voz.
- La primera frase tarda uno o dos segundos más (hay que generar el audio); las repetidas salen al momento.
- edge-tts es un proyecto de la comunidad, no oficial de Microsoft: podría dejar de funcionar algún día.
  Si pasa, Bob sigue hablando con la voz del móvil.
- iPhone: la primera vez hace falta tocar la pantalla (Safari no deja sonar sin un toque). Si no suena,
  mira el modo silencio del lateral y el volumen de medios.

## Conversación por voz (botón del micrófono en el Chat)
Pulsa el **micrófono** junto a la caja del chat: Bob empieza a escucharte. Hablas, tu frase aparece como
mensaje, Bob contesta en voz alta y vuelve a escuchar, como una charla normal. Se para con el botón rojo,
o solo al salir de la pestaña Chat.
- Funciona con el reconocimiento de voz del navegador (Chrome en Android; Safari en iPhone).
- **Aviso iPhone:** en una web instalada en la pantalla de inicio, iOS a veces no deja usar el micrófono.
  Si pasa, Bob lo dice en el chat y se usa el dictado del teclado (abajo).
- La primera vez el móvil pide permiso de micrófono: hay que aceptarlo.

## Voz natural
Antes de leer, el texto se limpia: no lee «Zzz», «mmm», «xD», quita emojis y gestos entre asteriscos,
las letras repetidas se quedan en una («holaaa» → «hola») y los puntos suspensivos son una pausa.
En pantalla el texto sigue igual.

## Dictado con el teclado (siempre funciona)
En el chat, el teclado del móvil trae el micrófono 🎤: se pulsa, se habla y el texto aparece en la caja.
Es la forma fiable en iPhone y Android y no necesita nada más.
- iPhone: Ajustes > General > Teclado > **Activar dictado**.
- Android: sale solo con el teclado de Google (Gboard).
(El reconocimiento de voz propio dentro de una web instalada en iPhone falla mucho, por eso no se usa.)
