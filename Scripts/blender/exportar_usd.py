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
# Cambiar solo file_format no basta: el exportador USD copia el archivo original (.webp).
# Por eso guardamos un PNG real en Importar/textures_png y reemplazamos la imagen en todos sus usos.
carpeta_png = os.path.join(os.path.dirname(os.path.abspath(salida)), "textures_png")
os.makedirs(carpeta_png, exist_ok=True)
convertidas, fallidas = [], []
for img in list(bpy.data.images):
    ruta = (img.filepath or "").lower()
    es_webp = img.file_format == 'WEBP' or img.name.lower().endswith('.webp') or ruta.endswith('.webp')
    if not es_webp:
        continue
    # Ojo: "Basecolor_0.001" NO tiene extension; el ".001" es el sufijo de Blender para nombres repetidos.
    # Solo quitamos extensiones reales y cambiamos los puntos por "_" para que cada imagen tenga su propio PNG.
    base = img.name
    for ext in (".webp", ".png", ".jpg", ".jpeg"):
        if base.lower().endswith(ext):
            base = base[:-len(ext)]
    base = base.replace(".", "_").replace("/", "_").replace("\\", "_")
    png = os.path.join(carpeta_png, base + ".png")
    try:
        img.file_format = 'PNG'
        img.save(filepath=png)
        nueva = bpy.data.images.load(png, check_existing=False)
        nueva.colorspace_settings.name = img.colorspace_settings.name  # Non-Color para metal/rugosidad/normales
        nueva.alpha_mode = img.alpha_mode
        img.user_remap(nueva)
        nueva.name = base + ".png"
        convertidas.append(nueva.name)
    except Exception as e:
        fallidas.append("{} ({})".format(img.name, e))
print("[IKEA] Texturas WEBP convertidas a PNG:", len(convertidas), convertidas[:6])
if fallidas:
    print("[IKEA] ERROR convirtiendo WEBP:", fallidas)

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
