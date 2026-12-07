# IKEA Navidad: Pantalla LED (Unreal)

**Evento:** 17 de diciembre de 2026
**Responsable Unreal / LED:** Alejandro De León
**Engine:** Unreal Engine 5.8.4 (desarrollo en Mac, build final en Windows)

---

## 1. Qué es

Activación física para IKEA. Hay dos pantallas:

- **Touch** (no es parte de este proyecto): botón de inicio, registro, quiz de 3 preguntas, preview de la foto, impresión.
- **LED gigante** (este proyecto): muestra una sala en 3D que se decora según las respuestas del quiz. La gente se sienta en un **sillón físico** frente al LED y una **cámara real** les toma una foto con la sala decorada de fondo.

## 2. Hardware

| | |
|---|---|
| Proporción del LED | **4:3**, físico **4 × 3 m**, activo desde el piso |
| Resolución de trabajo | **1920×1440** (la de las referencias). La resolución final del LED está pendiente |
| PC del LED | **Alienware Aurora R13**: Intel Core i7-12700KF, 32 GB DDR5, SSD 1 TB, **RTX 5070 12 GB GDDR7** (Windows). Pendiente: salida al procesador del LED (puerto y resolución) |
| Comunicación | **WebSocket** con la Mac del touch (servidor) ↔ Unreal (cliente). Ver §5 |

## 2.1 Geometría física (anteproyecto del boceto de encuadre)

| | |
|---|---|
| Cámara real | **Sony A7 III** (full frame 36×24), lente **50 mm**, foto **3:2**, nivelada |
| Altura de la cámara | **0.90 m** |
| Cámara → pantalla | **5.25 m** |
| Familia / sillón | Sillón de **2.4 m**; plano de la familia a **4.40 m** de la cámara, a **0.85 m** de la pantalla |
| Zona del LED que sale en la foto | **3.78 × 2.52 m** centrada en la cámara: horizontalmente ±1.89 m (≈11 cm de margen por lado); verticalmente de **-0.36 m a 2.16 m** (abajo sale piso/tapete real) |

**Consecuencias para Unreal:**
- La cámara virtual tiene que estar donde está la real (0.90 m de altura, 5.25 m del LED), y su encuadre tiene que coincidir exactamente con el rectángulo del LED (4 × 3 m, desde el piso). Eso es una **proyección off-axis** (lens shift): la cámara está a 0.90 m pero el centro del LED está a 1.50 m. La CineCamera de Unreal no trae lens shift nativo → se resuelve con una clase C++ pequeña (recomendado) o con SceneCapture + recorte.
- **Los 84 cm de arriba del LED nunca salen en la foto** (solo los ve el público en vivo).
- **El sillón y las personas tapan la franja baja y central del LED**: respaldo ≈ 0.84 m y cabezas ≈ 1.3 m proyectados sobre el LED. Lo que más se ve en la foto: la franja de ~1.3 a 2.16 m y los costados.
- La composición de la referencia (pensada como imagen 4:3 completa) se tiene que **reacomodar**: los cuadros quedarían cortados por arriba y la credenza quedaría detrás de las personas.

## 3. Flujo de la pantalla LED (máquina de estados)

| Estado | Pasos | Qué se ve | Lo dispara |
|---|---|---|---|
| `BIENVENIDA` | 1, 2, 8, 9 | UI "Una Navidad para conservar" sobre la sala con overlay rojo | Arranque / mensaje de reset |
| `SALA_GENERICA` | 3 a 3.3 | Sala sin decorar. Unreal guarda las 3 selecciones en silencio | Inicio del quiz + 3 selecciones |
| `DECORANDO` | 4 | Animación motion: aparecen los objetos elegidos | Mensaje "decorar" |
| `PREPARATE_FOTO` | 5 | Sala decorada + UI "¡Hora de la foto! Toma asiento en el sillón" | Unreal termina la animación y manda `scene.ready` |
| `CUENTA_REGRESIVA` | 6 | Número grande blanco con contorno dorado + voz | Mensaje "cuenta regresiva" |
| `FOTO_TOMADA` | 7 | Sala decorada, sin UI | Mensaje / fin de la cuenta |

**Duración de la animación de decorado:** libre. Al terminar, Unreal manda `scene.ready` y hasta entonces la touch habilita el siguiente paso (ver §5). El mapeo de estos estados a las pantallas del protocolo se define en la lección 12.

## 4. Selecciones del quiz (IDs del touch, `src/shared/quiz.ts`)

Índices **base cero** en el protocolo. En nuestros Data Assets: `Pregunta = questionIndex + 1`, `Opcion = optionIndex + 1`.

| Pregunta | questionId | Opción 0 | Opción 1 | Opción 2 |
|---|---|---|---|---|
| ¿Cómo te gusta vivir la Navidad? | `christmas-style` | `joy-play` (alegría y juego) | `calm-closeness` (calma y cercanía) | `excitement-surprise` (emoción y sorpresa) |
| ¿Qué disfrutas más de estar juntos? | `being-together` | `laugh-together` (reírnos de todo) | `unhurried-conversation` (platicar sin prisa) | `new-memories` (crear nuevos recuerdos) |
| ¿Qué te gustaría llevarte de esta Navidad? | `christmas-memory` | `fun-moments` (momentos divertidos) | `peace` (sensación de paz) | `meet-again` (ganas de volver a reunirnos) |

⚠️ **Por definir:** qué cambia en la sala con cada opción. El equipo de touch asume "colores/variables por respuesta, sin geometrías adicionales" y "la regla de paletas está pendiente"; el planteamiento original del LED era objetos que aparecen en una animación de decorado. Hay que decidirlo con dirección creativa.

## 5. Comunicación touch ↔ Unreal (contrato v1 del kit 0.2.0, 3 dic)

- **WebSocket** `ws://IP_MAC:8787`. La app Electron del touch es el **servidor**; Unreal es el **cliente** (plugin `IkeaPhotoBridge`, C++ con delegates para Blueprints). Token compartido, sólo LAN.
- **Dos sentidos:** Unreal responde `scene.ready` cuando termina el armado → ya **no hace falta una duración fija** de animación.
- Cada mensaje trae el **estado completo** (pantalla, respuestas, revisión). Al reconectar llega un `state.snapshot` (restaurar sin re-animar).
- Eventos: `session.started`, `app.state_changed`, `quiz.answer_changed` (por cada tap, antes de Continuar), `countdown.tick` (10…0), `state.snapshot`, `scene.ready`, `session.reset`, `command.rejected`.
- Pantallas: `welcome`, `registration.name`, `registration.email`, `quiz`, `scene.building`, `scene.ready`, `photo.prepare`, `photo.countdown`, `photo.capture`, `photo.preview`, `delivery`, `complete`, `error`.
- Retake: vuelve a `photo.prepare` **sin** reiniciar el set. Sólo `session.reset` limpia.
- Herramientas: `tools/unreal/monitor.html` (simula Unreal u observa) y la app macOS del touch (puede correr en la misma Mac: `ws://127.0.0.1:8787`).
- Configuración (URL/token) debe poder cambiarse sin recompilar en el build del LED.

**Otras decisiones del kit:** conteo de **10 s** iniciado por staff; foto impresa **8×6" (4:3)** recortada al centro de la toma 3:2 → los costados de la foto se pierden (en la pared del fondo quedan ~±2.4 m visibles en vez de ±2.7 m). Fechas: **10 dic revisión interna**, **15 build final**, **16 ensayo**, **17 instalación**.

## 6. Dirección visual

Referencias en `Docs/Referencias/`:

- `01_sala_generica.png`: sala sin decorar
- `02_sala_decorada.png`: sala decorada (estado final)
- **`03_foto_final_v2.png`: referencia vigente (v2 de arte, 3 dic).** Es la foto final 3:2: el sillón y el frente del tapete son físicos; vitrina, cuadros, repisa, lámpara de pie, pino, piso de madera y la continuación del tapete son del LED. Las referencias 01/02 quedan como guía de estilo.
- `UI_01_bienvenida.png`, `UI_02_hora_de_la_foto.png`, `UI_03_cuenta_regresiva.png`: diseños de la UI

**Notas de composición:**
- Toma **frontal**, cámara a la altura de los ojos de una persona sentada o parada, con poca perspectiva. Pared al fondo; mueble alto a la izquierda, credenza al centro, pino a la derecha, tapete en el piso.
- El sillón es **físico**: el piso y el tapete del LED tienen que "continuar" el espacio real. La escala de la sala debe ser **1:1 con el mundo real** para que la foto se vea creíble.
- Iluminación cálida de interior. Luz de ventana desde la izquierda.
- Cambios de genérica a decorada: arte de los cuadros, luces y esferas del pino, moños, estrellas, guirnaldas con luces en la repisa y la credenza, botas navideñas, estrella de papel, casitas, velas, arbolitos de madera, domo de vidrio, ramas con berries y regalos bajo el pino.

**Notas de la v2:** la sala virtual queda con la pared del fondo a ~2.25 m detrás del LED. En el render, el sillón casi toca el LED (patas traseras a ~0 m), mientras que el boceto de montaje dice 0.85 m: confirmar la posición real. El tapete cruza el plano del LED: el tapete físico y el virtual tienen que coincidir en color, textura y ancho (~3.1 m).

## 7. Pendientes, por prioridad

1. 🔴 Qué cambia en la sala por cada opción: objetos que aparecen vs. colores/variables (ver §4)
2. 🔴 PC del LED conseguida (Aurora R13 + RTX 5070): instalar Windows al día, driver NVIDIA reciente, Visual Studio 2022 (C++) y UE 5.8; prueba larga de estabilidad; confirmar resolución de entrada del procesador LED
3. 🔴 Modelos 3D de la sala y de los objetos decorativos: ¿quién los hace o de dónde salen?
4. 🟡 Relación de las 9 opciones con los objetos
5. 🟡 Audio de la voz de la cuenta regresiva
6. 🟡 Tipografías de la UI (sans bold + script "Navidad") y logo en alta resolución
7. 🟢 Resolución final del LED

## 8. Calendario

| Fechas | Lecciones | Entregable |
|---|---|---|
| Dic 2–3 | 4. Gameplay Framework | Nivel del set + CineCamera fija 4:3 |
| Dic 4 | 5. Data Assets | Las 9 opciones como datos |
| Dic 5–6 | 11–12. Mensajes + estados | El Mac Mini controla el LED de punta a punta (versión fea) |
| Dic 7–10 | 6–10 + UMG + audio | Look final, animación de decorado, UI y voz |
| Dic 11–12 | 13–14. Rendimiento + empaquetado | Build kiosko en Windows |
| Dic 13–16 | Colchón | Pruebas en el hardware real |
| Dic 17 | | Evento |
