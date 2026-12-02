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
| Proporción del LED | **4:3** |
| Resolución de trabajo | **1920×1440** (la de las referencias). La resolución final del LED está pendiente |
| PC del LED | Windows, **RTX 3070 8 GB**. El resto de las specs está pendiente |
| Comunicación | **Un solo sentido**: Mac Mini → Unreal |

## 3. Flujo de la pantalla LED (máquina de estados)

| Estado | Pasos | Qué se ve | Lo dispara |
|---|---|---|---|
| `BIENVENIDA` | 1, 2, 8, 9 | UI "Una Navidad para conservar" sobre la sala con overlay rojo | Arranque / mensaje de reset |
| `SALA_GENERICA` | 3 a 3.3 | Sala sin decorar. Unreal guarda las 3 selecciones en silencio | Inicio del quiz + 3 selecciones |
| `DECORANDO` | 4 | Animación motion: aparecen los objetos elegidos | Mensaje "decorar" |
| `PREPARATE_FOTO` | 5 | Sala decorada + UI "¡Hora de la foto! Toma asiento en el sillón" | Automático al terminar la animación (duración fija) |
| `CUENTA_REGRESIVA` | 6 | Número grande blanco con contorno dorado + voz | Mensaje "cuenta regresiva" |
| `FOTO_TOMADA` | 7 | Sala decorada, sin UI | Mensaje / fin de la cuenta |

**Duración de la animación de decorado:** fija y **acordada con el equipo de la touch**, porque la touch espera ese tiempo antes de habilitar su botón. Valor pendiente: ___ s.

## 4. Selecciones del quiz

3 preguntas × 3 opciones = **9 objetos**. Cada pregunta corresponde a un grupo distinto de objetos.

| Pregunta | Opción 1 | Opción 2 | Opción 3 |
|---|---|---|---|
| 1 | ? | ? | ? |
| 2 | ? | ? | ? |
| 3 | ? | ? | ? |

Pendiente: ¿qué elementos de la sala decorada corresponden a cada opción?

## 5. Mensajes Mac Mini → Unreal (propuesta, por confirmar)

Propuesta inicial: **OSC sobre UDP** (va en un solo sentido, es ligero y funciona en builds empaquetados). La alternativa se decide en la lección 11.

| Dirección OSC | Argumentos | Efecto |
|---|---|---|
| `/ikea/reset` | (ninguno) | → `BIENVENIDA` |
| `/ikea/inicio` | (ninguno) | → `SALA_GENERICA` |
| `/ikea/seleccion` | `int pregunta (1-3)`, `int opcion (1-3)` | Guarda la selección |
| `/ikea/decorar` | (ninguno) | → `DECORANDO` → `PREPARATE_FOTO` |
| `/ikea/cuenta` | (ninguno) | → `CUENTA_REGRESIVA` |
| `/ikea/foto` | (ninguno) | → `FOTO_TOMADA` |

Puerto e IP: pendientes.

## 6. Dirección visual

Referencias en `Docs/Referencias/`:

- `01_sala_generica.png`: sala sin decorar
- `02_sala_decorada.png`: sala decorada (estado final)
- `UI_01_bienvenida.png`, `UI_02_hora_de_la_foto.png`, `UI_03_cuenta_regresiva.png`: diseños de la UI

**Notas de composición:**
- Toma **frontal**, cámara a la altura de los ojos de una persona sentada o parada, con poca perspectiva. Pared al fondo; mueble alto a la izquierda, credenza al centro, pino a la derecha, tapete en el piso.
- El sillón es **físico**: el piso y el tapete del LED tienen que "continuar" el espacio real. La escala de la sala debe ser **1:1 con el mundo real** para que la foto se vea creíble.
- Iluminación cálida de interior. Luz de ventana desde la izquierda.
- Cambios de genérica a decorada: arte de los cuadros, luces y esferas del pino, moños, estrellas, guirnaldas con luces en la repisa y la credenza, botas navideñas, estrella de papel, casitas, velas, arbolitos de madera, domo de vidrio, ramas con berries y regalos bajo el pino.

## 7. Pendientes, por prioridad

1. 🔴 Formato final de los mensajes y la duración de la animación, acordados con el equipo de la touch
2. 🔴 Acceso a una PC con Windows para el build (antes del 10 de diciembre)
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
