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
| LED (montaje B, 11 dic) | **Absen PL1.9 Plus V2**: **4.00 × 2.50 m** activo (40 gabinetes de 50 cm, 8 × 5), al piso, pitch 1.953 mm. Lienzo nativo **2048 × 1280 px (8:5)** |
| Resolución de trabajo | **2048 × 1280** (ventana de prueba 1024 × 640). La UI se diseña a esa resolución |
| PC del LED | **Alienware Aurora R13**: Intel Core i7-12700KF, 32 GB DDR5, SSD 1 TB, **RTX 5070 12 GB GDDR7** (Windows) |
| Touch | Dell P2424HT 23.8" + Mac mini en tótem; red local con la CPU del LED |
| Comunicación | **WebSocket** con la Mac del touch (servidor) ↔ Unreal (cliente). Ver §5 |

## 2.1 Geometría física (montaje B: `IKEA_Plano_Final_Opcion_B.pdf`)

Origen: X = 0 en el centro del LED, Y = 0 en su cara frontal, Y positivo hacia la cámara.

| | |
|---|---|
| Cámara real | **Sony A7 III** + **50 mm**, en (0, 5.30): **5.30 m** del LED, lente a **1.25 m**, inclinada −1.2° |
| Sillón | 2.10 × 0.95 m (supuesto): respaldo a 1.70 m del LED, frente a 2.65 m. **Rostros a 2.00 m** del LED (3.30 m de la cámara) |
| Foto | **3:2 nativa**, sin recorte; DNP 6 × 4". Toma 3.76–3.79 m de ancho del LED y llega a 2.395 m de alto (90.4 % del área activa) |
| Luces de participantes | Dos continuas con difusión en (±2.05, 3.50), a 2.05 m de altura, apuntando a los rostros sin bañar el LED |
| Regalos físicos | Dos grupos de cajas a 20–30 cm del LED, cubriendo X = 1.23 a 1.91 m a cada lado, para ocultar la unión |

**Consecuencias para Unreal:**
- `BP_CamaraLED` en **(−530, 0, 125)**; componente con **AnchoLED 400, AltoLED 250, BaseLED_Z 0**. La inclinación de −1.2° de la Sony no se replica: la cámara virtual siempre mira perpendicular al LED (el off-axis se encarga).
- Proporción del LED (1.6) = proporción de la salida 2048 × 1280: sin barras ni deformación.
- En la pared del fondo (≈2.6 m detrás del LED) el LED completo muestra **±3.0 m** a lo ancho y hasta **≈3.1 m** de alto: la sala de arte (pared de ±4.8 m y 4.7 m de alto) lo cubre.
- Este montaje se parece al que usó arte para componer (cámara a 5.25 m), así que el encuadre original de arte debería funcionar casi directo.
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
