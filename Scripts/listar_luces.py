"""
Lista todas las luces ENCENDIDAS del nivel (posicion, intensidad, a que estan colgadas).
Las que estan abajo del IVAR (altura < 100 cm, centro de la sala) salen marcadas con <<<.

Uso (Output Log, modo Python):
  exec(open("/Users/ale/Documents/Unreal Projects/IKEA_Navidad/Scripts/listar_luces.py").read())
"""
import unreal

actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
filas = []


def unidades(c):
    try:
        return str(c.get_editor_property("intensity_units"))
    except Exception:
        return "lux"

for a in actors.get_all_level_actors():
    for c in a.get_components_by_class(unreal.LightComponent):
        if not c.is_visible() or c.get_editor_property("intensity") <= 0:
            continue
        p = c.get_world_location()
        padre = c.get_attach_parent()
        abajo = p.z < 100 and abs(p.y) < 150
        filas.append((not abajo, a.get_actor_label(), c.get_name(), p, c.get_editor_property("intensity"),
                      unidades(c),
                      padre.get_owner().get_actor_label() + "/" + padre.get_name() if padre else "-",
                      "/".join(str(a.get_folder_path()).split("/")[-2:])))
for f in sorted(filas, key=lambda f: (f[0], f[1])):
    unreal.log("[LUZ] {}{} | {} | ({:.0f}, {:.0f}, {:.0f}) | {:.1f} {} | padre {} | carpeta {}".format(
        "<<< " if not f[0] else "", f[1], f[2], f[3].x, f[3].y, f[3].z, f[4], f[5].split(".")[-1], f[6], f[7]))
unreal.log("[LUZ] {} luces encendidas".format(len(filas)))
