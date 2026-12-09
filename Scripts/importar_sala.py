"""
Importa en Unreal la sala exportada desde Blender (el .usd mas reciente de IKEA_Navidad/Importar/).

Como correrlo: Tools > Execute Python Script... y elegir este archivo.
Requiere el plugin "USD Importer" activado (Edit > Plugins).

Que hace:
  1. Borra la sala importada anteriormente (carpeta "Sala" del Outliner).
  2. Importa el USD: mallas, materiales y luces, en /Game/IKEA/Sala/<nombre del archivo>.
  3. Orienta la sala con los marcadores que puso Blender (origen de arte, +Y de Blender = fondo -> +X)
     y la cuelga del actor ANCLA_SALA (lo crea si no existe, en la carpeta "Pipeline").
     ANCLA_SALA = donde queda el origen de arte respecto a nuestro LED (X=0). Muevelo/giralo en el
     editor para acomodar el encuadre: la sala lo sigue en vivo, y se conserva en cada reimportacion.
  4. Apaga las luces de Blender (la iluminacion final es el rig ILU_ de la carpeta Iluminacion).
  5. Esconde el blockout (BLK_), que ya no hace falta para ver la sala.
Todo en una transaccion: Cmd+Z lo deshace.
"""
import unreal, os, glob, math

actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
proyecto = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())
carpeta = os.path.join(proyecto, "Importar")
usds = sorted([f for f in glob.glob(os.path.join(carpeta, "*.usd*")) if os.path.isfile(f)], key=os.path.getmtime)
if not usds:
    raise RuntimeError("No hay ningun .usd en " + carpeta)
usd = usds[-1]
nombre = os.path.splitext(os.path.basename(usd))[0]
destino = "/Game/IKEA/Sala/" + nombre
carpeta_outliner = "Sala/" + nombre
unreal.log("[IKEA] Importando " + usd)


ETIQUETA = unreal.Name("SalaImportada")


def es_de_sala(a):
    return ETIQUETA in a.tags


def obtener_ancla():
    ancla = next((a for a in actors.get_all_level_actors() if a.get_actor_label() == "ANCLA_SALA"), None)
    if ancla is None:
        ancla = actors.spawn_actor_from_class(unreal.TargetPoint, unreal.Vector(0, 0, 0), unreal.Rotator(0, 0, 0))
        ancla.set_actor_label("ANCLA_SALA")
        ancla.set_folder_path("Pipeline")
        unreal.log("[IKEA] Cree ANCLA_SALA en (0,0,0). Muevelo para acomodar la sala respecto al LED.")
    # Static, igual que las mallas importadas: Unreal no deja colgar actores Static de un padre Movable
    ancla.root_component.set_mobility(unreal.ComponentMobility.STATIC)
    return ancla


with unreal.ScopedEditorTransaction("Importar sala " + nombre):
    # 1. Borrar la version anterior
    for a in actors.get_all_level_actors():
        if es_de_sala(a):
            actors.destroy_actor(a)

    antes = set(a.get_path_name() for a in actors.get_all_level_actors())

    # 2. Importar
    opciones = unreal.UsdStageImportOptions()
    for k, v in {
        "import_actors": True,
        "import_geometry": True,
        "import_materials": True,
        "import_skeletal_animations": False,
        "import_level_sequences": False,
        "existing_actor_policy": unreal.ReplaceActorPolicy.REPLACE,
        "existing_asset_policy": unreal.ReplaceAssetPolicy.REPLACE,
    }.items():
        try:
            opciones.set_editor_property(k, v)
        except Exception as e:
            unreal.log_warning("[IKEA] Opcion USD no disponible: {} ({})".format(k, e))

    tarea = unreal.AssetImportTask()
    tarea.set_editor_property("filename", usd)
    tarea.set_editor_property("destination_path", destino)
    tarea.set_editor_property("automated", True)
    tarea.set_editor_property("replace_existing", True)
    tarea.set_editor_property("save", False)
    tarea.set_editor_property("options", opciones)
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([tarea])

    nuevos = [a for a in actors.get_all_level_actors() if a.get_path_name() not in antes]
    unreal.log("[IKEA] Actores importados: {}".format(len(nuevos)))
    if not nuevos:
        raise RuntimeError("La importacion no creo actores. Revisa el Output Log (y que el plugin USD Importer este activo).")

    # 3. Alinear con los marcadores
    def buscar(etiqueta):
        """Posicion mundial del marcador, sea un actor o un componente dentro de otro actor."""
        for a in nuevos:
            if etiqueta in a.get_actor_label():
                return a.get_actor_location()
        for a in nuevos:
            for c in a.get_components_by_class(unreal.SceneComponent):
                if etiqueta in c.get_name():
                    return c.get_world_location()
        return None

    def ocultar_marcadores():
        for a in nuevos:
            if "MARKER_" in a.get_actor_label():
                a.set_actor_hidden_in_game(True)
            for c in a.get_components_by_class(unreal.PrimitiveComponent):
                if "MARKER_" in c.get_name():
                    c.set_hidden_in_game(True)

    pos_o, pos_p, pos_d = buscar("MARKER_ORIGEN"), buscar("MARKER_PROFUNDIDAD"), buscar("MARKER_DERECHA")
    raices = [a for a in nuevos if a.get_attach_parent_actor() is None]
    unreal.log("[IKEA] Actores raiz: {} | marcadores: origen={} profundidad={} derecha={}".format(
        [r.get_actor_label() for r in raices][:8], pos_o is not None, pos_p is not None, pos_d is not None))
    ancla = obtener_ancla()
    if pos_o is None or pos_p is None:
        # Plan B: conversion conocida del importador USD (Blender +Y = fondo queda en -Y de Unreal)
        unreal.log_warning("[IKEA] No encontre los marcadores; uso la conversion estandar (giro de 90 grados).")
        pos_o = unreal.Vector(0, 0, 0)
        pos_p = unreal.Vector(0, -100, 0)
    if True:
        o = pos_o
        p = pos_p
        v = unreal.Vector(p.x - o.x, p.y - o.y, 0.0)
        largo = math.sqrt(v.x * v.x + v.y * v.y)
        yaw = math.degrees(math.atan2(v.y, v.x))
        escala = 100.0 / largo if largo > 0.001 else 1.0
        unreal.log("[IKEA] Alineando: giro {:.1f} grados, escala x{:.3f}".format(-yaw, escala))
        c, s = math.cos(math.radians(-yaw)), math.sin(math.radians(-yaw))
        for a in raices:
            l = a.get_actor_location()
            rx, ry, rz = (l.x - o.x) * escala, (l.y - o.y) * escala, (l.z - o.z) * escala
            a.add_actor_world_rotation(unreal.Rotator(roll=0.0, pitch=0.0, yaw=-yaw), False, True)
            a.set_actor_location(unreal.Vector(rx * c - ry * s, rx * s + ry * c, rz), False, True)
            if abs(escala - 1.0) > 0.01:
                a.set_actor_scale3d(a.get_actor_scale3d() * escala)
        d = buscar("MARKER_DERECHA")
        if d is not None:
            unreal.log("[IKEA] Verificacion: MARKER_DERECHA en {} (debe ser ~(0, 100, 0))".format(d))
            if d.y < 0:
                unreal.log_error("[IKEA] La sala quedo ESPEJEADA (derecha/izquierda). Avisale a Claude.")
        # Colgar la sala del ancla: su transform actual pasa a ser RELATIVO al ancla
        for a in raices:
            a.attach_to_actor(ancla, "", unreal.AttachmentRule.KEEP_RELATIVE, unreal.AttachmentRule.KEEP_RELATIVE,
                              unreal.AttachmentRule.KEEP_RELATIVE, False)
        unreal.log("[IKEA] Sala colgada de ANCLA_SALA en {} (giro {:.1f}).".format(ancla.get_actor_location(), ancla.get_actor_rotation().yaw))

    # Organizar en el Outliner y ocultar los marcadores en el juego
    for a in nuevos:
        tags = list(a.tags)
        tags.append(ETIQUETA)
        a.tags = tags
        a.set_folder_path(carpeta_outliner)

    ocultar_marcadores()
    # Apagar las luces de Blender: la iluminacion final es nuestro rig ILU_ (carpeta Iluminacion),
    # que vive fuera de la sala y sobrevive a los reimports. Las de Blender quedan como referencia:
    # para consultarlas, selecciona una y marca "Visible".
    apagadas = []
    for a in nuevos:
        for c in a.get_components_by_class(unreal.LightComponent):
            c.set_visibility(False)
            apagadas.append(a.get_actor_label())
    unreal.log("[IKEA] Luces de Blender apagadas ({}): {}".format(len(apagadas), apagadas))

    # Nanite en todas las mallas importadas: aguanta millones de poligonos (pino, plantas)
    # y reduce la memoria de ray tracing (usa una version simplificada para RT).
    activadas = 0
    for ruta in unreal.EditorAssetLibrary.list_assets(destino, recursive=True, include_folder=False):
        asset = unreal.EditorAssetLibrary.load_asset(ruta)
        if isinstance(asset, unreal.StaticMesh):
            nanite = asset.get_editor_property("nanite_settings")
            if not nanite.enabled:
                nanite.enabled = True
                asset.set_editor_property("nanite_settings", nanite)
                activadas += 1
    unreal.log("[IKEA] Nanite activado en {} mallas.".format(activadas))

    # 5. Esconder el blockout
    for a in actors.get_all_level_actors():
        if a.get_actor_label().startswith("BLK_") or a.get_actor_label() == "REF_LED":
            a.set_actor_hidden_in_game(True)
            a.set_is_temporarily_hidden_in_editor(True)

unreal.log("[IKEA] Sala '{}' lista en la carpeta '{}' del Outliner.".format(nombre, carpeta_outliner))
