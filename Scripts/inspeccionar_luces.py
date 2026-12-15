"""
Escribe a Scripts/reportes/luces_estado.txt los valores REALES de todas las luces ILU_ del nivel
(intensidad, unidades, color, temperatura, radio, sombras, canales, posicion). No cambia nada.
Uso (Output Log, modo Python, con el Play DETENIDO):
  exec(open("/Users/ale/Documents/Unreal Projects/IKEA_Navidad/Scripts/inspeccionar_luces.py").read())
"""
import unreal, os

SALIDA = "/Users/ale/Documents/Unreal Projects/IKEA_Navidad/Scripts/reportes/luces_estado.txt"
os.makedirs(os.path.dirname(SALIDA), exist_ok=True)
actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
L = []
for a in sorted(actors.get_all_level_actors(), key=lambda x: x.get_actor_label()):
    et = a.get_actor_label()
    if not et.startswith("ILU_") or et.endswith("_vieja"):
        continue
    c = a.get_component_by_class(unreal.LightComponent)
    if c is None:
        continue
    def p(n):
        try:
            return c.get_editor_property(n)
        except Exception:
            return None
    col = p("light_color")
    ch = p("lighting_channels")
    L.append("{} [{}] intensidad={} unidades={} color=({}, {}, {}) usar_temp={} temp={} radio_atenuacion={} "
             "sombras={} visible={} canales=({}, {}, {}) pos={}".format(
        et, c.get_class().get_name(), p("intensity"), p("intensity_units"),
        col.r if col else None, col.g if col else None, col.b if col else None,
        p("use_temperature"), p("temperature"), p("attenuation_radius"), p("cast_shadows"), c.is_visible(),
        ch.channel0 if ch else None, ch.channel1 if ch else None, ch.channel2 if ch else None,
        a.get_actor_location()))
with open(SALIDA, "w") as f:
    f.write("\n".join(L))
unreal.log("[LUCES] Reporte escrito en " + SALIDA)
