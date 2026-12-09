"""
Exporta la sala de arte (.blend) a USD para importarla en Unreal.
Corre SIN abrir Blender, desde la Terminal:

  /Applications/Blender.app/Contents/MacOS/Blender -b "RUTA/archivo.blend" \
      -P "RUTA/IKEA_Navidad/Scripts/blender/exportar_usd.py" -- "RUTA/IKEA_Navidad/Importar/sala_vXXXX.usd"

Que hace:
  1. Excluye lo FISICO (sillon, tapete) y la camara de arte.
  2. Agrega 3 marcadores en el ORIGEN de Blender (MARKER_ORIGEN / MARKER_PROFUNDIDAD / MARKER_DERECHA)
     que el script de Unreal usa para orientar y escalar la sala sin adivinar ejes.
     La posicion final de la sala respecto al LED NO se decide aqui: se decide en Unreal (ANCLA_SALA).
  4. Exporta a USD: mallas, materiales (con texturas) y LUCES.
  No guarda ni modifica el .blend.
"""
import bpy, sys, os
from mathutils import Vector

# Colecciones que NO van a Unreal (son fisicas o de referencia)
EXCLUIR_COLECCIONES = {"Sofa", "Taipei Sofa", "TAGSPAR", "CAM"}

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
if not argv:
    raise SystemExit("Falta la ruta de salida: ... -- /ruta/sala_vXXXX.usd")
salida = os.path.abspath(argv[0])
os.makedirs(os.path.dirname(salida), exist_ok=True)


def recorrer(lc):
    yield lc
    for hijo in lc.children:
        yield from recorrer(hijo)


excluidas = []
for lc in recorrer(bpy.context.view_layer.layer_collection):
    if lc.name in EXCLUIR_COLECCIONES:
        lc.exclude = True
        excluidas.append(lc.name)
print("[IKEA] Colecciones excluidas:", excluidas)

# --- Ancla: el ORIGEN de la escena de arte ---
# El encuadre (donde queda la sala respecto al LED) se decide en Unreal con el actor ANCLA_SALA.
# Aqui solo marcamos el origen de Blender para que Unreal sepa orientar y escalar la sala.
ancla = Vector((0.0, 0.0, 0.0))

# --- Marcadores de alineacion (en Blender: +Y = hacia el fondo de la sala, +X = derecha) ---
# Son cubitos de 2 cm (no "empties"): el importador USD de Unreal no siempre crea actores para
# prims vacios, pero las mallas siempre llegan.
def cubito(nombre, centro, lado=0.02):
    h = lado / 2
    verts = [(x, y, z) for x in (-h, h) for y in (-h, h) for z in (-h, h)]
    caras = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]
    malla = bpy.data.meshes.new(nombre)
    malla.from_pydata(verts, [], caras)
    obj = bpy.data.objects.new(nombre, malla)
    obj.location = centro
    bpy.context.scene.collection.objects.link(obj)


for nombre, offset in (("MARKER_ORIGEN", (0, 0, 0)), ("MARKER_PROFUNDIDAD", (0, 1, 0)), ("MARKER_DERECHA", (1, 0, 0))):
    cubito(nombre, ancla + Vector(offset))
bpy.context.view_layer.update()

# --- Texturas WEBP -> PNG (Unreal no importa .webp) ---
convertidas = []
for img in bpy.data.images:
    es_webp = img.file_format == 'WEBP' or img.name.lower().endswith('.webp') or img.filepath.lower().endswith('.webp')
    if es_webp:
        img.file_format = 'PNG'
        if img.name.lower().endswith('.webp'):
            img.name = img.name[:-5] + '.png'
        convertidas.append(img.name)
print("[IKEA] Texturas WEBP convertidas a PNG:", len(convertidas), convertidas[:6])

# --- Exportar (solo pasamos opciones que existan en esta version de Blender) ---
props = {p.identifier for p in bpy.ops.wm.usd_export.get_rna_type().properties}
deseadas = dict(
    filepath=salida,
    selected_objects_only=False,
    visible_objects_only=True,
    export_animation=False,
    export_hair=False,
    export_uvmaps=True,
    export_normals=True,
    export_materials=True,
    generate_preview_surface=True,
    export_textures=True,
    export_textures_mode='NEW',
    overwrite_textures=True,
    relative_paths=True,
    export_lights=True,
    export_cameras=False,
    convert_world_material=False,
    root_prim_path="/sala",
    evaluation_mode='RENDER',
)
kwargs = {k: v for k, v in deseadas.items() if k in props}
print("[IKEA] Exportando a", salida)
resultado = bpy.ops.wm.usd_export(**kwargs)
print("[IKEA] Resultado:", resultado)
