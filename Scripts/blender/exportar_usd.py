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
# Modo decoracion:  ... -- /ruta/Importar/Deco/deco_o1.usd --deco 1   (1 = numero de opcion de este archivo)
OPCION_DECO = int(argv[argv.index("--deco") + 1]) if "--deco" in argv else None
MODO_DECO = OPCION_DECO is not None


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
NO_ES_DECORACION = {"GEO"}  # piezas fuente de arte (agujas, luces, bayas) en el origen: no van a ningun lado
escena = bpy.context.scene

objs_deco = set()
for col in bpy.data.collections:
    if col.name in COLECCIONES_DECORACION and col.name not in NO_ES_DECORACION:
        objs_deco.update(col.all_objects)
objs_geo = set()
for col in bpy.data.collections:
    if col.name in NO_ES_DECORACION:
        objs_geo.update(col.all_objects)

if not MODO_DECO:
    # SALA: fuera la decoracion. Ocultarla no basta (Blender 5 la escribe como prims "invisibles" y
    # Unreal la importa igual): la BORRAMOS de la escena en memoria (el .blend no se guarda).
    a_borrar = objs_deco | objs_geo
    for obj in list(a_borrar):
        bpy.data.objects.remove(obj, do_unlink=True)
    print("[IKEA] Objetos de decoracion fuera de la sala:", len(a_borrar))
    # Frame final: los muebles vienen animados ("se arman"); en el ultimo frame todo esta en su lugar
    escena.frame_set(escena.frame_end)
    # Piezas que Unreal debe recibir SEPARADAS (Unreal fusiona cada objeto con sus hijos en una sola malla):
    # las desemparentamos conservando su posicion. Asi a la tela/socket de la lampara les damos sombra/luz distinta.
    SEPARAR = ["Fabric", "Metal", "Glass.001"]
    separadas = []
    for nombre_obj in SEPARAR:
        o = bpy.data.objects.get(nombre_obj)
        if o is not None and o.parent is not None:
            mw = o.matrix_world.copy()
            o.parent = None
            o.matrix_world = mw
            separadas.append(nombre_obj)
    print("[IKEA] Piezas separadas para Unreal:", separadas)
    print("[IKEA] Exportando la sala en el frame", escena.frame_current, "de", escena.frame_start, "-", escena.frame_end)
else:
    from mathutils import Matrix
    import json as _json
    escena.frame_set(escena.frame_end)
    # Zona del pino (en el frame final, antes de borrar la sala)
    arbol = bpy.data.objects.get("Arbol_Navidad")
    if arbol:
        esq = [arbol.matrix_world @ Vector(c) for c in arbol.bound_box]
        pino_c = Vector(((min(v.x for v in esq) + max(v.x for v in esq)) / 2, (min(v.y for v in esq) + max(v.y for v in esq)) / 2))
        pino_r = max(max(v.x for v in esq) - min(v.x for v in esq), max(v.y for v in esq) - min(v.y for v in esq)) / 2 + 0.15
    else:
        pino_c, pino_r = None, 0
    # Unidad = objeto de decoracion mas alto cuyo padre NO es decoracion (+ todo lo que cuelga de el)
    def raiz(o):
        while o.parent is not None and o.parent in objs_deco:
            o = o.parent
        return o
    raices = sorted({raiz(o) for o in objs_deco}, key=lambda o: o.name)
    def descendientes(o):
        out = [o]
        for h in o.children:
            if h in objs_deco:
                out += descendientes(h)
        return out
    # Conservar decoracion + sus ancestros (para que las posiciones no cambien); borrar el resto
    conservar = set(objs_deco)
    for o in objs_deco:
        p = o.parent
        while p is not None:
            conservar.add(p)
            p = p.parent
    borrados = [o for o in bpy.data.objects if o not in conservar]
    for o in borrados:
        bpy.data.objects.remove(o, do_unlink=True)
    # Los ancestros que no son decoracion (p. ej. el Empty del pino) no deben dibujar nada
    print("[IKEA] Decoracion: {} objetos, {} unidades; borrados {} objetos de la sala".format(len(objs_deco), len(raices), len(borrados)))

    # Zona -> pregunta. P3 = pino, P1 = pared/techo (alto), P2 = centro (repisa, muebles)
    FORZAR_PREGUNTA = {"Farol": 2, "Gnomo_Rojo_LINK": 2}   # por nombre de la coleccion del elemento
    ALTURA_PARED = 2.0                 # metros (Blender), centro del elemento
    VISIBLES = ("MESH", "CURVE", "FONT", "SURFACE", "META", "LIGHT")
    def coleccion_de(o):
        return o.users_collection[0].name if o.users_collection else ""
    def centro_mundo(objs):
        pts = []
        for o in objs:
            if o.type in ("MESH", "CURVE", "FONT", "SURFACE", "META"):
                pts += [o.matrix_world @ Vector(c) for c in o.bound_box]
        if not pts:
            pts = [o.matrix_world.translation for o in objs]
        return Vector((sum(p.x for p in pts) / len(pts), sum(p.y for p in pts) / len(pts), sum(p.z for p in pts) / len(pts)))
    CERO = Matrix.Diagonal((0.0, 0.0, 0.0, 1.0))
    def relativa(o):
        """Transform respecto a su padre (sin el movimiento del padre). Asi el vuelo del pino
        (que en nuestra sala ya esta fijo) no se cuela en sus adornos.
        Si el padre esta en escala 0 (aun no aparece) la inversa no existe: lo tratamos como invisible."""
        if o.parent is None:
            return o.matrix_world.copy()
        if abs(o.parent.matrix_world.to_3x3().determinant()) < 1e-9:
            return CERO.copy()
        return o.parent.matrix_world.inverted() @ o.matrix_world
    def tiene_accion(o):
        return bool(o.animation_data and o.animation_data.action)
    # Cada objeto de decoracion se muestrea respecto a su padre; luego nos quedamos con los que se mueven
    S = Matrix.Diagonal((1.0, -1.0, 1.0, 1.0))  # Unreal invierte Y respecto a Blender/USD
    # Solo se mueven los objetos con animacion PROPIA (keyframes). Los adornos que solo cuelgan del pino
    # no tienen: en la sala el pino ya esta, asi que usan el "pop" de Unreal.
    con_accion = [o for o in objs_deco if tiene_accion(o)]
    finales = {o: relativa(o) for o in con_accion}
    muestras = {o: [] for o in con_accion}
    for f in range(escena.frame_start, escena.frame_end + 1):
        escena.frame_set(f)
        for o in con_accion:
            rel = relativa(o)
            muestras[o].append(CERO.copy() if rel == CERO else finales[o].inverted_safe() @ rel)
    escena.frame_set(escena.frame_end)
    fps = escena.render.fps / escena.render.fps_base
    identidad = Matrix.Identity(4)
    def frames_con_cambio(o):
        return [i for i, m in enumerate(muestras[o])
                if any(abs(m[a][b] - identidad[a][b]) > 1e-4 for a in range(4) for b in range(4))]
    elementos, omitidos = [], []
    for r in raices:
        objs = descendientes(r)
        if not any(o.type in VISIBLES for o in objs):
            omitidos.append(r.name)
            continue
        col = coleccion_de(r)
        c = centro_mundo(objs)
        if col in FORZAR_PREGUNTA:
            pregunta = FORZAR_PREGUNTA[col]
        elif pino_c is not None and (Vector((c.x, c.y)) - pino_c).length < pino_r:
            pregunta = 3
        elif c.z > ALTURA_PARED:
            pregunta = 1
        else:
            pregunta = 2
        # Objetos del elemento que se mueven (la raiz y tambien hijos con animacion propia, p. ej. estrellas)
        moviles = {o: frames_con_cambio(o) for o in objs if o in muestras}
        moviles = {o: fr for o, fr in moviles.items() if fr}
        animados = []
        if moviles:
            ini = min(fr[0] for fr in moviles.values())
            fin = min(max(fr[-1] for fr in moviles.values()) + 1, escena.frame_end - escena.frame_start)
            for o in sorted(moviles, key=lambda x: x.name):
                cuadros = []
                for m in muestras[o][ini:fin + 1]:
                    t, q, e = (S @ m @ S).decompose()
                    cuadros.append([round(t.x * 100, 4), round(t.y * 100, 4), round(t.z * 100, 4),
                                    round(q.x, 6), round(q.y, 6), round(q.z, 6), round(q.w, 6),
                                    round(e.x, 5), round(e.y, 5), round(e.z, 5)])
                animados.append(dict(objeto=o.name, cuadros=cuadros))
            retraso, duracion = ini / fps, (fin - ini) / fps
        else:
            retraso, duracion = 0.0, 0.0
        luces = [o.name for o in objs if o.type == "LIGHT"]
        elementos.append(dict(nombre=r.name, coleccion=col, pregunta=pregunta, opcion=OPCION_DECO,
                              objetos=[o.name for o in objs], centro=[round(c.x, 3), round(c.y, 3), round(c.z, 3)],
                              retraso=round(retraso, 4), duracion=round(duracion, 4), fps=fps,
                              animados=animados, luces=luces))
    if omitidos:
        print("[IKEA] Elementos sin geometria (omitidos):", omitidos)
    ruta_deco = os.path.splitext(salida)[0] + "_decoracion.json"
    with open(ruta_deco, "w", encoding="utf-8") as fjs:
        _json.dump(dict(opcion=OPCION_DECO, fps=fps, elementos=elementos), fjs, indent=1, ensure_ascii=False)
    print("[IKEA] Decoracion -> " + ruta_deco)
    for e in sorted(elementos, key=lambda e: (e["pregunta"], e["coleccion"], e["nombre"])):
        print("[IKEA]   P{} O{}  {:24s} col={:24s} anim={:>5.2f}s desde {:>5.2f}s  objetos={:<3d} animados={}{}".format(
            e["pregunta"], e["opcion"], e["nombre"][:24], e["coleccion"][:24], e["duracion"], e["retraso"], len(e["objetos"]),
            len(e["animados"]), "  luces={}".format(e["luces"]) if e["luces"] else ""))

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


def exr_a_png(img, ruta_exr):
    """Unreal importa los .exr como textura HDR y las normales/rugosidad salen mal (el piso quedaba con la
    normal inclinada). Copiamos los pixeles tal cual (datos, sin gestion de color) a un PNG."""
    import numpy as np
    png = os.path.splitext(ruta_exr)[0] + ".png"
    if os.path.dirname(png) != carpeta_png:
        png = os.path.join(carpeta_png, os.path.basename(png))
    w, h = img.size
    px = np.empty(w * h * 4, dtype=np.float32)
    img.pixels.foreach_get(px)
    nueva = bpy.data.images.new("ikea_tmp_png", w, h, alpha=True, float_buffer=False, is_data=True)
    nueva.pixels.foreach_set(np.clip(px, 0.0, 1.0))
    nueva.filepath_raw = png
    nueva.file_format = 'PNG'
    nueva.save()
    bpy.data.images.remove(nueva)
    print("[IKEA] EXR -> PNG:", os.path.basename(png))
    return png


def archivo_de(img):
    """Ruta en disco de la imagen; si esta empacada o no existe, guarda un PNG en textures_png."""
    if img is None:
        return None
    ruta = _archivo_de(img)
    es_dato = img.colorspace_settings.is_data or img.colorspace_settings.name in ("Non-Color", "Raw", "Linear")
    if ruta and ruta.lower().endswith(".exr") and es_dato:   # solo mapas de datos (normal, rugosidad)
        try:
            return exr_a_png(img, ruta)
        except Exception as e:
            print("[IKEA] ERROR convirtiendo EXR", img.name, e)
    return ruta


def _archivo_de(img):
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
    if not getattr(mat, "use_nodes", True) if bpy.app.version < (5, 0, 0) else False:  # Blender 5: siempre usa nodos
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
    if nodo.type == "MIX" and getattr(nodo, "data_type", "") == "RGBA" and nodo.blend_type == "MIX":
        # Mix normal con factor fijo en 0 o 1 = "usa A" o "usa B" (arte lo usa como interruptor).
        ent = [i for i in nodo.inputs if i.enabled]
        fac = next((i for i in ent if i.name in ("Factor", "Fac")), None)
        colores = [i for i in ent if i.type == "RGBA"]
        if fac is not None and not fac.is_linked and len(colores) == 2:
            elegido = colores[1] if fac.default_value >= 0.5 else colores[0]
            if 0.05 < fac.default_value < 0.95:
                notas.append("mix {:.2f} aproximado al lado mas fuerte".format(fac.default_value))
            return seguir_color(elegido, receta, notas)
    if nodo.type == "CURVE_RGB":
        # RGB Curves -> lo aproximamos como un tinte por canal (ganancia que mejor ajusta la curva).
        # Asi la madera de la lampara y similares salen con el tono que les dio arte.
        m = nodo.mapping
        try:
            m.initialize()
        except Exception:
            pass
        xs = [0.1, 0.25, 0.4, 0.55, 0.7, 0.85]
        g = []
        for c in range(3):
            ys = [m.evaluate(m.curves[c], m.evaluate(m.curves[3], x)) for x in xs]
            g.append(sum(x * y for x, y in zip(xs, ys)) / sum(x * x for x in xs))
        f = nodo.inputs["Fac"].default_value if not nodo.inputs["Fac"].is_linked else 1.0
        receta["tinte"] = [t * (1 - f + f * gi) for t, gi in zip(receta["tinte"], g)]
        notas.append("RGB Curves aproximado como tinte ({:.2f}, {:.2f}, {:.2f})".format(*g))
        return seguir_color(nodo.inputs["Color"], receta, notas)
    notas.append("nodo no soportado en color: " + nodo.bl_idname)
    return False


def mapeo_de(texs):
    """(escala, rotacion_z en radianes) del primer nodo Mapping que alimente alguna de estas texturas."""
    for t in texs:
        sock = t.inputs.get("Vector")
        n = origen(sock) if sock is not None else None
        while n is not None and n.type == "REROUTE":
            n = origen(n.inputs[0])
        if n is None or n.type != "MAPPING":
            continue
        sc = n.inputs["Scale"]
        if sc.is_linked:
            v = sc.links[0].from_node
            escala = float(v.outputs[0].default_value) if v.type == "VALUE" else 1.0
        else:
            escala = float(sc.default_value[0])
        return escala, float(n.inputs["Rotation"].default_value[2])
    return 1.0, 0.0


materiales_ajuste, no_soportados = [], []
for nombre_mat, objs in sorted(usados.items()):
    if nombre_mat in productos:
        continue
    mat = bpy.data.materials[nombre_mat]
    if not getattr(mat, "use_nodes", True) if bpy.app.version < (5, 0, 0) else False:  # Blender 5: siempre usa nodos
        continue
    bsdf = next((n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
    if bsdf is None:
        continue
    origen_color = origen(bsdf.inputs["Base Color"])
    if origen_color is not None and origen_color.type == "TEX_IMAGE":
        continue  # el USD lo trae bien
    a = bsdf.inputs["Alpha"]
    if a.is_linked and a.links[0].from_node.type == "TEX_IMAGE" and a.links[0].from_socket.name == "Color":
        # Recorte con una mascara aparte (hojas de la planta): M_IKEA_Ajuste no recorta y perderian la silueta.
        # (Los cuadros usan el alfa de su propia imagen y siguen por aqui, como antes.)
        continue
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
    if nmap is not None and nmap.type == "NORMAL_MAP":
        receta["normal_fuerza"] = float(nmap.inputs["Strength"].default_value)
    # Escala y rotacion de las UV (nodo Mapping antes de las texturas). Sin esto, el piso salia con las
    # tablas giradas 90 grados y el relieve de la pared estirado (escala 1 en un muro de 9 m).
    texs = [n for n in mat.node_tree.nodes if n.type == "TEX_IMAGE"]
    escala, rot = mapeo_de(texs)
    receta["uv_escala"] = escala
    receta["uv_rot"] = rot
    receta["notas"] = notas
    materiales_ajuste.append(receta)

ruta_json = os.path.splitext(salida)[0] + "_materiales.json"
with open(ruta_json, "w", encoding="utf-8") as f:
    json.dump({"producto": materiales_producto, "ajuste": materiales_ajuste}, f, indent=2, ensure_ascii=False)
print("[IKEA] Materiales de producto:", len(materiales_producto), "| con ajuste de color:", len(materiales_ajuste), "->", ruta_json)
print("[IKEA] Sin traducir (van a la tabla manual de Unreal):", no_soportados)

# --- Mapas UV sobrantes ---
# Si una malla trae 2+ mapas UV, el USD los lleva todos y Unreal puede usar el equivocado como UV0.
# Caso real: el pino trae "UVMap" (el bueno) y "UVChannel_1", que en las hojas vale (0,0) en todos
# los vertices -> las hojas leen la esquina transparente de la textura y desaparecen.
# Dejamos solo el mapa de render activo (y los que algun nodo de sus materiales pida por nombre).
quitados = []
for me in {o.data for o in bpy.data.objects if o.type == "MESH" and o.data is not None}:
    uvs = getattr(me, "uv_layers", None)
    if uvs is None or len(uvs) < 2:
        continue
    usados = set()
    for mat in me.materials:
        if mat and getattr(mat, "node_tree", None):
            for n in mat.node_tree.nodes:
                nombre_uv = getattr(n, "uv_map", "")
                if nombre_uv:
                    usados.add(nombre_uv)
    activo = next((u.name for u in uvs if u.active_render), uvs[0].name)
    for nombre_uv in [u.name for u in uvs]:
        if nombre_uv != activo and nombre_uv not in usados:
            try:
                uvs.remove(uvs[nombre_uv])
                quitados.append("{}:{}".format(me.name, nombre_uv))
            except Exception as e:   # mallas enlazadas desde otra biblioteca no se pueden editar
                print("[IKEA] No pude quitar UV", me.name, nombre_uv, e)
print("[IKEA] Mapas UV sobrantes quitados:", quitados)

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
