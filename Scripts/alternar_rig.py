"""
Cambia entre nuestro rig (ILU_) y el rig original de arte (KIT_, creado con crear_rig_kit.py).

Uso (Output Log, modo Python): primero define cual quieres y luego corre el script:
  RIG = "kit"        # o "nuestro"
  exec(open("/Users/ale/Documents/Unreal Projects/IKEA_Navidad/Scripts/alternar_rig.py").read())

Solo prende/apaga luces (no borra ni cambia valores). ILU_PostProcess no se toca.
"""
import unreal

rig = globals().get("RIG", "nuestro")
actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
kit_on = rig == "kit"
n_kit = n_ilu = 0
for a in actors.get_all_level_actors():
    etiqueta = a.get_actor_label()
    es_kit = unreal.Name("RigKit") in a.tags
    es_ilu = etiqueta.startswith("ILU_") and etiqueta != "ILU_PostProcess"
    if not (es_kit or es_ilu):
        continue
    encender = kit_on if es_kit else not kit_on
    for c in a.get_components_by_class(unreal.LightComponentBase):
        c.set_visibility(encender)
    if es_kit:
        n_kit += 1
    else:
        n_ilu += 1
unreal.log("[RIG] Activo: {} | luces kit: {} | luces ILU_: {}".format(rig, n_kit, n_ilu))
