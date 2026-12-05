"""
Crea (o actualiza) los 9 Data Assets de las opciones del quiz en /Game/IKEA/Data:
DA_P1_O1 ... DA_P3_O3, de la clase C++ UOpcionDecoracion.

Por ahora con nombres y colores de placeholder. Cuando el equipo defina que objeto es cada
opcion, se cambia la tabla OPCIONES y se vuelve a correr (no duplica: actualiza).

Como correrlo: Tools > Execute Python Script...
"""
import unreal

CARPETA = "/Game/IKEA/Data"

# (pregunta, opcion, nombre, color RGB)
OPCIONES = [
    (1, 1, "Pregunta 1 - Opcion 1", (0.9, 0.1, 0.1)),
    (1, 2, "Pregunta 1 - Opcion 2", (0.9, 0.5, 0.1)),
    (1, 3, "Pregunta 1 - Opcion 3", (0.9, 0.8, 0.1)),
    (2, 1, "Pregunta 2 - Opcion 1", (0.1, 0.7, 0.2)),
    (2, 2, "Pregunta 2 - Opcion 2", (0.1, 0.7, 0.6)),
    (2, 3, "Pregunta 2 - Opcion 3", (0.1, 0.4, 0.9)),
    (3, 1, "Pregunta 3 - Opcion 1", (0.5, 0.2, 0.9)),
    (3, 2, "Pregunta 3 - Opcion 2", (0.9, 0.2, 0.7)),
    (3, 3, "Pregunta 3 - Opcion 3", (0.6, 0.6, 0.6)),
]

clase = unreal.OpcionDecoracion  # la clase C++ UOpcionDecoracion (sin la U)
tools = unreal.AssetToolsHelpers.get_asset_tools()
lib = unreal.EditorAssetLibrary

for pregunta, opcion, nombre, (r, g, b) in OPCIONES:
    nombre_asset = "DA_P{}_O{}".format(pregunta, opcion)
    ruta = "{}/{}".format(CARPETA, nombre_asset)

    if lib.does_asset_exist(ruta):
        asset = lib.load_asset(ruta)
    else:
        factory = unreal.DataAssetFactory()
        factory.set_editor_property("data_asset_class", clase)
        asset = tools.create_asset(nombre_asset, CARPETA, clase, factory)

    asset.set_editor_property("pregunta", pregunta)
    asset.set_editor_property("opcion", opcion)
    asset.set_editor_property("nombre", unreal.Text(nombre))
    asset.set_editor_property("color_debug", unreal.LinearColor(r, g, b, 1.0))
    lib.save_loaded_asset(asset)
    unreal.log("Listo: {}".format(ruta))

unreal.log("9 opciones del quiz creadas/actualizadas en {}".format(CARPETA))
