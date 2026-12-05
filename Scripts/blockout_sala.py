"""
Blockout v2 de la sala IKEA, a escala real (cm), calculado desde
Docs/Referencias/03_foto_final_v2.png (render 3:2 de arte), con la geometria real:
Sony A7 III + 50 mm a 0.90 m de altura y a 5.25 m del LED.

Convencion del nivel (igual que OffAxisCineCameraComponent):
  - Plano del LED en X = 0 (4 x 3 m, de Y -200 a 200, Z 0 a 300).
  - La sala virtual vive DETRAS del LED (X > 0). Pared del fondo a ~2.25 m del LED.
  - La camara (BP_CamaraLED) va en (-525, 0, 90), rotacion 0.
  - Lo que existe fisicamente (sillon) se crea como REF_ y queda OCULTO EN EL JUEGO:
    solo sirve para ver en el editor que tapa.

- Todo con prefijo BLK_ (y REF_) en la carpeta "Blockout".
- Se puede correr varias veces: primero borra los BLK_/REF_Sillon anteriores.
- Una sola transaccion: Cmd+Z deshace todo el script.

Como correrlo: Tools > Execute Python Script... y elegir este archivo.
"""
import unreal

actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)

MESHES = {
    "cube": unreal.EditorAssetLibrary.load_asset("/Engine/BasicShapes/Cube"),
    "cyl": unreal.EditorAssetLibrary.load_asset("/Engine/BasicShapes/Cylinder"),
    "sphere": unreal.EditorAssetLibrary.load_asset("/Engine/BasicShapes/Sphere"),
    "cone": unreal.EditorAssetLibrary.load_asset("/Engine/BasicShapes/Cone"),
}

# (nombre, forma, x0, x1, y0, y1, z0, z1) en cm.
# X = profundidad detras del LED, Y = izquierda(-)/derecha(+), Z = altura desde el piso real.
PIEZAS = [
    # --- Cuarto (sin techo por ahora: llega en la leccion de iluminacion) ---
    # Paredes de 4 m: el rayo que pasa por el borde de ARRIBA del LED pega en la pared del fondo a ~3.9 m.
    ("Piso",              "cube",    0, 235, -310,  310,  -2,   0),
    ("ParedFondo",        "cube",  225, 235, -310,  310,   0, 400),
    ("ParedIzq",          "cube",    0, 235, -310, -300,   0, 400),
    ("ParedDer",          "cube",    0, 235,  300,  310,   0, 400),
    ("Zoclo",             "cube",  223, 225, -300,  300,   0,   8),
    # --- Muebles y decoracion base (sala generica) ---
    ("Vitrina",           "cube",  185, 225, -239, -145,   0, 197),
    ("CuadroSupIzq",      "cube",  222, 225,  -98,  -64, 175, 220),
    ("CuadroInfIzq",      "cube",  222, 225,  -98,  -64, 146, 173),
    ("CuadroCentro",      "cube",  222, 225,  -41,   42, 148, 208),
    ("CuadroDer",         "cube",  222, 225,   63,  100, 149, 195),
    ("Repisa",            "cube",  210, 225,  -93,   92, 108, 114),
    ("Lampara_Base",      "cyl",   180, 210,  107,  137,   0,   2),
    ("Lampara_Poste",     "cyl",   193, 197,  120,  124,   2, 122),
    ("Lampara_Pantalla",  "cyl",   174, 216,  101,  143, 122, 156),
    ("Pino_Maceta",       "cyl",   137, 176,  183,  222,   0,  24),
    ("Pino",              "cone",  106, 208,  151,  253,  24, 232),
    # Parte virtual del tapete: continua al tapete fisico que esta frente al LED
    ("TapeteVirtual",     "cube",    0,  45, -153,  160,   0,   1),
]

# Referencias de objetos FISICOS: visibles en el editor, ocultas en el juego.
REFERENCIAS = [
    ("Sillon",            "cube",  -60,   0, -118,  118,   0,  94),
]


def borrar_anterior():
    for a in actors.get_all_level_actors():
        label = a.get_actor_label()
        if label.startswith("BLK_") or label.startswith("REF_Sillon"):
            actors.destroy_actor(a)


def crear(prefijo, nombre, forma, x0, x1, y0, y1, z0, z1):
    centro = unreal.Vector((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2)
    escala = unreal.Vector((x1 - x0) / 100, (y1 - y0) / 100, (z1 - z0) / 100)  # formas basicas = 100 cm
    a = actors.spawn_actor_from_object(MESHES[forma], centro, unreal.Rotator(0, 0, 0))
    a.set_actor_scale3d(escala)
    a.set_actor_label(prefijo + nombre)
    a.set_folder_path("Blockout")
    return a


with unreal.ScopedEditorTransaction("Blockout Sala IKEA v2"):
    borrar_anterior()
    for p in PIEZAS:
        crear("BLK_", *p)
    for p in REFERENCIAS:
        crear("REF_", *p).set_actor_hidden_in_game(True)
    # La prueba del LED ya cumplio: que se vea en el editor pero no en el juego
    for a in actors.get_all_level_actors():
        if a.get_actor_label() == "REF_LED":
            a.set_actor_hidden_in_game(True)
        if a.get_actor_label().startswith("BP_CamaraLED"):
            unreal.log("BP_CamaraLED en {} (deberia ser -525, 0, 90)".format(a.get_actor_location()))

unreal.log("Blockout v2 listo: {} piezas + {} referencias en 'Blockout'.".format(len(PIEZAS), len(REFERENCIAS)))
