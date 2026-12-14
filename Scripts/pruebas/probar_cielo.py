"""
Paso 1 de la pasada de luces: el Sky Light con el HDRI nocturno del kit de arte, ENCIMA de nuestro rig ILU_.

Uso (Output Log, modo Python):
  CIELO = 1.0          # intensidad del Sky Light (0 = apagado)
  RELLENO = 20.0       # lumens de ILU_RellenoFrontal (el ambiente frio que el cielo podria reemplazar)
  exec(open("/Users/ale/Documents/Unreal Projects/IKEA_Navidad/Scripts/probar_cielo.py").read())

- Si no existe KIT_SkyLight_Night, corre antes crear_rig_kit.py.
- Solo toca el Sky Light del kit y ILU_RellenoFrontal; las demas luces del kit siguen apagadas.
- Avisa si hay OTRO Sky Light en el nivel (dos cielos se suman).
"""
import unreal

cielo_int = float(globals().get("CIELO", 1.0))
relleno_lm = globals().get("RELLENO", None)
actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)

cielo, otros = None, []
for a in actors.get_all_level_actors():
    sc = a.get_component_by_class(unreal.SkyLightComponent)
    if sc is None:
        continue
    if a.get_actor_label() == "KIT_SkyLight_Night":
        cielo = sc
    else:
        otros.append("{} (visible={}, intensidad={})".format(a.get_actor_label(), sc.is_visible(), sc.get_editor_property("intensity")))

if cielo is None:
    unreal.log_error("[CIELO] No existe KIT_SkyLight_Night: corre crear_rig_kit.py primero")
else:
    cielo.set_editor_property("intensity", cielo_int)
    cielo.set_visibility(cielo_int > 0)
    try:
        cielo.recapture_sky()
    except Exception:
        pass
    unreal.log("[CIELO] Sky Light HDRI Night: {} (intensidad {})".format("PRENDIDO" if cielo_int > 0 else "apagado", cielo_int))
if otros:
    unreal.log_warning("[CIELO] Hay otros Sky Light en el nivel (se suman): {}".format(otros))

if relleno_lm is not None:
    for a in actors.get_all_level_actors():
        if a.get_actor_label() == "ILU_RellenoFrontal":
            c = a.get_component_by_class(unreal.LocalLightComponent)
            c.set_editor_property("intensity", float(relleno_lm))
            unreal.log("[CIELO] ILU_RellenoFrontal = {} lm".format(relleno_lm))
