# Roadmap: IKEA Navidad, pantalla LED

Evento: **17 de diciembre de 2026**. Leyenda: 👤 Alex · 🤖 Claude · 👥 Equipo (otros)

---

## Fase 0: Setup (2 de diciembre) ✅ casi listo
- ✅ 👤 Instalar UE 5.8, crear proyecto `IKEA_Navidad`, subirlo a GitHub con LFS
- ✅ 🤖 Brief, referencias, `.gitignore` / `.gitattributes`
- ⬜ 👤 Revisar iCloud (Documentos) y activar el plugin de Python

## Fase 1: El set y la cámara (2 y 3 de diciembre) · Lección 4: Gameplay Framework
- 🤖 Lección: GameMode, Pawn, PlayerController, cámaras
- 🤖 Configurar resolución 1920×1440 y el mapa por defecto en los `.ini`
- 🤖 Script de Python que arma el **blockout** de la sala a escala real (cajas con las medidas de los muebles)
- 👤 GameMode propio sin pawn, **CineCameraActor** fija con el encuadre de la referencia
- 👤 Ajustar el blockout hasta que la toma coincida con `01_sala_generica.png`

## Fase 2: Las opciones como datos (4 de diciembre) · Lección 5: Data Assets
- 🤖 Lección: Data Assets, Structs, Enums
- 🤖 Script que crea los 9 Data Assets de prueba
- 👤 `BP_ObjetoDecorativo` y la relación pregunta/opción → objeto
- 👥 **Definir qué objeto es cada una de las 9 opciones**

## Fase 3: Conexión de punta a punta (5 y 6 de diciembre) · Lecciones 11 y 12: Mensajes y estados
- 🤖 Lecciones: OSC en Unreal, máquina de estados con Enum
- 🤖 **Spec del protocolo** para el equipo de la touch
- 🤖 **Simulador del Mac Mini** (script que manda los mensajes) para probar sin depender del equipo
- 👤 `BP_ExperienceManager`: recibe mensajes → cambia de estado → avisa al set con dispatchers
- 👥 Implementar el envío desde el Mac Mini y acordar la duración de la animación
- 🎯 **Meta:** versión fea pero completa, del quiz al LED

## Fase 4: Que se vea como la referencia (7 al 10 de diciembre) · Lecciones 6 a 10 + UMG + Audio
- **L6 Materiales**: madera, tela, verde mate de los muebles, emisivos de las luces
- **L7 Iluminación**: Lumen, luz de ventana, luces cálidas, exposición, post-proceso
- **L8 Niagara**: brillos y destellos al aparecer los objetos
- **L9 Animación**: Timelines + **Sequencer** para la animación de decorar
- **L10 Assets**: importar modelos, escala, colisiones, LODs
- **UMG**: UI de bienvenida, "¡Hora de la foto!" y cuenta regresiva
- **Audio**: voz de la cuenta regresiva
- 🤖 Las lecciones, scripts de importación y materiales en lote, revisión de tus screenshots contra la referencia
- 👤 El montaje completo del set, la animación y la UI
- 👥 **Modelos 3D** (lo antes posible, a más tardar el 6), tipografías, logo, audio de la voz

## Fase 5: Build para el LED (11 y 12 de diciembre) · Lecciones 13 y 14: Rendimiento y empaquetado
- 🤖 Configuración de kiosko (fullscreen, sin cursor, arranque directo), script de arranque y auto-reinicio para Windows, checklist
- 👤 Medir rendimiento en la RTX 3070, ajustar, empaquetar el build de Windows
- 👥 **Acceso a la PC Windows** (a más tardar el 10)

## Fase 6: Pruebas reales (13 al 16 de diciembre) · Colchón
- 👤 Pruebas con la touch real, la cámara real y el LED (o una pantalla 4:3)
- 🤖 Checklist del día del evento y plan B si algo falla
- 👥 Ajustes que pida el cliente

## Fase 7: 🎄 Evento (17 de diciembre)

## Después del evento
Ruta completa: Interfaces avanzadas, C++, Enhanced Input, animación de personajes, IA, PCG, multiplayer, optimización, Sequencer y Movie Render Queue.

---

## Lo que bloquea (depende del equipo)
| Pendiente | Necesario para |
|---|---|
| Qué objeto es cada una de las 9 opciones | 4 de diciembre |
| Protocolo de mensajes + duración de la animación | 5 de diciembre |
| Modelos 3D de la sala y la decoración | 6 de diciembre |
| Tipografías, logo y audio de la voz | 8 de diciembre |
| PC Windows / hardware del LED | 10 de diciembre |
