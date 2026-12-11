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
  5. Arma los materiales de producto IKEA (M_IKEA_Producto) con <sala>_materiales.json.
  6. Esconde el blockout (BLK_), que ya no hace falta para ver la sala.
Todo en una transaccion: Cmd+Z lo deshace.
"""
import unreal, os, glob, math, json, re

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

# importar_decoracion.py reutiliza este script: define IKEA_PARAMS antes de ejecutarlo
IKEA_PARAMS = globals().get("IKEA_PARAMS")
if IKEA_PARAMS:
    usd = IKEA_PARAMS["usd"]
    carpeta = os.path.dirname(usd)
    nombre = os.path.splitext(os.path.basename(usd))[0]
    destino = IKEA_PARAMS["destino"]
    carpeta_outliner = IKEA_PARAMS["carpeta_outliner"]
unreal.log("[IKEA] Importando " + usd)


ETIQUETA = unreal.Name(IKEA_PARAMS["etiqueta"] if IKEA_PARAMS else "SalaImportada")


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


MASTER_PRODUCTO = "/Game/IKEA/Materials/M_IKEA_Producto"
DESTINO_AUTO = "/Game/IKEA/Materials/Auto"


def limpiar(txt):
    # Solo ASCII: Unreal maneja mal nombres de asset con acentos o letras como "ł"
    return "".join(c if (c.isascii() and c.isalnum()) else "_" for c in txt).strip("_")


def normalizar(txt):
    return "".join(c for c in txt.lower() if c.isalnum())


def importar_textura(ruta, srgb, normal=False):
    """Importa (o reimporta) una textura en Materiales/Auto/Texturas con el tipo correcto."""
    if not ruta or not os.path.isfile(ruta):
        return None
    nombre_asset = "T_" + limpiar(os.path.splitext(os.path.basename(ruta))[0])
    carpeta_tex = DESTINO_AUTO + "/Texturas"
    tarea = unreal.AssetImportTask()
    tarea.filename = ruta
    tarea.destination_path = carpeta_tex
    tarea.destination_name = nombre_asset
    tarea.automated = True
    tarea.replace_existing = True
    tarea.save = True
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([tarea])
    tex = unreal.EditorAssetLibrary.load_asset(carpeta_tex + "/" + nombre_asset)
    if tex is None:
        unreal.log_warning("[IKEA] No pude importar " + ruta)
        return None
    if normal:
        tex.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_NORMALMAP)
        tex.set_editor_property("srgb", False)
        # Blender lee las normales en formato OpenGL (verde hacia arriba); Unreal en DirectX (verde abajo).
        # Sin invertir el verde, el relieve se ve "al reves" (hundido donde deberia sobresalir).
        if "dx" not in os.path.basename(ruta).lower():
            tex.set_editor_property("flip_green_channel", True)
    else:
        tex.set_editor_property("srgb", srgb)
        if not srgb:
            tex.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_MASKS)
    unreal.EditorAssetLibrary.save_loaded_asset(tex)
    return tex


# Materiales de producto que usan otro master (mismos parametros que M_IKEA_Producto).
# Hojas: modelo de sombreado "Two Sided Foliage" (la luz las atraviesa) -> se ven menos falsas.
MASTER_ESPECIAL = {
    "PineLeaves_001_mat": "/Game/IKEA/Materials/M_IKEA_Hojas",
}


def crear_instancia(datos, master):
    """Crea o actualiza MI_IKEA_<material> hija de M_IKEA_Producto (o de su master especial)."""
    mel = unreal.MaterialEditingLibrary
    especial = MASTER_ESPECIAL.get(datos["material"])
    if especial and unreal.EditorAssetLibrary.does_asset_exist(especial):
        master = unreal.EditorAssetLibrary.load_asset(especial)
    nombre = "MI_IKEA_" + limpiar(datos["material"])
    ruta = DESTINO_AUTO + "/" + nombre
    mi = unreal.EditorAssetLibrary.load_asset(ruta) if unreal.EditorAssetLibrary.does_asset_exist(ruta) else None
    if mi is None:
        mi = unreal.AssetToolsHelpers.get_asset_tools().create_asset(
            nombre, DESTINO_AUTO, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
    mel.set_material_instance_parent(mi, master)
    color = importar_textura(datos.get("color"), srgb=True)
    if color:
        mel.set_material_instance_texture_parameter_value(mi, "ColorTex", color)
    mr = importar_textura(datos.get("metalrug"), srgb=False)
    if mr:
        mel.set_material_instance_texture_parameter_value(mi, "MetalRugTex", mr)
    n = importar_textura(datos.get("normal"), srgb=False, normal=True)
    if n:
        mel.set_material_instance_texture_parameter_value(mi, "NormalTex", n)
    mel.set_material_instance_scalar_parameter_value(mi, "UsarMetalRugTex", 1.0 if mr else 0.0)
    mel.set_material_instance_scalar_parameter_value(mi, "Rugosidad", datos.get("rugosidad", 0.5))
    mel.set_material_instance_scalar_parameter_value(mi, "Metal", datos.get("metal", 0.0))
    mel.set_material_instance_scalar_parameter_value(mi, "UsarRecorte", 1.0 if datos.get("recorte") else 0.0)
    mel.update_material_instance(mi)
    unreal.EditorAssetLibrary.save_loaded_asset(mi)
    return mi


def asignar_por_material(componentes, material_blender, nuevo):
    """Pone 'nuevo' en cada slot cuyo material importado venga del material de Blender indicado.
    Los slots se llaman "0", "1"...; lo que conserva el nombre de Blender es el material importado:
    MI_<nombre USD>[_N][_TwoSided][_N]  (USD cambia "-", "." y acentos por "_")."""
    prim = re.sub(r"[^A-Za-z0-9_]", "_", material_blender)
    if prim[:1].isdigit():
        prim = "_" + prim
    patron = re.compile(r"^MI_" + re.escape(prim) + r"(_\d+)?(_TwoSided)?(_\d+)?$")
    asignados = 0
    for c in componentes:
        for i in range(c.get_num_materials()):
            actual = c.get_material(i)
            if actual is not None and patron.match(actual.get_name()):
                c.set_material(i, nuevo)
                asignados += 1
    return asignados


# Tabla de materiales hechos a mano: material de Blender (con el sufijo _mat del export) -> asset nuestro.
# Para agregar uno: el nombre sale del log "[IKEA] Materiales..." o de reporte_materiales.txt + "_mat".
MATERIALES_FIJOS = {
    "SimplygonCastMaterial_001_mat": "/Game/IKEA/Materials/M_IKEA_Vidrio",  # vidrio de los marcos RODALM
    "Glass_mat": "/Game/IKEA/Materials/M_IKEA_Vidrio",                      # puertas del HEMNES
    "Glass04_001_mat": "/Game/IKEA/Materials/M_IKEA_VidrioColor",           # florero de vidrio ambar (Decorative_set_01_007)
    "Material__207_mat": "/Game/IKEA/Materials/M_IKEA_Vidrio",               # Glass.001
    "Fabric_mat": "/Game/IKEA/Materials/M_IKEA_Pantalla",                   # pantalla de la lampara (brilla)
}


# Ajustes finos que sobreviven a los reimports: material de Blender (+ _mat) -> {parametro: valor}
PARAMETROS_MANUALES = {
    "Wall_mat": {"FuerzaNormal": 2.5},        # Blender usa 7; en Unreal eso exagera el relieve
    "wood_floor_mat": {"Brillo": 2.5},        # piso miel como en el render de arte
    # IVAR (cuerpo y puertas): en la referencia es pintura mate; su textura de metal lo hacia brillar raro
    "material_9ab8c613_212f_401b_9726_c356813c82f2_mat": {"UsarMetalRugTex": 0.0, "Metal": 0.0, "Rugosidad": 0.8},
    "material_da4d8530_dd75_4e8e_8848_1aa22517f05b_mat": {"Metal": 0.0, "Rugosidad": 0.8},
}
# Piezas que NO deben hacer sombra (nombre del objeto de Blender, sin importar mayusculas/puntos)
COMPONENTES_SIN_SOMBRA = {"Metal", "Glass.001"}   # socket y foco de la lampara: no estorban a la luz del foco
# La tela de la pantalla SI hace sombra con las demas luces, pero la luz de la lampara la atraviesa.
# Truco de canales: la tela vive solo en el canal 2; ILU_Lampara NO tiene el canal 2 (no la ve), las demas si.
COMPONENTES_CANAL_TELA = {"Fabric"}
# Piezas que NO reciben la luz de ventana (ILU_Ventana usa solo el canal 0; estas usan solo el canal 1).
# Las demas luces (lampara, rellenos) deben tener los canales 0 y 1 marcados para seguir iluminandolas.
# Ojo: Unreal le quita el numero final a algunos nombres ("IVAR_505.312.52" llega como "IVAR_505_312")
COMPONENTES_SIN_VENTANA = set()   # ya no hace falta: los brillos del IVAR eran del normal (EmptyNormal), no de la luz


def aplicar_parametros_manuales():
    mel = unreal.MaterialEditingLibrary
    for material, params in PARAMETROS_MANUALES.items():
        ruta = DESTINO_AUTO + "/MI_IKEA_" + limpiar(material)
        if not unreal.EditorAssetLibrary.does_asset_exist(ruta):
            unreal.log_warning("[IKEA] Parametros manuales: no existe " + ruta)
            continue
        mi = unreal.EditorAssetLibrary.load_asset(ruta)
        for nombre_param, valor in params.items():
            mel.set_material_instance_scalar_parameter_value(mi, nombre_param, float(valor))
        mel.update_material_instance(mi)
        unreal.EditorAssetLibrary.save_loaded_asset(mi)
        unreal.log("[IKEA] Parametros manuales en {}: {}".format(mi.get_name(), params))


def nombre_base(nombre_componente):
    """'Fabric_0' -> 'fabric', 'IVAR_505_312_001_0' -> 'ivar505312001' (Unreal agrega _0, _1... a los componentes)."""
    return re.sub(r"[^a-z0-9]", "", re.sub(r"_\d+$", "", nombre_componente).lower())


def quitar_sombras(nuevos):
    objetivo = {re.sub(r"[^a-z0-9]", "", n.lower()) for n in COMPONENTES_SIN_SOMBRA}
    n = 0
    for a in nuevos:
        for c in a.get_components_by_class(unreal.SceneComponent):
            if nombre_base(c.get_name()) in objetivo:
                for p in [c] + list(c.get_children_components(True)):
                    if isinstance(p, unreal.PrimitiveComponent):
                        p.set_cast_shadow(False)
                        n += 1
    unreal.log("[IKEA] Componentes sin sombra: {}".format(n))
    objetivo = {re.sub(r"[^a-z0-9]", "", x.lower()) for x in COMPONENTES_SIN_VENTANA}
    canales = unreal.LightingChannels()
    canales.set_editor_property("channel0", False)
    canales.set_editor_property("channel1", True)
    k = 0
    for a in nuevos:
        for c in a.get_components_by_class(unreal.SceneComponent):
            if nombre_base(c.get_name()) in objetivo:
                for p in [c] + list(c.get_children_components(True)):
                    if isinstance(p, unreal.PrimitiveComponent):
                        p.set_editor_property("lighting_channels", canales)
                        k += 1
    unreal.log("[IKEA] Componentes sin luz de ventana (canal 1): {}".format(k))
    objetivo = {re.sub(r"[^a-z0-9]", "", x.lower()) for x in COMPONENTES_CANAL_TELA}
    tela = unreal.LightingChannels()
    tela.set_editor_property("channel0", False)
    tela.set_editor_property("channel2", True)
    k = 0
    for a in nuevos:
        for c in a.get_components_by_class(unreal.SceneComponent):
            if nombre_base(c.get_name()) in objetivo:
                for p in [c] + list(c.get_children_components(True)):
                    if isinstance(p, unreal.PrimitiveComponent):
                        p.set_editor_property("lighting_channels", tela)
                        k += 1
    unreal.log("[IKEA] Componentes de tela (canal 2): {}".format(k))


def aplicar_materiales_fijos(nuevos):
    componentes = []
    for a in nuevos:
        componentes += list(a.get_components_by_class(unreal.StaticMeshComponent))
    for material_blender, ruta in MATERIALES_FIJOS.items():
        asset = unreal.EditorAssetLibrary.load_asset(ruta) if unreal.EditorAssetLibrary.does_asset_exist(ruta) else None
        if asset is None:
            unreal.log_warning("[IKEA] Tabla: no existe " + ruta + " (para " + material_blender + ")")
            continue
        n = asignar_por_material(componentes, material_blender, asset)
        if n:
            unreal.log("[IKEA] Tabla: {} -> {} ({} slots)".format(material_blender, asset.get_name(), n))
        else:
            unreal.log_warning("[IKEA] Tabla: '{}' no encontro slots".format(material_blender))


MASTER_AJUSTE = "/Game/IKEA/Materials/M_IKEA_Ajuste"


def aplicar_materiales_ajuste(ajustes, componentes):
    """Materiales que en Blender ajustan el color (Hue/Sat/Value, Mix multiplicar, color plano) -> M_IKEA_Ajuste."""
    if not ajustes:
        return
    master = unreal.EditorAssetLibrary.load_asset(MASTER_AJUSTE) if unreal.EditorAssetLibrary.does_asset_exist(MASTER_AJUSTE) else None
    if master is None:
        unreal.log_warning("[IKEA] No existe " + MASTER_AJUSTE + ": me salto {} materiales con ajuste de color.".format(len(ajustes)))
        return
    mel = unreal.MaterialEditingLibrary
    for datos in ajustes:
        nombre = "MI_IKEA_" + limpiar(datos["material"])
        ruta = DESTINO_AUTO + "/" + nombre
        mi = unreal.EditorAssetLibrary.load_asset(ruta) if unreal.EditorAssetLibrary.does_asset_exist(ruta) else None
        if mi is None:
            mi = unreal.AssetToolsHelpers.get_asset_tools().create_asset(
                nombre, DESTINO_AUTO, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
        mel.set_material_instance_parent(mi, master)
        color = importar_textura(datos.get("color"), srgb=True)
        if color:
            mel.set_material_instance_texture_parameter_value(mi, "ColorTex", color)
        mel.set_material_instance_scalar_parameter_value(mi, "UsarColorTex", 1.0 if color else 0.0)
        base = datos.get("color_base") or [1.0, 1.0, 1.0]
        mel.set_material_instance_vector_parameter_value(mi, "ColorBase", unreal.LinearColor(base[0], base[1], base[2], 1.0))
        t = datos.get("tinte") or [1.0, 1.0, 1.0]
        mel.set_material_instance_vector_parameter_value(mi, "Tinte", unreal.LinearColor(t[0], t[1], t[2], 1.0))
        mel.set_material_instance_scalar_parameter_value(mi, "Brillo", float(datos.get("brillo", 1.0)))
        rug = importar_textura(datos.get("rugosidad_tex"), srgb=False)
        if rug:
            mel.set_material_instance_texture_parameter_value(mi, "RugTex", rug)
        mel.set_material_instance_scalar_parameter_value(mi, "UsarRugTex", 1.0 if rug else 0.0)
        mel.set_material_instance_scalar_parameter_value(mi, "Rugosidad", float(datos.get("rugosidad", 0.6)))
        n = importar_textura(datos.get("normal"), srgb=False, normal=True)
        if n:
            mel.set_material_instance_texture_parameter_value(mi, "NormalTex", n)
        # Mapping de Blender: escala de UV, rotacion (en vueltas: 1 = 360 grados) y fuerza del normal
        mel.set_material_instance_scalar_parameter_value(mi, "EscalaUV", float(datos.get("uv_escala", 1.0)))
        mel.set_material_instance_scalar_parameter_value(mi, "RotacionUV", float(datos.get("uv_rot", 0.0)) / (2 * math.pi))
        mel.set_material_instance_scalar_parameter_value(mi, "FuerzaNormal", float(datos.get("normal_fuerza", 1.0)))
        mel.update_material_instance(mi)
        unreal.EditorAssetLibrary.save_loaded_asset(mi)
        k = asignar_por_material(componentes, datos["material"], mi)
        notas = " | notas: " + "; ".join(datos["notas"]) if datos.get("notas") else ""
        if k:
            unreal.log("[IKEA] Ajuste: {} -> {} slots{}".format(nombre, k, notas))
        else:
            unreal.log_warning("[IKEA] Ajuste: {} no encontro slots{}".format(nombre, notas))


def aplicar_materiales_producto(nuevos):
    """Lee <sala>_materiales.json (lo escribe exportar_usd.py) y asigna MI_IKEA_* por nombre de material."""
    ruta_json = os.path.join(carpeta, nombre + "_materiales.json")
    if not os.path.isfile(ruta_json):
        unreal.log_warning("[IKEA] No hay " + os.path.basename(ruta_json) + " (exporta otra vez con exportar_usd.py).")
        return
    master = unreal.EditorAssetLibrary.load_asset(MASTER_PRODUCTO)
    if master is None:
        unreal.log_error("[IKEA] No encontre " + MASTER_PRODUCTO)
        return
    with open(ruta_json, encoding="utf-8") as f:
        receta = json.load(f)
    lista = receta["producto"] if isinstance(receta, dict) else receta
    ajustes = receta.get("ajuste", []) if isinstance(receta, dict) else []
    # La tabla manual (MATERIALES_FIJOS) manda: esos materiales no se tocan aqui
    lista = [d for d in lista if d["material"] not in MATERIALES_FIJOS]
    ajustes = [d for d in ajustes if d["material"] not in MATERIALES_FIJOS]
    componentes = []
    for a in nuevos:
        componentes += list(a.get_components_by_class(unreal.StaticMeshComponent))
    for datos in lista:
        mi = crear_instancia(datos, master)
        asignados = asignar_por_material(componentes, datos["material"], mi)
        if asignados:
            unreal.log("[IKEA] {} -> {} slots".format(mi.get_name(), asignados))
        else:
            ejemplo = sorted({c.get_material(i).get_name() for c in componentes
                              for i in range(c.get_num_materials()) if c.get_material(i)})[:20]
            unreal.log_warning("[IKEA] {} no encontro slots para '{}'. Materiales de ejemplo: {}".format(
                mi.get_name(), datos["material"], ejemplo))
    aplicar_materiales_ajuste(ajustes, componentes)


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
    if not (IKEA_PARAMS and IKEA_PARAMS.get("conservar_luces")):  # la decoracion conserva sus luces (farol, muneco)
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

    # 5. Materiales de producto IKEA (los que el USD no trae completos)
    aplicar_materiales_producto(nuevos)
    aplicar_materiales_fijos(nuevos)
    aplicar_parametros_manuales()
    quitar_sombras(nuevos)

    # Inventario de componentes (para diagnosticar nombres): Importar/<nombre>_componentes.txt
    try:
        lineas = []
        for a in nuevos:
            for c in a.get_components_by_class(unreal.SceneComponent):
                extra = ""
                if isinstance(c, unreal.StaticMeshComponent):
                    sm = c.static_mesh
                    mats = [c.get_material(i).get_name() if c.get_material(i) else "-" for i in range(c.get_num_materials())]
                    extra = " | malla={} | mats={}".format(sm.get_name() if sm else "-", mats)
                padre = c.get_attach_parent()
                lineas.append("{} [{}] padre={}{}".format(c.get_name(), c.get_class().get_name(),
                                                         padre.get_name() if padre else "-", extra))
        with open(os.path.join(carpeta, nombre + "_componentes.txt"), "w", encoding="utf-8") as fco:
            fco.write("\n".join(lineas))
        unreal.log("[IKEA] Inventario de componentes: {} -> {}".format(len(lineas), nombre + "_componentes.txt"))
    except Exception as ex:
        unreal.log_warning("[IKEA] No pude escribir el inventario de componentes: {}".format(ex))

    # 6. Esconder el blockout
    for a in actors.get_all_level_actors():
        if a.get_actor_label().startswith("BLK_") or a.get_actor_label() == "REF_LED":
            a.set_actor_hidden_in_game(True)
            a.set_is_temporarily_hidden_in_editor(True)
            # Escondido no basta: Lumen y las sombras siguen viendo la geometria escondida y
            # el blockout le hace sombra a la sala. Le quitamos todo efecto en la luz.
            for c in a.get_components_by_class(unreal.PrimitiveComponent):
                for prop, val in (("cast_shadow", False), ("affect_distance_field_lighting", False),
                                  ("affect_dynamic_indirect_lighting", False), ("visible_in_ray_tracing", False)):
                    try:
                        c.set_editor_property(prop, val)
                    except Exception:
                        pass

unreal.log("[IKEA] Sala '{}' lista en la carpeta '{}' del Outliner.".format(nombre, carpeta_outliner))
