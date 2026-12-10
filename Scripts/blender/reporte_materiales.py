"""
Reporte de materiales del .blend: para cada material dice si llega bien a Unreal por USD
(SIMPLE) o si usa nodos que el exportador se salta (COMPLEJO), y lista sus nodos con valores
(colores de Color Ramp, Brightness/Contrast, Mix, etc.) para recrearlo en Unreal.

Uso (headless, igual que la exportacion):
  /Applications/Blender.app/Contents/MacOS/Blender -b "<archivo.blend>" -P ".../Scripts/blender/reporte_materiales.py" -- ".../Importar/reporte_materiales.txt"
"""
import bpy, sys, os

argv = sys.argv
salida = argv[argv.index("--") + 1] if "--" in argv and len(argv) > argv.index("--") + 1 else \
    os.path.join(os.path.dirname(bpy.data.filepath), "reporte_materiales.txt")

CLAVES_BSDF = {"Base Color", "Metallic", "Roughness", "IOR", "Alpha", "Normal",
               "Transmission Weight", "Emission Color", "Emission Strength", "Coat Weight"}


def fmt(v):
    try:
        return "(" + ", ".join("{:.3f}".format(x) for x in list(v)) + ")"
    except TypeError:
        return "{:.3f}".format(v) if isinstance(v, float) else str(v)


def srgb_hex(c):
    def f(x):
        x = max(0.0, min(1.0, x))
        return 12.92 * x if x <= 0.0031308 else 1.055 * (x ** (1 / 2.4)) - 0.055
    return "#" + "".join("{:02X}".format(int(round(f(x) * 255))) for x in list(c)[:3])


def describir(nodo, nivel, lineas, vistos):
    pad = "  " * nivel
    extra = ""
    if nodo.type == "TEX_IMAGE":
        img = nodo.image
        extra = " imagen={} colorspace={}".format(img.name if img else None,
                                                  img.colorspace_settings.name if img else "")
    if nodo.type in ("MIX", "MIX_RGB"):
        extra = " modo={} tipo={}".format(getattr(nodo, "blend_type", ""), getattr(nodo, "data_type", "RGBA"))
    if nodo.type == "MATH":
        extra = " operacion={}".format(nodo.operation)
    lineas.append("{}- {} '{}'{}".format(pad, nodo.bl_idname, nodo.label or nodo.name, extra))
    if nodo.type == "VALTORGB":
        cr = nodo.color_ramp
        lineas.append("{}    interpolacion={}".format(pad, cr.interpolation))
        for e in cr.elements:
            lineas.append("{}    stop pos={:.3f} color_lineal={} srgb={}".format(pad, e.position, fmt(e.color), srgb_hex(e.color)))
    for inp in nodo.inputs:
        if not inp.enabled:
            continue
        if nodo.type == "BSDF_PRINCIPLED" and inp.name not in CLAVES_BSDF:
            continue
        if inp.is_linked:
            l = inp.links[0]
            lineas.append("{}    {} <- {}.{}".format(pad, inp.name, l.from_node.name, l.from_socket.name))
            if l.from_node.name not in vistos and nivel < 8:
                vistos.add(l.from_node.name)
                describir(l.from_node, nivel + 1, lineas, vistos)
        elif hasattr(inp, "default_value") and inp.type in ("VALUE", "RGBA", "VECTOR", "INT"):
            v = inp.default_value
            txt = fmt(v)
            if inp.type == "RGBA":
                txt += " srgb=" + srgb_hex(v)
            lineas.append("{}    {} = {}".format(pad, inp.name, txt))


def clasificar(mat):
    """SIMPLE = el exportador USD lo entiende; COMPLEJO = se va a perder algo."""
    if not getattr(mat, "use_nodes", True):
        return "SIMPLE", "sin nodos (color plano)"
    salida_n = next((n for n in mat.node_tree.nodes if n.type == "OUTPUT_MATERIAL" and n.is_active_output), None)
    if salida_n is None or not salida_n.inputs["Surface"].is_linked:
        return "COMPLEJO", "sin Material Output conectado"
    shader = salida_n.inputs["Surface"].links[0].from_node
    if shader.type != "BSDF_PRINCIPLED":
        return "COMPLEJO", "el shader es {} (no Principled BSDF)".format(shader.bl_idname)
    motivos = []
    for nombre in ("Base Color", "Roughness", "Metallic", "Alpha", "Normal"):
        s = shader.inputs.get(nombre)
        if s is None or not s.is_linked:
            continue
        origen = s.links[0].from_node
        if nombre == "Normal" and origen.type == "NORMAL_MAP" and origen.inputs["Color"].is_linked \
                and origen.inputs["Color"].links[0].from_node.type == "TEX_IMAGE":
            continue
        if origen.type != "TEX_IMAGE":
            motivos.append("{} viene de {}".format(nombre, origen.bl_idname))
    t = shader.inputs.get("Transmission Weight")
    if t is not None and (t.is_linked or t.default_value > 0.01):
        motivos.append("tiene transmision (vidrio)")
    return ("COMPLEJO", "; ".join(motivos)) if motivos else ("SIMPLE", "")


usos = {}
for obj in bpy.data.objects:
    if obj.type != "MESH":
        continue
    for slot in obj.material_slots:
        if slot.material:
            usos.setdefault(slot.material.name, []).append(obj.name)

simples, complejos = [], []
for mat in sorted(bpy.data.materials, key=lambda m: m.name):
    if mat.name not in usos:
        continue
    tipo, motivo = clasificar(mat)
    (complejos if tipo == "COMPLEJO" else simples).append((mat, motivo))

L = ["REPORTE DE MATERIALES - " + os.path.basename(bpy.data.filepath),
     "Simples: {} | Complejos: {}".format(len(simples), len(complejos)), ""]
L.append("=== COMPLEJOS (se pierde algo al exportar a USD) ===")
for mat, motivo in complejos:
    objs = usos[mat.name]
    L.append("")
    L.append("## {}  ->  {}".format(mat.name, motivo))
    L.append("   objetos ({}): {}".format(len(objs), ", ".join(objs[:6]) + (" ..." if len(objs) > 6 else "")))
    if getattr(mat, "use_nodes", True):
        salida_n = next((n for n in mat.node_tree.nodes if n.type == "OUTPUT_MATERIAL" and n.is_active_output), None)
        if salida_n and salida_n.inputs["Surface"].is_linked:
            describir(salida_n.inputs["Surface"].links[0].from_node, 1, L, set())
L.append("")
L.append("=== SIMPLES (llegan bien) ===")
for mat, _ in simples:
    L.append("- {}  (objetos: {})".format(mat.name, len(usos[mat.name])))

with open(salida, "w", encoding="utf-8") as f:
    f.write("\n".join(L) + "\n")
print("[IKEA] Reporte escrito en " + salida)
