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
  3. Convierte texturas .webp a PNG y escribe <sala>_materiales.json (materiales de producto IKEA).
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

# --- Decoracion: NO va en la sala (llega por su propio camino, con su animacion) ---
# Ocultamos todos sus objetos (aunque la coleccion tambien cuelgue de otro lado, p. ej. light linking).
# GEO = piezas fuente de arte (agujas, luces, bayas) que viven en el origen: tampoco van.
COLECCIONES_DECORACION = {"Decoracion_A", "Decoracion_Compartida", "GEO"}
# Ocultarlos no basta: el exportador USD de Blender 5 los escribe como prims "invisibles" y Unreal
# los importa igual. Los BORRAMOS de la escena en memoria (el .blend no se guarda).
a_borrar = set()
for col in bpy.data.collections:
    if col.name in COLECCIONES_DECORACION:
        a_borrar.update(col.all_objects)
ocultos = len(a_borrar)
for obj in list(a_borrar):
    bpy.data.objects.remove(obj, do_unlink=True)
print("[IKEA] Objetos de decoracion fuera de la sala:", ocultos)

# --- Frame final: los muebles vienen animados ("se arman"); en el ultimo frame todo esta en su lugar ---
escena = bpy.context.scene
escena.frame_set(escena.frame_end)
print("[IKEA] Exportando la sala en el frame", escena.frame_current, "de", escena.frame_start, "-", escena.frame_end)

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

# --- Nombres de material seguros ---
# En Blender -> USD -> Unreal, un numero al final del nombre se toma como "numero de copia" y se pierde
# ("pintura-2026-09-21-18" llega como "..._2026_09_21"), y dos materiales pueden terminar con el mismo nombre.
# Renombramos (solo en memoria, el .blend no se guarda) a letras/numeros/_ terminando en "_mat".
import re
usados_nombres = set()
for mat in list(bpy.data.materials):  # list(): al renombrar, Blender reordena y repetiria algunos
    seguro = re.sub(r"[^A-Za-z0-9_]", "_", mat.name).strip("_") or "material"
    if seguro[0].isdigit():
        seguro = "m_" + seguro
    seguro = seguro[:54]  # Blender corta los nombres a 63 caracteres: dejamos espacio para el sufijo
    candidato, n = seguro + "_mat", 0
    while candidato in usados_nombres:
        n += 1
        candidato = "{}_{}_mat".format(seguro, chr(ord("a") + n - 1) if n <= 26 else n)
    usados_nombres.add(candidato)
    mat.name = candidato
print("[IKEA] Materiales renombrados con sufijo _mat:", len(usados_nombres))

# --- Materiales de producto IKEA (metal/rugosidad empacados, recorte por alfa) ---
# El exportador USD no entiende Separate Color ni el recorte por alfa con nodos Math.
# Escribimos <sala>_materiales.json para que importar_sala.py arme esos materiales en Unreal
# con M_IKEA_Producto (texturas + valores), sin tocar nada a mano.
import json


def archivo_de(img):
    """Ruta en disco de la imagen; si esta empacada o no existe, guarda un PNG en textures_png."""
    if img is None:
        return None
    ruta = bpy.path.abspath(img.filepath) if img.filepath else ""
    if ruta and os.path.isfile(ruta) and not img.packed_file:
        return ruta
    base = img.name
    for ext in (".webp", ".png", ".jpg", ".jpeg"):
        if base.lower().endswith(ext):
            base = base[:-len(ext)]
    # Se guarda en su MISMO formato: cambiar img.file_format aqui haria que el USD apunte a un archivo que no existe
    ext = {"JPEG": ".jpg", "PNG": ".png", "TARGA": ".tga", "OPEN_EXR": ".exr", "TIFF": ".tif"}.get(img.file_format, ".png")
    copia = os.path.join(carpeta_png, base.replace(".", "_").replace("/", "_") + ext)
    try:
        img.save(filepath=copia)
        return copia
    except Exception as e:
        print("[IKEA] ERROR guardando", img.name, e)
        return None


def origen(socket):
    return socket.links[0].from_node if socket is not None and socket.is_linked else None


def imagen_arriba(nodo, profundidad=4):
    """Primera Image Texture subiendo por las conexiones (para Alpha -> Math -> Image)."""
    if nodo is None or profundidad < 0:
        return None
    if nodo.type == "TEX_IMAGE":
        return nodo
    for inp in nodo.inputs:
        if inp.enabled and inp.is_linked:
            r = imagen_arriba(inp.links[0].from_node, profundidad - 1)
            if r:
                return r
    return None


materiales_producto = []
usados = {}
for obj in bpy.context.view_layer.objects:
    if obj.type == "MESH" and obj.visible_get():
        for slot in obj.material_slots:
            if slot.material:
                usados.setdefault(slot.material.name, []).append(obj.name)
for nombre_mat, objs in sorted(usados.items()):
    mat = bpy.data.materials[nombre_mat]
    if not getattr(mat, "use_nodes", True):  # Blender 5: siempre usa nodos
        continue
    bsdf = next((n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
    if bsdf is None:
        continue
    color = origen(bsdf.inputs["Base Color"])
    if color is None or color.type != "TEX_IMAGE":
        continue  # los ajustes de color (Color Ramp, Hue/Sat...) van por otro camino
    met, rug = origen(bsdf.inputs["Metallic"]), origen(bsdf.inputs["Roughness"])
    sep = met if met is not None and met.type == "SEPARATE_COLOR" else (rug if rug is not None and rug.type == "SEPARATE_COLOR" else None)
    tex_mr = imagen_arriba(origen(sep.inputs["Color"])) if sep else None
    alfa = origen(bsdf.inputs["Alpha"])
    tex_alfa = imagen_arriba(alfa) if alfa is not None else None
    if tex_mr is None and tex_alfa is None:
        continue  # el USD ya lo trae bien
    nmap = origen(bsdf.inputs["Normal"])
    tex_n = imagen_arriba(origen(nmap.inputs["Color"])) if nmap is not None and nmap.type == "NORMAL_MAP" else None
    materiales_producto.append(dict(
        material=nombre_mat,
        objetos=objs,
        color=archivo_de(color.image),
        metalrug=archivo_de(tex_mr.image) if tex_mr else None,
        normal=archivo_de(tex_n.image) if tex_n else None,
        recorte=tex_alfa is not None,
        rugosidad=float(bsdf.inputs["Roughness"].default_value),
        metal=float(bsdf.inputs["Metallic"].default_value),
    ))

# --- Materiales con AJUSTE DE COLOR (Hue/Sat/Value, Brightness/Contrast, Mix multiplicar, color plano) ---
# Recetas para M_IKEA_Ajuste: color = (ColorTex o ColorBase) * Tinte * Brillo.
# Lo que no sabemos traducir (Color Ramp, RGB Curves...) se reporta y va a la tabla manual de Unreal.
productos = {m["material"] for m in materiales_producto}


def seguir_color(socket, receta, notas):
    """Recorre la cadena de Base Color hacia atras. Devuelve False si hay un nodo que no sabemos traducir."""
    if not socket.is_linked:
        receta["color_base"] = list(socket.default_value)[:3]
        return True
    nodo = socket.links[0].from_node
    if nodo.type == "TEX_IMAGE":
        receta["color"] = archivo_de(nodo.image)
        return receta["color"] is not None
    if nodo.type == "HUE_SAT":
        receta["brillo"] *= nodo.inputs["Value"].default_value
        if abs(nodo.inputs["Hue"].default_value - 0.5) > 0.02 or abs(nodo.inputs["Saturation"].default_value - 1) > 0.15:
            notas.append("hue/sat ignorados (h={:.3f} s={:.2f})".format(nodo.inputs["Hue"].default_value, nodo.inputs["Saturation"].default_value))
        return seguir_color(nodo.inputs["Color"], receta, notas)
    if nodo.type == "BRIGHTCONTRAST":
        b, c = nodo.inputs["Bright"].default_value, nodo.inputs["Contrast"].default_value
        if abs(b) > 0.02 or abs(c) > 0.02:
            notas.append("brightness/contrast aproximado (b={:.2f} c={:.2f})".format(b, c))
            receta["brillo"] *= max(0.0, 1.0 + c + b)
        return seguir_color(nodo.inputs["Color"], receta, notas)
    if nodo.type == "MIX" and getattr(nodo, "data_type", "") == "RGBA" and nodo.blend_type == "MULTIPLY":
        ent = [i for i in nodo.inputs if i.enabled]
        fac = next((i for i in ent if i.name in ("Factor", "Fac")), None)
        colores = [i for i in ent if i.type == "RGBA"]
        if fac is None or fac.is_linked or len(colores) != 2:
            return False
        ligado = [c for c in colores if c.is_linked]
        fijo = [c for c in colores if not c.is_linked]
        if len(ligado) != 1 or len(fijo) != 1:
            return False
        f = fac.default_value
        receta["tinte"] = [1 - f + f * x for x in list(fijo[0].default_value)[:3]]
        return seguir_color(ligado[0], receta, notas)
    notas.append("nodo no soportado en color: " + nodo.bl_idname)
    return False


materiales_ajuste, no_soportados = [], []
for nombre_mat, objs in sorted(usados.items()):
    if nombre_mat in productos:
        continue
    mat = bpy.data.materials[nombre_mat]
    if not getattr(mat, "use_nodes", True):  # Blender 5: siempre usa nodos
        continue
    bsdf = next((n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
    if bsdf is None:
        continue
    origen_color = origen(bsdf.inputs["Base Color"])
    if origen_color is not None and origen_color.type == "TEX_IMAGE":
        continue  # el USD lo trae bien
    receta, notas = dict(material=nombre_mat, objetos=objs, brillo=1.0, tinte=[1.0, 1.0, 1.0]), []
    if not seguir_color(bsdf.inputs["Base Color"], receta, notas):
        no_soportados.append("{} ({})".format(nombre_mat, "; ".join(notas)))
        continue
    rug = origen(bsdf.inputs["Roughness"])
    if rug is not None and rug.type == "TEX_IMAGE":
        receta["rugosidad_tex"] = archivo_de(rug.image)
    else:
        receta["rugosidad"] = float(bsdf.inputs["Roughness"].default_value) if rug is None else 0.6
    nmap = origen(bsdf.inputs["Normal"])
    tex_n = imagen_arriba(origen(nmap.inputs["Color"])) if nmap is not None and nmap.type == "NORMAL_MAP" else None
    receta["normal"] = archivo_de(tex_n.image) if tex_n else None
    receta["notas"] = notas
    materiales_ajuste.append(receta)

ruta_json = os.path.splitext(salida)[0] + "_materiales.json"
with open(ruta_json, "w", encoding="utf-8") as f:
    json.dump({"producto": materiales_producto, "ajuste": materiales_ajuste}, f, indent=2, ensure_ascii=False)
print("[IKEA] Materiales de producto:", len(materiales_producto), "| con ajuste de color:", len(materiales_ajuste), "->", ruta_json)
print("[IKEA] Sin traducir (van a la tabla manual de Unreal):", no_soportados)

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
