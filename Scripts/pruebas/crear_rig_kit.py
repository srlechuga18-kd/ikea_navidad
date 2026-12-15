"""
Crea en el nivel el rig de luces ORIGINAL de arte (B01-B09 + HDRI Night), leido del kit
"IKEA_Navidad_Kit_iluminacion_Unreal" (Configuracion_Blender_a_Unreal.json).

Uso (Output Log, modo Python):
  exec(open("/Users/ale/Documents/Unreal Projects/IKEA_Navidad/Scripts/crear_rig_kit.py").read())

- Las luces quedan en la carpeta "Iluminacion_Kit" del Outliner, con etiqueta KIT_B01... y tag "RigKit".
- Se crean APAGADAS. Para comparar contra nuestro rig (ILU_) usa alternar_rig.py.
- Correrlo otra vez borra el rig del kit anterior y lo vuelve a crear (no toca las ILU_).
- Convencion del kit = la nuestra (origen de Blender en 0 con ANCLA_SALA en 0): su B01 cae
  donde ya estaba ILU_Lampara, asi que las posiciones se usan tal cual.
"""
import unreal, json, os

KIT = "/Users/ale/Documents/Montalvo/IKEA - Dic 2026/IKEA_Navidad_Kit_iluminacion_Unreal"
CARPETA = "Iluminacion_Kit"
TAG = unreal.Name("RigKit")
DESTINO_HDRI = "/Game/IKEA/Iluminacion/HDRI"

actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
datos = json.load(open(os.path.join(KIT, "Configuracion_Blender_a_Unreal.json"), encoding="utf-8"))

# 1. Borrar el rig del kit anterior (solo lo que tiene el tag)
for a in actors.get_all_level_actors():
    if TAG in a.tags:
        actors.destroy_actor(a)

CLASES = {
    "Point Light": unreal.PointLight,
    "Spot Light": unreal.SpotLight,
    "Rect Light": unreal.RectLight,
}


def prop(obj, nombre, valor):
    try:
        obj.set_editor_property(nombre, valor)
    except Exception as e:
        unreal.log_warning("[KIT] {} no acepta {}: {}".format(obj.get_name(), nombre, e))


creadas = []
for l in datos["lights"]:
    u = l["unreal_trial"]
    clase = CLASES[u["actor_type"]]
    pos = unreal.Vector(*u["xyz_cm"])
    pyr = u.get("pitch_yaw_roll_deg") or [0.0, 0.0, 0.0]
    rot = unreal.Rotator(roll=pyr[2], pitch=pyr[0], yaw=pyr[1])
    a = actors.spawn_actor_from_class(clase, pos, rot)
    a.set_actor_label("KIT_{}_{}".format(l["id"], l["purpose_es"].replace(" ", "_")))
    a.set_folder_path(CARPETA)
    a.tags = [TAG]
    c = a.get_component_by_class(unreal.LocalLightComponent)
    c.set_mobility(unreal.ComponentMobility.MOVABLE)
    prop(c, "intensity_units", unreal.LightUnits.LUMENS)
    prop(c, "intensity", float(u["intensity_trial_lm"]))
    r, g, b = u["color_linear_rgb"]
    c.set_light_color(unreal.LinearColor(r, g, b, 1.0))
    prop(c, "use_temperature", False)
    prop(c, "attenuation_radius", float(u["attenuation_radius_cm"]))
    prop(c, "cast_shadows", bool(u["cast_shadows"]))
    if u["actor_type"] in ("Point Light", "Spot Light"):
        prop(c, "use_inverse_squared_falloff", True)
        prop(c, "source_radius", float(u.get("source_radius_cm") or 0.0))
    if u["actor_type"] == "Spot Light":
        prop(c, "inner_cone_angle", float(u["inner_cone_angle_deg"]))
        prop(c, "outer_cone_angle", float(u["outer_cone_angle_deg"]))
    if u["actor_type"] == "Rect Light":
        prop(c, "source_width", float(u["source_width_cm"]))
        prop(c, "source_height", float(u["source_height_cm"]))
    c.set_visibility(False)   # apagadas: se encienden con alternar_rig.py
    creadas.append(a.get_actor_label())

# 2. HDRI Night -> cubemap -> Sky Light
hdr = os.path.join(KIT, datos["world"]["hdr_file"])
tarea = unreal.AssetImportTask()
tarea.filename = hdr
tarea.destination_path = DESTINO_HDRI
tarea.destination_name = "HDRI_Night"
tarea.automated = True
tarea.replace_existing = True
tarea.save = True
unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([tarea])
cubo = unreal.EditorAssetLibrary.load_asset(DESTINO_HDRI + "/HDRI_Night")
if cubo is None or not isinstance(cubo, unreal.TextureCube):
    unreal.log_warning("[KIT] El .hdr no se importo como TextureCube (llego como {}). Revisa la importacion.".format(type(cubo).__name__))

cielo = actors.spawn_actor_from_class(unreal.SkyLight, unreal.Vector(0, 0, 300), unreal.Rotator(0, 0, 0))
cielo.set_actor_label("KIT_SkyLight_Night")
cielo.set_folder_path(CARPETA)
cielo.tags = [TAG]
sc = cielo.get_component_by_class(unreal.SkyLightComponent)
sc.set_mobility(unreal.ComponentMobility.MOVABLE)
prop(sc, "real_time_capture", False)
prop(sc, "source_type", unreal.SkyLightSourceType.SLS_SPECIFIED_CUBEMAP)
if isinstance(cubo, unreal.TextureCube):
    prop(sc, "cubemap", cubo)
prop(sc, "intensity", float(datos["world"].get("unreal_sky_light_trial_scale", 1.0)))
sc.set_visibility(False)
try:
    sc.recapture_sky()
except Exception:
    pass
creadas.append(cielo.get_actor_label())

unreal.log("[KIT] Rig de arte creado (apagado) en '{}': {}".format(CARPETA, creadas))
