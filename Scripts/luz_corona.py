"""
B07 ("Area exclusiva de corona" del kit) como la pensaron en arte: que SOLO ilumine la corona.
El kit lo dice en su JSON (lighting_channels_suggestion): luz en el canal 1, corona en los canales 0 y 1.
Sin esto B07 baña toda la pared del centro-izquierda (la mancha brillante sobre la repisa).

La corona es de la OPCION 1 (Corona, Empty.010). En las opciones 2 y 3 B07 no ilumina nada.

Uso (Output Log, modo Python, con el Play DETENIDO):
  LUMENS_B07 = 114     # intensidad (la del kit; bajala si la corona se ve quemada)
  exec(open("/Users/ale/Documents/Unreal Projects/IKEA_Navidad/Scripts/luz_corona.py").read())
"""
import unreal

lm = float(globals().get("LUMENS_B07", 114.0))
actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)

def canales(c0, c1, c2):
    lc = unreal.LightingChannels()
    lc.set_editor_property("channel0", c0)
    lc.set_editor_property("channel1", c1)
    lc.set_editor_property("channel2", c2)
    return lc

n_luz, n_corona = 0, 0
for a in actors.get_all_level_actors():
    if a.get_actor_label().startswith("KIT_B07") or a.get_actor_label() == "ILU_Corona":
        c = a.get_component_by_class(unreal.LocalLightComponent)
        c.set_editor_property("lighting_channels", canales(False, True, False))
        c.set_editor_property("intensity", lm)
        n_luz += 1
    if unreal.Name("DecoImportada_O1") in a.tags:
        for comp in a.get_components_by_class(unreal.SceneComponent):
            if comp.get_name() == "Empty_010_0":   # raiz de la corona (opcion 1)
                for p in [comp] + list(comp.get_children_components(True)):
                    if isinstance(p, unreal.PrimitiveComponent):
                        p.set_editor_property("lighting_channels", canales(True, True, False))
                        n_corona += 1
unreal.log("[CORONA] B07 en canal 1 ({} luz, {} lm) | corona en canales 0+1 ({} piezas)".format(n_luz, lm, n_corona))
if n_corona == 0:
    unreal.log_warning("[CORONA] No encontre la corona (Empty_010_0 en DecoImportada_O1)")
