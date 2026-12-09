"""
Reporte de transformaciones problematicas para USD -> Unreal:
  - objetos ESPEJEADOS (escala negativa en algun eje, incluida la heredada del parent)
  - escalas no aplicadas, delta transforms, mallas compartidas (instancias)
Uso:
  /Applications/Blender.app/Contents/MacOS/Blender -b "<archivo.blend>" -P ".../Scripts/blender/reporte_transforms.py" -- ".../Importar/reporte_transforms.txt"
"""
import bpy, sys, os

argv = sys.argv
salida = argv[argv.index("--") + 1] if "--" in argv and len(argv) > argv.index("--") + 1 else \
    os.path.join(os.path.dirname(bpy.data.filepath), "reporte_transforms.txt")


def f3(v):
    return "({:.3f}, {:.3f}, {:.3f})".format(*v)


espejo, raros = [], []
for obj in bpy.data.objects:
    if obj.type not in ("MESH", "EMPTY"):
        continue
    det = obj.matrix_world.determinant()
    info = "{} [{}] parent={} escala={} escala_mundo={} delta_escala={} rot={} malla_compartida={}".format(
        obj.name, obj.type, obj.parent.name if obj.parent else "-", f3(obj.scale),
        f3(obj.matrix_world.to_scale()), f3(obj.delta_scale), f3(obj.rotation_euler),
        (obj.data.users > 1) if obj.type == "MESH" and obj.data else False)
    if det < 0:
        espejo.append(info)
    elif obj.type == "MESH" and (any(abs(s - 1) > 1e-3 for s in obj.delta_scale) or
                                 any(abs(r) > 1e-4 for r in obj.delta_rotation_euler)):
        raros.append("DELTA " + info)

L = ["REPORTE DE TRANSFORMS - " + os.path.basename(bpy.data.filepath), ""]
L.append("=== ESPEJEADOS (determinante negativo): {} ===".format(len(espejo)))
L += espejo
L.append("")
L.append("=== CON DELTA TRANSFORMS: {} ===".format(len(raros)))
L += raros
L.append("")
L.append("=== RODALM y cuadros (todos) ===")
for obj in bpy.data.objects:
    n = obj.name.upper()
    if "DALM" in n or "PAINTING" in n or (obj.parent and "DALM" in obj.parent.name.upper()):
        L.append("{} [{}] parent={} loc={} rot={} escala={} det={:.3f} malla_compartida={}".format(
            obj.name, obj.type, obj.parent.name if obj.parent else "-", f3(obj.location),
            f3(obj.rotation_euler), f3(obj.scale), obj.matrix_world.determinant(),
            (obj.data.users > 1) if obj.type == "MESH" and obj.data else False))
with open(salida, "w", encoding="utf-8") as f:
    f.write("\n".join(L) + "\n")
print("[IKEA] Reporte de transforms en " + salida)
