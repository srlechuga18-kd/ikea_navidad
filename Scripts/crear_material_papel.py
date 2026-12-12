"""
Crea M_IKEA_Papel: como M_IKEA_Ajuste pero con modelo "Two Sided Foliage" (luz que ATRAVIESA).

En Blender el papel de las estrellas, el cuerpo del muneco y la cera de la vela usan "Translucent BSDF":
la luz que les pega por dentro sale por fuera y el papel se ve encendido, con otro tono.
En Unreal un material normal (Default Lit) solo se ilumina del lado que mira a la luz: por fuera queda
igual que siempre. Two Sided Foliage (el mismo del pino) suma la luz que llega por la otra cara,
tenida con "Subsurface Color" = color del material x Transmision.

Uso (Output Log, modo Python), una vez:
  exec(open("/Users/ale/Documents/Unreal Projects/IKEA_Navidad/Scripts/crear_material_papel.py").read())
"""
import unreal

mel = unreal.MaterialEditingLibrary
eal = unreal.EditorAssetLibrary
ORIGEN = "/Game/IKEA/Materials/M_IKEA_Ajuste"
DESTINO = "/Game/IKEA/Materials/M_IKEA_Papel"

if eal.does_asset_exist(DESTINO):
    unreal.log("[PAPEL] Ya existe " + DESTINO)
else:
    mat = eal.duplicate_asset(ORIGEN, DESTINO)
    mat.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_TWO_SIDED_FOLIAGE)
    mat.set_editor_property("two_sided", True)
    color = mel.get_material_property_input_node(mat, unreal.MaterialProperty.MP_BASE_COLOR)
    salida = mel.get_material_property_input_node_output_name(mat, unreal.MaterialProperty.MP_BASE_COLOR)
    t = mel.create_material_expression(mat, unreal.MaterialExpressionScalarParameter, -200, 1100)
    t.set_editor_property("parameter_name", "Transmision")
    t.set_editor_property("default_value", 1.0)
    mult = mel.create_material_expression(mat, unreal.MaterialExpressionMultiply, 0, 1100)
    mel.connect_material_expressions(color, salida, mult, "A")
    mel.connect_material_expressions(t, "", mult, "B")
    mel.connect_material_property(mult, "", unreal.MaterialProperty.MP_SUBSURFACE_COLOR)
    mel.recompile_material(mat)
    eal.save_loaded_asset(mat)
    unreal.log("[PAPEL] Creado " + DESTINO)
