"""
Ajuste de M_IKEA_Tela (la pantalla de la lampara) para que se vea como tela real encendida.

Problema del tramado: en camara se ve el "granito" de puntos y la pantalla queda gris,
porque Unreal no hace pasar la luz de adentro hacia afuera de una tela opaca.

1. Shadow Pass Switch: el tramado SOLO se usa para la sombra (deja pasar ~20 % de la luz al cuarto).
   En camara la tela es solida: sin granito.
2. Two Sided Foliage (como el pino): la luz que pega por dentro de la pantalla se transmite
   y la cara de afuera brilla, como una tela delgada real. Parametro "Transmision" (1 = color de la tela).

Uso (Output Log, modo Python), una vez:
  exec(open("/Users/ale/Documents/Unreal Projects/IKEA_Navidad/Scripts/tela_realista.py").read())
No hace falta reimportar: las instancias heredan el cambio del master.
"""
import unreal

mel = unreal.MaterialEditingLibrary
eal = unreal.EditorAssetLibrary
RUTA = "/Game/IKEA/Materials/M_IKEA_Tela"
mat = eal.load_asset(RUTA)
if mat is None:
    raise RuntimeError("No existe " + RUTA + ": corre antes lampara_modo_kit.py")

CLASE_SWITCH = getattr(unreal, "MaterialExpressionShadowReplace", None) or getattr(unreal, "MaterialExpressionShadowPassSwitch")

# ---------- 1. Tramado solo en la sombra ----------
mascara = mel.get_material_property_input_node(mat, unreal.MaterialProperty.MP_OPACITY_MASK)
if isinstance(mascara, CLASE_SWITCH):
    unreal.log("[TELA] El Shadow Pass Switch ya estaba")
else:
    salida = mel.get_material_property_input_node_output_name(mat, unreal.MaterialProperty.MP_OPACITY_MASK)
    sw = mel.create_material_expression(mat, CLASE_SWITCH, 0, 900)
    uno = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, -200, 800)
    uno.set_editor_property("r", 1.0)
    mel.connect_material_expressions(uno, "", sw, "Default")       # camara: tela solida
    mel.connect_material_expressions(mascara, salida, sw, "Shadow")  # sombra: tela tramada
    mel.connect_material_property(sw, "", unreal.MaterialProperty.MP_OPACITY_MASK)
    unreal.log("[TELA] Tramado solo en la sombra")

# ---------- 2. Luz que atraviesa la tela ----------
mat.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_TWO_SIDED_FOLIAGE)
sub = mel.get_material_property_input_node(mat, unreal.MaterialProperty.MP_SUBSURFACE_COLOR)
if sub is None:
    color = mel.get_material_property_input_node(mat, unreal.MaterialProperty.MP_BASE_COLOR)
    color_salida = mel.get_material_property_input_node_output_name(mat, unreal.MaterialProperty.MP_BASE_COLOR)
    t = mel.create_material_expression(mat, unreal.MaterialExpressionScalarParameter, -200, 1100)
    t.set_editor_property("parameter_name", "Transmision")
    t.set_editor_property("default_value", 1.0)
    mult = mel.create_material_expression(mat, unreal.MaterialExpressionMultiply, 0, 1100)
    mel.connect_material_expressions(color, color_salida, mult, "A")
    mel.connect_material_expressions(t, "", mult, "B")
    mel.connect_material_property(mult, "", unreal.MaterialProperty.MP_SUBSURFACE_COLOR)
    unreal.log("[TELA] Two Sided Foliage con Transmision")

mel.recompile_material(mat)
eal.save_loaded_asset(mat)
unreal.log("[TELA] Listo")
