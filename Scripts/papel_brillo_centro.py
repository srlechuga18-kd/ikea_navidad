"""
M_IKEA_Papel: la luz que atraviesa el papel se concentra en el CENTRO del adorno y se apaga hacia
las puntas (como en el render de arte: centro encendido, puntas verde fuerte).

Agrega dos parametros:
  RadioBrillo (cm): hasta donde llega el brillo desde el centro del objeto. 0 = sin limite (como antes:
                    asi el muneco y la vela no cambian).
  ExpBrillo:        que tan rapido se apaga (1 = lineal, 2-3 = se concentra mas en el centro).

Uso (Output Log, modo Python), una vez:
  exec(open("/Users/ale/Documents/Unreal Projects/IKEA_Navidad/Scripts/papel_brillo_centro.py").read())
"""
import unreal

mel = unreal.MaterialEditingLibrary
eal = unreal.EditorAssetLibrary
RUTA = "/Game/IKEA/Materials/M_IKEA_Papel"
mat = eal.load_asset(RUTA)
if mat is None:
    raise RuntimeError("No existe " + RUTA + ": corre crear_material_papel.py")

actual = mel.get_material_property_input_node(mat, unreal.MaterialProperty.MP_SUBSURFACE_COLOR)
if isinstance(actual, unreal.MaterialExpressionMultiply) and "Brillo centro" in str(actual.get_editor_property("desc")):
    unreal.log("[PAPEL] Ya tenia el brillo al centro")
else:
    salida = mel.get_material_property_input_node_output_name(mat, unreal.MaterialProperty.MP_SUBSURFACE_COLOR)
    wp = mel.create_material_expression(mat, unreal.MaterialExpressionWorldPosition, -700, 1300)
    op = mel.create_material_expression(mat, unreal.MaterialExpressionObjectPositionWS, -700, 1400)
    r = mel.create_material_expression(mat, unreal.MaterialExpressionScalarParameter, -700, 1500)
    r.set_editor_property("parameter_name", "RadioBrillo")
    r.set_editor_property("default_value", 0.0)
    e = mel.create_material_expression(mat, unreal.MaterialExpressionScalarParameter, -700, 1600)
    e.set_editor_property("parameter_name", "ExpBrillo")
    e.set_editor_property("default_value", 2.0)

    mascara = mel.create_material_expression(mat, unreal.MaterialExpressionCustom, -400, 1400)
    entradas = []
    for n in ("WP", "OP", "R", "E"):
        ci = unreal.CustomInput()
        ci.set_editor_property("input_name", n)
        entradas.append(ci)
    mascara.set_editor_property("inputs", entradas)
    mascara.set_editor_property("output_type", unreal.CustomMaterialOutputType.CMOT_FLOAT1)
    mascara.set_editor_property("description", "Mascara brillo centro")
    mascara.set_editor_property("code",
        "if (R <= 0) return 1.0;\n"
        "float d = length(WP - OP);\n"
        "return pow(saturate(1.0 - d / R), E);")
    mel.connect_material_expressions(wp, "", mascara, "WP")
    mel.connect_material_expressions(op, "", mascara, "OP")
    mel.connect_material_expressions(r, "", mascara, "R")
    mel.connect_material_expressions(e, "", mascara, "E")

    mult = mel.create_material_expression(mat, unreal.MaterialExpressionMultiply, -100, 1300)
    mult.set_editor_property("desc", "Brillo centro")
    mel.connect_material_expressions(actual, salida, mult, "A")
    mel.connect_material_expressions(mascara, "", mult, "B")
    mel.connect_material_property(mult, "", unreal.MaterialProperty.MP_SUBSURFACE_COLOR)
    mel.recompile_material(mat)
    eal.save_loaded_asset(mat)
    unreal.log("[PAPEL] Brillo al centro agregado (RadioBrillo, ExpBrillo)")
