"""
Crea M_IKEA_Plastico: plastico transparente (estrellitas de las tiras de luz, con el foco adentro).

M_IKEA_Vidrio es vidrio limpio: sin refraccion en Unreal casi no se ve, y la estrella "desaparece".
El plastico de arte (Transmission 1, Roughness 0.08) en Cycles SI se ve por sus reflejos y su
refraccion. Aqui lo imitamos con un translucido iluminado con algo de opacidad: se ve la forma de la
estrella y el foco brilla a traves.

Parametros: Color (blanco), Opacidad (0.35), Rugosidad (0.15).

Uso (Output Log, modo Python), una vez:
  exec(open("/Users/ale/Documents/Unreal Projects/IKEA_Navidad/Scripts/crear_material_plastico.py").read())
"""
import unreal

mel = unreal.MaterialEditingLibrary
eal = unreal.EditorAssetLibrary
RUTA = "/Game/IKEA/Materials/M_IKEA_Plastico"

if eal.does_asset_exist(RUTA):
    unreal.log("[PLASTICO] Ya existe " + RUTA)
else:
    mat = unreal.AssetToolsHelpers.get_asset_tools().create_asset(
        "M_IKEA_Plastico", "/Game/IKEA/Materials", unreal.Material, unreal.MaterialFactoryNew())
    mat.set_editor_property("blend_mode", unreal.BlendMode.BLEND_TRANSLUCENT)
    mat.set_editor_property("translucency_lighting_mode", unreal.TranslucencyLightingMode.TLM_SURFACE_PER_PIXEL_LIGHTING)
    mat.set_editor_property("two_sided", True)

    color = mel.create_material_expression(mat, unreal.MaterialExpressionVectorParameter, -400, -100)
    color.set_editor_property("parameter_name", "Color")
    color.set_editor_property("default_value", unreal.LinearColor(1.0, 1.0, 1.0, 1.0))
    opac = mel.create_material_expression(mat, unreal.MaterialExpressionScalarParameter, -400, 100)
    opac.set_editor_property("parameter_name", "Opacidad")
    opac.set_editor_property("default_value", 0.35)
    rug = mel.create_material_expression(mat, unreal.MaterialExpressionScalarParameter, -400, 250)
    rug.set_editor_property("parameter_name", "Rugosidad")
    rug.set_editor_property("default_value", 0.15)

    mel.connect_material_property(color, "", unreal.MaterialProperty.MP_BASE_COLOR)
    mel.connect_material_property(opac, "", unreal.MaterialProperty.MP_OPACITY)
    mel.connect_material_property(rug, "", unreal.MaterialProperty.MP_ROUGHNESS)
    mel.recompile_material(mat)
    eal.save_loaded_asset(mat)
    unreal.log("[PLASTICO] Creado " + RUTA)
