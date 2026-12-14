"""
Paso 2 de la pasada de luces: los 4 spots de techo del kit (B02-B05) con nuestra escala.

En el render de arte el centro calido de la pared NO viene de la lampara: viene de los spots del techo
(B03 FFD4BE cerca del centro, B04/B05 FFC16F ambar a los lados, B02 blanco frio al centro). Nuestro
rig solo tiene ILU_Spot (neutro, 6500 K).

Uso (Output Log, modo Python, con el Play DETENIDO):
  ESCALA = 1/15.0      # el kit usa ~15x mas lumens que nuestro rig (lampara 800 vs ~50)
  SPOT_NUESTRO = 0     # lumens de ILU_Spot (None = no tocarlo)
  exec(open("/Users/ale/Documents/Unreal Projects/IKEA_Navidad/Scripts/probar_spots.py").read())

ESCALA = 0 apaga los spots del kit. Para regresar: ESCALA = 0, SPOT_NUESTRO = 30.
"""
import unreal

escala = float(globals().get("ESCALA", 1 / 15.0))
spot_nuestro = globals().get("SPOT_NUESTRO", None)
KIT_LM = {"KIT_B02": 424.0, "KIT_B03": 421.0, "KIT_B04": 652.0, "KIT_B05": 652.0}

actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
hechos = []
for a in actors.get_all_level_actors():
    etiqueta = a.get_actor_label()
    clave = etiqueta[:7]
    if clave in KIT_LM:
        c = a.get_component_by_class(unreal.LocalLightComponent)
        lm = KIT_LM[clave] * escala
        c.set_editor_property("intensity", lm)
        c.set_visibility(lm > 0)
        hechos.append("{} {:.0f} lm".format(etiqueta, lm))
    elif etiqueta == "ILU_Spot" and spot_nuestro is not None:
        c = a.get_component_by_class(unreal.LocalLightComponent)
        c.set_editor_property("intensity", float(spot_nuestro))
        c.set_visibility(float(spot_nuestro) > 0)
        hechos.append("ILU_Spot {} lm".format(spot_nuestro))
if not any(h.startswith("KIT_") for h in hechos):
    unreal.log_error("[SPOTS] No encontre KIT_B02..B05: corre crear_rig_kit.py")
unreal.log("[SPOTS] " + " | ".join(hechos))
