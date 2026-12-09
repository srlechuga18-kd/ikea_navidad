# Roadmap: IKEA Navidad, pantalla LED (actualizado 8 dic, noche)

Fechas del equipo: **10 dic revisión interna** · **15 build final** · **16 ensayo** · **17 instalación / evento**.
Leyenda: 👤 Alex · 🤖 Claude · 👥 Equipo

## ✅ Hecho
| Fase | Lecciones | Resultado |
|---|---|---|
| 0. Setup | — | UE 5.8, proyecto C++, GitHub + LFS, brief y docs |
| 1. Set y cámara | 1–4 | Cámara off-axis calibrada al montaje nuevo (LED 3×2.5, cámara a 4 m y 1.25 m) |
| 2. Datos | 5 | 9 opciones del quiz como Data Assets con los IDs reales del touch |
| 3. Conexión | 11–12 | Touch ↔ Unreal por WebSocket; máquina de estados de punta a punta (retake y reconexión incluidos) |
| 4a. Assets | 10 | Pipeline Blender → USD → Unreal con `ANCLA_SALA`; sala v0006 en el LED |

## Fase 4b: Que se vea como la referencia (9 y 10 dic), meta: revisión del 10
| Orden | Lección | Qué queda listo |
|---|---|---|
| 1 | **7. Iluminación** | Sala cerrada (techo), luz cálida de interior, lámpara encendida, Lumen, **exposición fija** |
| 2 | **6. Materiales** | Ajuste de lo que llega del USD: madera, tela, vidrio, muros, emisivos; texturas sin patrones que provoquen moiré |
| 3 | **9. Animación** | Aparición animada de los objetos al decorar (Timelines, `EAnimacionAparicion`, `Retraso`); `scene.ready` al terminar |
| 4 | **UMG** | UI de bienvenida, "¡Hora de la foto!" y cuenta regresiva 10…0 |
- 🎯 **Demo del 10:** la sala de arte iluminada, decorándose con animación según el quiz real, con su UI.

## Fase 4c: Pulido (11 dic)
- **8. Niagara:** brillos al aparecer los objetos.
- **Audio:** voz de la cuenta regresiva.
- Decoración: placeholders de Fab → modelos de arte cuando lleguen (mismo pipeline).

## Fase 5: Build para el LED (12 al 14 dic)
- **13. Rendimiento** en la RTX 5070: medir, decidir ray tracing por hardware sí/no, ajustar calidad.
- **14. Empaquetado:** build de Windows, modo kiosko (pantalla completa, sin cursor, arranque automático), reinicio automático si se cae.
- 🤖 URL y token del touch configurables sin recompilar (archivo de configuración), checklist del día del evento y plan B.
- 👤 Prueba larga de estabilidad (varias horas encendido).
- 🎯 **15 dic: build final.**

## Fase 6: Pruebas reales (14 al 16 dic)
- LED + Sony + touch en red local: calibrar brillo del LED vs. exposición de la cámara, revisar moiré, afinar `ANCLA_SALA` con la foto real.
- **16 dic: ensayo.** **17 dic: instalación / evento.** 🎄

## Pendientes del equipo
| Pendiente | Lo necesitamos para |
|---|---|
| Qué cambia en la sala con cada una de las 9 opciones | Ya (animación y decoración) |
| Modelos de la decoración navideña (o OK para usar Fab) | 10–11 dic |
| Arte: bajar la planta DAKSJUS (~880k → ~100k polígonos) y, si se puede, el pino; mantener el mismo origen | Próxima versión del `.blend` |
| Tipografías, logo y audio de la voz | 10–11 dic |
| PC Windows: driver NVIDIA, Visual Studio 2022 (C++), UE 5.8 | 11 dic |
| Proveedor del LED: resolución de entrada y puerto (HDMI/DP) | 12 dic |

## Después del evento
Ruta completa: C++ a fondo, Enhanced Input, animación de personajes, IA, PCG, multiplayer, optimización, Sequencer y Movie Render Queue.
