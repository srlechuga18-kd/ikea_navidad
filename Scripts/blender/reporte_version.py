"""
Radiografia de un .blend de arte para comparar versiones (no modifica el archivo).
Escribe un JSON con: rango de frames/fps, colecciones, objetos (tipo, padre, visibilidad, materiales,
transform en el frame final), animacion (acciones, curvas, rango de keyframes, firma de los valores),
constraints/modificadores, luces y una firma de cada material.

Uso (Terminal, sin abrir Blender):
  "/Applications/Blender 2.app/Contents/MacOS/Blender" -b ARCHIVO.blend -P reporte_version.py -- SALIDA.json
"""
import bpy, sys, json, hashlib

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
salida = argv[0]
escena = bpy.context.scene


def r(v, n=4):
    return round(float(v), n)


def firma(datos):
    return hashlib.md5(json.dumps(datos, sort_keys=True).encode()).hexdigest()[:10]


def accion_info(idb):
    ad = getattr(idb, "animation_data", None)
    if not ad:
        return None
    info = {"accion": ad.action.name if ad.action else None,
            "nla": [t.name for t in ad.nla_tracks],
            "drivers": [d.data_path for d in ad.drivers]}
    curvas = []
    if ad.action:
        fcs = []
        try:
            fcs = list(ad.action.fcurves)
        except Exception:
            pass
        if not fcs:   # acciones por capas (Blender 4.4+): las curvas viven en layers/strips/channelbags
            try:
                for capa in ad.action.layers:
                    for tira in capa.strips:
                        for bolsa in tira.channelbags:
                            fcs += list(bolsa.fcurves)
            except Exception:
                pass
        for fc in fcs:
            pts = [(r(k.co[0], 2), r(k.co[1], 4)) for k in fc.keyframe_points]
            curvas.append({"ruta": fc.data_path, "i": fc.array_index, "n": len(pts),
                           "ini": pts[0][0] if pts else None, "fin": pts[-1][0] if pts else None,
                           "firma": firma(pts + [k.interpolation for k in fc.keyframe_points])})
    info["curvas"] = sorted(curvas, key=lambda c: (c["ruta"], c["i"]))
    return info


escena.frame_set(escena.frame_end)
rep = {
    "archivo": bpy.data.filepath,
    "frames": [escena.frame_start, escena.frame_end],
    "fps": escena.render.fps / escena.render.fps_base,
    "colecciones": {c.name: sorted(o.name for o in c.all_objects) for c in bpy.data.collections},
    "objetos": {},
    "materiales": {},
}
for o in bpy.data.objects:
    m = o.matrix_world
    t, q, e = m.decompose()
    d = {
        "tipo": o.type,
        "padre": o.parent.name if o.parent else None,
        "colecciones": sorted(c.name for c in o.users_collection),
        "oculto_render": o.hide_render,
        "visible": o.visible_get(),
        "datos": o.data.name if o.data else None,
        "materiales": [s.material.name if s.material else None for s in o.material_slots],
        "final": [r(t.x), r(t.y), r(t.z), r(q.w), r(q.x), r(q.y), r(q.z), r(e.x), r(e.y), r(e.z)],
        "constraints": [c.type for c in o.constraints],
        "modificadores": [md.type for md in o.modifiers],
        "anim": accion_info(o),
    }
    if o.type == "MESH" and o.data:
        d["verts"] = len(o.data.vertices)
        if o.data.shape_keys:
            d["anim_shape"] = accion_info(o.data.shape_keys)
    if o.type == "LIGHT" and o.data:
        L = o.data
        d["luz"] = {"tipo": L.type, "energia": r(L.energy, 3), "color": [r(c, 3) for c in L.color],
                    "radio": r(getattr(L, "shadow_soft_size", 0), 3)}
        d["anim_luz"] = accion_info(L)
    rep["objetos"][o.name] = d
for mat in bpy.data.materials:
    nodos = []
    if mat.node_tree:
        for n in mat.node_tree.nodes:
            vals = []
            for s in n.inputs:
                dv = getattr(s, "default_value", None)
                try:
                    vals.append([r(x, 3) for x in dv])
                except TypeError:
                    vals.append(r(dv, 3) if isinstance(dv, (int, float)) else str(dv))
            img = n.image.name if getattr(n, "image", None) else None
            nodos.append([n.bl_idname, n.name, img, vals])
        nodos.sort()
    rep["materiales"][mat.name] = {"firma": firma(nodos), "usuarios": mat.users,
                                   "anim": accion_info(mat.node_tree) if mat.node_tree else None}

with open(salida, "w") as f:
    json.dump(rep, f, indent=1, sort_keys=True)
print("[IKEA] Reporte escrito:", salida, "| objetos:", len(rep["objetos"]), "| frames:", rep["frames"])
