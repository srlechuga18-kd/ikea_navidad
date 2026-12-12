"""
Arbol de colecciones de un .blend: objetos, visibilidad y si entran a la decoracion.

Uso:
  Blender -b archivo.blend -P listar_colecciones.py -- salida.txt
"""
import bpy, sys

salida = sys.argv[sys.argv.index("--") + 1]
L = []


def capa(lc, nivel=0):
    c = lc.collection
    objs = list(c.objects)
    tipos = {}
    for o in objs:
        tipos[o.type] = tipos.get(o.type, 0) + 1
    flags = []
    if lc.exclude:
        flags.append("EXCLUIDA")
    if c.hide_viewport or lc.hide_viewport:
        flags.append("oculta_viewport")
    if c.hide_render:
        flags.append("oculta_render")
    L.append("{}{} [{} obj {}] {}".format("  " * nivel, c.name, len(objs), tipos, " ".join(flags)))
    for o in objs:
        if o.type in ("LIGHT", "CURVE", "CURVES") or any(m.type == "NODES" for m in getattr(o, "modifiers", [])):
            L.append("{}  - {} ({}{}) visible={} padre={}".format("  " * nivel, o.name, o.type,
                     ", GN" if any(m.type == "NODES" for m in o.modifiers) else "", o.visible_get(),
                     o.parent.name if o.parent else "-"))
    for h in lc.children:
        capa(h, nivel + 1)


capa(bpy.context.view_layer.layer_collection)
open(salida, "w", encoding="utf-8").write("\n".join(L) + "\n")
print("[IKEA] Colecciones ->", salida)
