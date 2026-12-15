"""
Agrega el "revelado por altura" a los materiales maestros que usan las guirnaldas que se enrollan (15 dic).
Parametros nuevos (por default TODO visible, asi que nada cambia para los demas objetos):
  RevMin, RevMax (cm) y RevDir (vector): se ve solo donde  RevMin <= dot(posicion local, RevDir) <= RevMax.
Durante la animacion el C++ (AplicarPistas) mueve RevMin/RevMax en cada guirnalda (con su propia instancia
dinamica), siguiendo lo que midio el exportador en Blender.

Es idempotente: si el maestro ya tiene RevMin no lo toca. Uso (Output Log, modo Python, Play detenido):
  exec(open("/Users/ale/Documents/Unreal Projects/IKEA_Navidad/Scripts/agregar_revelado.py").read())
"""
import unreal

mel = unreal.MaterialEditingLibrary
eal = unreal.EditorAssetLibrary
MAESTROS = ["/Game/IKEA/Materials/M_IKEA_Ajuste",     # dorado, hojas doradas, cable
            "/Game/IKEA/Materials/M_IKEA_Foco",       # focos
            "/Game/IKEA/Materials/M_IKEA_Plastico"]   # vidrio de los focos (o3)
X, Y = -1600, 1400   # donde se dibujan los nodos nuevos en el grafo


def escalar(mat, nombre, valor, y):
    p = mel.create_material_expression(mat, unreal.MaterialExpressionScalarParameter, X, y)
    p.set_editor_property("parameter_name", nombre)
    p.set_editor_property("default_value", valor)
    p.set_editor_property("group", "Revelado")
    return p


def tiene_param(mat, nombre):
    return nombre in [str(n) for n in mel.get_scalar_parameter_names(mat)]


for ruta in MAESTROS:
    mat = eal.load_asset(ruta)
    if mat is None:
        unreal.log_warning("[REV] No existe " + ruta)
        continue
    if tiene_param(mat, "RevMin"):
        unreal.log("[REV] {} ya tenia el revelado".format(mat.get_name()))
        continue

    # Posicion del pixel en el espacio LOCAL del objeto (cm)
    wp = mel.create_material_expression(mat, unreal.MaterialExpressionWorldPosition, X, Y - 200)
    tp = mel.create_material_expression(mat, unreal.MaterialExpressionTransformPosition, X + 250, Y - 200)
    tp.set_editor_property("transform_source_type", unreal.MaterialPositionTransformSource.TRANSFORMPOSSOURCE_WORLD)
    tp.set_editor_property("transform_type", unreal.MaterialPositionTransformSource.TRANSFORMPOSSOURCE_LOCAL)
    mel.connect_material_expressions(wp, "", tp, "")

    rmin = escalar(mat, "RevMin", -1.0e7, Y)
    rmax = escalar(mat, "RevMax", 1.0e7, Y + 100)
    rdir = mel.create_material_expression(mat, unreal.MaterialExpressionVectorParameter, X, Y + 200)
    rdir.set_editor_property("parameter_name", "RevDir")
    rdir.set_editor_property("default_value", unreal.LinearColor(0.0, 0.0, 1.0, 0.0))
    rdir.set_editor_property("group", "Revelado")

    c = mel.create_material_expression(mat, unreal.MaterialExpressionCustom, X + 550, Y)
    entradas = []
    for n in ("P", "Lo", "Hi", "D"):
        ci = unreal.CustomInput()
        ci.set_editor_property("input_name", n)
        entradas.append(ci)
    c.set_editor_property("inputs", entradas)
    c.set_editor_property("output_type", unreal.CustomMaterialOutputType.CMOT_FLOAT1)
    c.set_editor_property("description", "Revelado por altura")
    c.set_editor_property("code", "float h = dot(P, D.xyz);\nreturn (h >= Lo - 1.0 && h <= Hi + 1.0) ? 1.0 : 0.0;")
    mel.connect_material_expressions(tp, "", c, "P")
    mel.connect_material_expressions(rmin, "", c, "Lo")
    mel.connect_material_expressions(rmax, "", c, "Hi")
    mel.connect_material_expressions(rdir, "", c, "D")

    modo = mat.get_editor_property("blend_mode")
    if modo in (unreal.BlendMode.BLEND_TRANSLUCENT, unreal.BlendMode.BLEND_ADDITIVE, unreal.BlendMode.BLEND_MODULATE):
        salida = unreal.MaterialProperty.MP_OPACITY
    else:
        salida = unreal.MaterialProperty.MP_OPACITY_MASK
        if modo == unreal.BlendMode.BLEND_OPAQUE:
            mat.set_editor_property("blend_mode", unreal.BlendMode.BLEND_MASKED)
    previo = mel.get_material_property_input_node(mat, salida)
    if previo is not None:
        previo_salida = mel.get_material_property_input_node_output_name(mat, salida)
        mult = mel.create_material_expression(mat, unreal.MaterialExpressionMultiply, X + 850, Y)
        mel.connect_material_expressions(previo, previo_salida, mult, "A")
        mel.connect_material_expressions(c, "", mult, "B")
        mel.connect_material_property(mult, "", salida)
    elif salida == unreal.MaterialProperty.MP_OPACITY:
        # translucido sin opacidad conectada: su opacidad era la constante del material (1.0 por default)
        mel.connect_material_property(c, "", salida)
    else:
        mel.connect_material_property(c, "", salida)
    mel.recompile_material(mat)
    eal.save_loaded_asset(mat)
    unreal.log("[REV] {}: revelado agregado en {} (blend {} -> {})".format(
        mat.get_name(), salida, modo, mat.get_editor_property("blend_mode")))
