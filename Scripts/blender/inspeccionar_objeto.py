"""
Describe objetos de un .blend (modificadores, Geometry Nodes y que geometria producen) en un .txt.

Uso:
  Blender -b archivo.blend -P inspeccionar_objeto.py -- salida.txt Objeto1 [Objeto2 ...]
"""
import bpy, sys

argv = sys.argv[sys.argv.index("--") + 1:]
salida, nombres = argv[0], argv[1:]
L = []
p = L.append


def grupo(ng, nivel=1, vistos=None):
    vistos = vistos or set()
    if ng is None or ng.name in vistos:
        return
    vistos.add(ng.name)
    ind = "  " * nivel
    p(ind + "NodeGroup '{}'".format(ng.name))
    for n in ng.nodes:
        extra = []
        for i in n.inputs:
            if i.is_linked or not hasattr(i, "default_value"):
                continue
            v = i.default_value
            if isinstance(v, (bpy.types.Object, bpy.types.Collection, bpy.types.Material)):
                extra.append("{}={}".format(i.name, v.name))
        for attr in ("object", "collection", "material"):
            v = getattr(n, attr, None)
            if v is not None and hasattr(v, "name"):
                extra.append("{}={}".format(attr, v.name))
        p(ind + "  - {} '{}' {}".format(n.bl_idname, n.name, " ".join(extra)))
        if n.bl_idname == "GeometryNodeGroup":
            grupo(n.node_tree, nivel + 2, vistos)


esc = bpy.context.scene
esc.frame_set(esc.frame_end)
dg = bpy.context.evaluated_depsgraph_get()
for nom in nombres:
    o = bpy.data.objects.get(nom)
    p("=" * 70)
    if o is None:
        p("NO EXISTE: " + nom)
        continue
    p("{} tipo={} visible={} colecciones={} materiales={}".format(
        o.name, o.type, o.visible_get(), [c.name for c in o.users_collection],
        [s.material.name if s.material else None for s in o.material_slots]))
    for m in o.modifiers:
        p("  modificador {} '{}' ({})".format(m.type, m.name, "on" if m.show_render else "off"))
        if m.type == "NODES":
            # Blender 5 ya no expone las entradas del modificador como m.items(): se leen por la interfaz del grupo
            try:
                for it in m.node_group.interface.items_tree:
                    if getattr(it, "in_out", "") == "INPUT" and getattr(it, "identifier", None):
                        try:
                            v = m[it.identifier]
                        except Exception:
                            continue
                        p("    entrada {} = {}".format(it.name, getattr(v, "name", v)))
            except Exception as e:
                p("    (no pude leer las entradas: {})".format(e))
            grupo(m.node_group, 2)
    ev = o.evaluated_get(dg)
    try:
        g = ev.evaluated_geometry()
        p("  geometria evaluada: mesh={} pointcloud={} curves={} instancias={}".format(
            g.mesh is not None and len(g.mesh.vertices),
            g.pointcloud is not None and len(g.pointcloud.points),
            g.curves is not None and len(g.curves.points),
            g.instances_pointcloud() is not None and len(g.instances_pointcloud().points)))
    except Exception as e:
        p("  (no pude leer la geometria evaluada: {})".format(e))
    if o.type in ("CURVE",):
        c = o.data
        p("  curva: bevel_depth={} bevel_object={} extrude={}".format(c.bevel_depth, c.bevel_object, c.extrude))

open(salida, "w", encoding="utf-8").write("\n".join(L) + "\n")
print("\n".join(L))
