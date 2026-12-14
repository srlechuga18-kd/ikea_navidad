"""
Prueba del rig de arte COMPLETO (B01-B07 + cielo HDRI) con sus valores originales, en lugar de mezclar
luces sueltas con nuestro rig. Como el kit usa ~15x mas lumens, se compensa con la exposicion.

Uso (Output Log, modo Python, con el Play DETENIDO):
  MODO = "kit"            # "kit" = rig de arte completo | "nuestro" = regresar al rig ILU_ de siempre
  COMPENSACION = -5.0     # exposicion del ILU_PostProcess en modo kit (nuestro rig usa -1.0)
  CIELO = 1.0             # intensidad del Sky Light en modo kit
  VENTANA = 240           # opcional: deja prendida ILU_Ventana con estos lumens (None = apagada)
  ESTRELLAS = 0.3         # opcional: lumens de la luz de adentro de las estrellas verdes
  exec(open("/Users/ale/Documents/Unreal Projects/IKEA_Navidad/Scripts/probar_kit_completo.py").read())

Que hace en modo "kit":
  - Prende KIT_B01..B07 con los lumens del kit (B08/B09 no: las luces de adornos ya son las nuestras)
  - KIT_SkyLight_Night a intensidad 1 (valor del kit)
  - Apaga las ILU_ (no las borra) y pone la compensacion de exposicion
En modo "nuestro": apaga el kit, prende las ILU_ y regresa la compensacion a -1.0 y el cielo a 4.
"""
import unreal

modo = globals().get("MODO", "kit")
comp = float(globals().get("COMPENSACION", -5.0))
KIT_LM = {"KIT_B01": 800, "KIT_B02": 424, "KIT_B03": 421, "KIT_B04": 652, "KIT_B05": 652, "KIT_B06": 114, "KIT_B07": 114}
kit = modo == "kit"
actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
log = []
for a in actors.get_all_level_actors():
    et = a.get_actor_label()
    if et[:7] in KIT_LM:
        c = a.get_component_by_class(unreal.LocalLightComponent)
        c.set_editor_property("intensity", float(KIT_LM[et[:7]]))
        c.set_visibility(kit)
    elif a.get_component_by_class(unreal.SkyLightComponent) is not None:
        # El cielo se busca por TIPO (no por nombre): puede llamarse KIT_SkyLight_Night o ILU_Cielo
        sc = a.get_component_by_class(unreal.SkyLightComponent)
        sc.set_editor_property("intensity", float(globals().get("CIELO", 1.0)) if kit else 4.0)
        sc.set_visibility(True)
        try:
            sc.recapture_sky()
        except Exception:
            pass
    elif kit and et == "ILU_Ventana" and globals().get("VENTANA") is not None:
        # Nuestra luz de ventana (fria, desde la izquierda) SI se queda: el kit no tiene nada que llene
        # la esquina superior izquierda. Lumens x4 por la exposicion (-1 -> -3).
        c = a.get_component_by_class(unreal.LocalLightComponent)
        c.set_editor_property("intensity", float(globals()["VENTANA"]))
        c.set_visibility(float(globals()["VENTANA"]) > 0)
        log.append("ILU_Ventana {} lm".format(globals()["VENTANA"]))
    elif et.startswith("BFx") and globals().get("ESTRELLAS") is not None:
        # Luz de adentro de las estrellas verdes (opcion 3)
        c = a.get_component_by_class(unreal.LocalLightComponent)
        c.set_editor_property("intensity", float(globals()["ESTRELLAS"]))
        log.append("{} {} lm".format(et, globals()["ESTRELLAS"]))
    elif et.startswith("ILU_") and et != "ILU_PostProcess":
        for c in a.get_components_by_class(unreal.LightComponentBase):
            c.set_visibility(not kit)
            if not kit and et == "ILU_Spot" and c.get_editor_property("intensity") <= 0:
                c.set_editor_property("intensity", 30.0)   # probar_spots.py lo habia dejado en 0
    elif et == "ILU_PostProcess":
        s = a.settings
        s.override_auto_exposure_bias = True
        s.auto_exposure_bias = comp if kit else -1.0
        a.settings = s
        log.append("compensacion {}".format(s.auto_exposure_bias))
unreal.log("[KIT] Modo {} | {}".format(modo, " | ".join(log)))
