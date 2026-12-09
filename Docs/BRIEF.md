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
| LED (cambio 8 dic) | **3.00 × 2.50 m** activo (proporción **6:5**), desde el piso, pitch **1.8 mm** (≈1667×1389 px nativos, por confirmar con proveedor). Marco físico de 8 cm a los lados y arriba |
| Resolución de trabajo | **6:5** (ej. 1920×1600; ventana de prueba 960×800). La resolución final la define el procesador del LED |
| PC del LED | **Alienware Aurora R13**: Intel Core i7-12700KF, 32 GB DDR5, SSD 1 TB, **RTX 5070 12 GB GDDR7** (Windows). Pendiente: salida al procesador del LED (puerto y resolución) |
| Comunicación | **WebSocket** con la Mac del touch (servidor) ↔ Unreal (cliente). Ver §5 |

## 2.1 Geometría física (montaje del 8 dic: `Docs/Referencias/Montaje_LED_3x2.5_2026-12-08.pdf`)

Origen del plano de montaje: centro del LED a nivel de piso.

| | |
|---|---|
| Cámara real | **Sony A7 III** (full frame 36×24), lente **50 mm**, nivelada (0°) |
| Cámara → LED | **4.00 m** |
| Altura del centro del lente | **1.25 m** (= centro del LED → **ya no hay lens shift**, shift 0) |
| Sillón | **2.10 × 0.95 m** (provisional). Respaldo a **0.70 m** del LED; rostros a **1.00 m** del LED (3.00 m de la cámara) |
| Foto impresa | **4:3** dentro de papel **6×4"** (1600×1200 px + márgenes laterales) |
| Zona del LED en la foto 4:3 | **2.54 × 1.90 m**: horizontal ±1.27 m; vertical de **0.30 m a 2.20 m**. Quedan ~0.30 m fuera arriba y abajo, ~0.23 m a cada lado |
| Luces de participantes | Dos LED suaves en X ±1.65 m, a 2.35 m del LED, centro a 2.05 m de altura, 20° hacia abajo |

**Consecuencias para Unreal:**
- `BP_CamaraLED` en **(−400, 0, 125)**; componente con **AnchoLED 300, AltoLED 250**. El componente off-axis se queda (si el LED se sube en peana o cambia la altura de cámara, el shift se calcula solo).
- **La foto ya no incluye el piso del LED** (empieza a 0.30 m). El horizonte de la sala virtual queda a 1.25 m en el LED.
- **Las personas tapan casi todo el ancho de la foto en la franja baja/media:** respaldo ≈ 0.77 m y cabezas ≈ 1.25–1.35 m sobre el LED; grupo de hasta 1.80 m de ancho ≈ ±1.2 m sobre el LED. **Lo que más se ve: la franja de ~1.4 a 2.2 m del LED, a todo lo ancho.**
- En la pared del fondo (2.25 m detrás del LED): la foto cubre **±2.0 m** a lo ancho y hasta **~2.7 m** de alto; por encima de las cabezas desde **~1.5 m**. El LED completo (vista en vivo) llega a **±2.35 m** y **3.2 m** de alto en esa pared.
- La composición de arte (v2) se hizo para el montaje anterior (LED 4×3, cámara a 5.25 m y 0.90 m). **El encuadre es responsabilidad del lado de Unreal**: la sala de arte se coloca respecto al LED con el actor `ANCLA_SALA` (ver `Docs/PIPELINE.md`).
- Riesgo de **moiré** (pitch 1.8 mm a 4 m): evitar patrones finos y de alto contraste en las texturas virtuales; fotógrafo: enfoque en rostros.
- **Exposición fija en Unreal** (sin auto-exposure): el brillo del LED se calibra con la Sony en sitio, sin "lavar" el fondo con las luces de participantes.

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

**Otras decisiones del kit:** conteo de **10 s** iniciado por staff; foto impresa **4:3 dentro de papel 6×4"** (ver §2.1). Fechas: **10 dic revisión interna**, **15 build final**, **16 ensayo**, **17 instalación**.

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

**Notas de la v2 (montaje anterior, por recomponer):** la sala virtual queda con la pared del fondo a ~2.25 m detrás del LED. El sillón nuevo va con el respaldo a 0.70 m del LED. El tapete cruza el plano del LED: el tapete físico y el virtual tienen que coincidir en color, textura y ancho (~3.1 m).

## 7. Pendientes, por prioridad

1. 🔴 Encuadre de la sala respecto al LED (lado Unreal, con `ANCLA_SALA`) y acomodo de la decoración en la franja visible; arte mantiene el mismo origen entre versiones
2. 🔴 Qué cambia en la sala por cada opción: objetos que aparecen vs. colores/variables (ver §4)
3. 🔴 PC del LED conseguida (Aurora R13 + RTX 5070): instalar Windows al día, driver NVIDIA reciente, Visual Studio 2022 (C++) y UE 5.8; prueba larga de estabilidad; confirmar resolución de entrada del procesador LED
4. 🔴 Modelos 3D de la sala y de los objetos decorativos: ¿quién los hace o de dónde salen?
5. 🟡 Relación de las 9 opciones con los objetos
6. 🟡 Audio de la voz de la cuenta regresiva
7. 🟡 Tipografías de la UI (sans bold + script "Navidad") y logo en alta resolución
8. 🟢 Resolución final del LED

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
