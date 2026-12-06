"""
Crea (o actualiza) los 9 Data Assets de las opciones del quiz en /Game/IKEA/Data:
DA_P1_O1 ... DA_P3_O3, de la clase C++ UOpcionDecoracion.

Con los IDs reales del touch (protocolo v1) y colores de placeholder. Cuando el equipo defina que objeto es cada
opcion, se cambia la tabla OPCIONES y se vuelve a correr (no duplica: actualiza).

Como correrlo: Tools > Execute Python Script...
"""
import unreal

CARPETA = "/Game/IKEA/Data"

# (pregunta, opcion, nombre, color RGB)
# (pregunta, opcion, questionId, optionId, nombre, color RGB)
# IDs = los del touch (src/shared/quiz.ts del kit 0.2.0). Los nombres son los textos de los botones.
OPCIONES = [
    (1, 1, "christmas-style", "joy-play",               "Con alegria y juego",          (0.9, 0.1, 0.1)),
    (1, 2, "christmas-style", "calm-closeness",         "Con calma y cercania",         (0.9, 0.5, 0.1)),
    (1, 3, "christmas-style", "excitement-surprise",    "Con emocion y sorpresa",       (0.9, 0.8, 0.1)),
    (2, 1, "being-together",  "laugh-together",         "Reirnos de todo",              (0.1, 0.7, 0.2)),
    (2, 2, "being-together",  "unhurried-conversation", "Platicar sin prisa",           (0.1, 0.7, 0.6)),
    (2, 3, "being-together",  "new-memories",           "Crear nuevos recuerdos",       (0.1, 0.4, 0.9)),
    (3, 1, "christmas-memory", "fun-moments",           "Momentos divertidos",          (0.5, 0.2, 0.9)),
    (3, 2, "christmas-memory", "peace",                 "Una sensacion de paz",         (0.9, 0.2, 0.7)),
    (3, 3, "christmas-memory", "meet-again",            "Ganas de volver a reunirnos",  (0.6, 0.6, 0.6)),
]

clase = unreal.OpcionDecoracion  # la clase C++ UOpcionDecoracion (sin la U)
tools = unreal.AssetToolsHelpers.get_asset_tools()
lib = unreal.EditorAssetLibrary

for pregunta, opcion, question_id, option_id, nombre, (r, g, b) in OPCIONES:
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
    asset.set_editor_property("question_id", question_id)
    asset.set_editor_property("option_id", option_id)
    asset.set_editor_property("nombre", unreal.Text(nombre))
    asset.set_editor_property("color_debug", unreal.LinearColor(r, g, b, 1.0))
    lib.save_loaded_asset(asset)
    unreal.log("Listo: {}".format(ruta))

unreal.log("9 opciones del quiz creadas/actualizadas en {}".format(CARPETA))
