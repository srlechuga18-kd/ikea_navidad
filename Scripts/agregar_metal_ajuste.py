"""
Agrega el parametro "Metal" a M_IKEA_Ajuste (Metallic), para que las esferas metalicas de arte
(corona y pino de la opcion 3) reflejen como en Blender. Por defecto 0: lo demas no cambia.

Uso (Output Log, modo Python), una vez:
  exec(open("/Users/ale/Documents/Unreal Projects/IKEA_Navidad/Scripts/agregar_metal_ajuste.py").read())
"""
import unreal

mel = unreal.MaterialEditingLibrary
eal = unreal.EditorAssetLibrary

for ruta in ("/Game/IKEA/Materials/M_IKEA_Ajuste",):
    mat = eal.load_asset(ruta)
    actual = mel.get_material_property_input_node(mat, unreal.MaterialProperty.MP_METALLIC)
    if isinstance(actual, unreal.MaterialExpressionScalarParameter) and str(actual.get_editor_property("parameter_name")) == "Metal":
        unreal.log("[METAL] {} ya tiene Metal".format(ruta))
        continue
    p = mel.create_material_expression(mat, unreal.MaterialExpressionScalarParameter, -500, 400)
    p.set_editor_property("parameter_name", "Metal")
    p.set_editor_property("default_value", 0.0)
    mel.connect_material_property(p, "", unreal.MaterialProperty.MP_METALLIC)
    mel.recompile_material(mat)
    eal.save_loaded_asset(mat)
    unreal.log("[METAL] Parametro Metal agregado a {} (antes: {})".format(ruta, actual.get_name() if actual else "nada"))
