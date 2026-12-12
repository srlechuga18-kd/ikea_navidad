"""
Lampara al modo del kit de arte (IKEA_Navidad_Blender_a_Unreal.pdf, B01):
  "La tela Fabric tiene alfa 0.8 y emisivo 0. El halo procede principalmente de B01."

Antes (nuestro truco): 2 luces (ILU_Lampara + ILU_LamparaTela) + canales de luz + pantalla emisiva.
Ahora (como Blender): 1 sola luz con sombra + una tela que deja pasar ~20 % de la luz.

Uso (Output Log, modo Python), UNA vez:
  exec(open("/Users/ale/Documents/Unreal Projects/IKEA_Navidad/Scripts/lampara_modo_kit.py").read())
Despues reimporta la sala (importar_sala.py) para que la tela use el material nuevo.

Que hace:
 1. Crea M_IKEA_Tela = copia de M_IKEA_Ajuste + parametro "Opacidad" con tramado (dither).
    Unreal no tiene "sombra 80 %" para un objeto opaco; el truco estandar es agujerear la tela
    en un patron finisimo: si el 20 % de los pixeles estan vacios, pasa el 20 % de la luz y la
    sombra suave (Source Radius 15) promedia los agujeros. Es la misma idea que el alfa de Blender.
 2. ILU_Lampara toma los valores de B01: color FFA06E (sin temperatura), Source Radius 15,
    atenuacion 650, con sombra, canales 0+1+2.
 3. Apaga ILU_LamparaTela (no la borra, por si queremos regresar).
"""
import unreal

mel = unreal.MaterialEditingLibrary
eal = unreal.EditorAssetLibrary
ORIGEN = "/Game/IKEA/Materials/M_IKEA_Ajuste"
DESTINO = "/Game/IKEA/Materials/M_IKEA_Tela"

# ---------- 1. Material ----------
if eal.does_asset_exist(DESTINO):
    unreal.log("[TELA] {} ya existe: no lo vuelvo a crear".format(DESTINO))
else:
    mat = eal.duplicate_asset(ORIGEN, DESTINO)
    # Lo que hoy entra a Opacity Mask (el recorte de hojas): lo multiplicamos por el tramado
    previo = mel.get_material_property_input_node(mat, unreal.MaterialProperty.MP_OPACITY_MASK)
    previo_salida = mel.get_material_property_input_node_output_name(mat, unreal.MaterialProperty.MP_OPACITY_MASK) if previo else ""

    op = mel.create_material_expression(mat, unreal.MaterialExpressionScalarParameter, -900, 900)
    op.set_editor_property("parameter_name", "Opacidad")
    op.set_editor_property("default_value", 1.0)

    # Custom (HLSL): ruido "interleaved gradient" por pixel. Opacidad 0.8 -> 80 % de pixeles llenos.
    # StateFrameIndexMod8 mueve el patron cada cuadro: el antialiasing (TSR) lo funde en una
    # transparencia lisa en camara y la sombra suave lo promedia.
    tramado = mel.create_material_expression(mat, unreal.MaterialExpressionCustom, -600, 900)
    entrada = unreal.CustomInput()
    entrada.set_editor_property("input_name", "Opacidad")
    tramado.set_editor_property("inputs", [entrada])
    tramado.set_editor_property("output_type", unreal.CustomMaterialOutputType.CMOT_FLOAT1)
    tramado.set_editor_property("description", "Tramado de opacidad")
    tramado.set_editor_property("code",
        "float2 p = floor(Parameters.SvPosition.xy) + View.StateFrameIndexMod8 * 5.588238;\n"
        "float n = frac(52.9829189 * frac(dot(p, float2(0.06711056, 0.00583715))));\n"
        "return Opacidad > n ? 1.0 : 0.0;")
    mel.connect_material_expressions(op, "", tramado, "Opacidad")

    if previo:
        mult = mel.create_material_expression(mat, unreal.MaterialExpressionMultiply, -300, 900)
        mel.connect_material_expressions(previo, previo_salida, mult, "A")
        mel.connect_material_expressions(tramado, "", mult, "B")
        mel.connect_material_property(mult, "", unreal.MaterialProperty.MP_OPACITY_MASK)
    else:
        mel.connect_material_property(tramado, "", unreal.MaterialProperty.MP_OPACITY_MASK)

    mat.set_editor_property("blend_mode", unreal.BlendMode.BLEND_MASKED)
    mat.set_editor_property("two_sided", True)
    mel.recompile_material(mat)
    eal.save_loaded_asset(mat)
    unreal.log("[TELA] Creado {} (previo en Opacity Mask: {})".format(DESTINO, previo.get_name() if previo else "nada"))

# ---------- 2 y 3. Luces ----------
actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
for a in actors.get_all_level_actors():
    etiqueta = a.get_actor_label()
    if etiqueta == "ILU_Lampara":
        c = a.get_component_by_class(unreal.LocalLightComponent)
        c.set_editor_property("use_temperature", False)
        c.set_light_color(unreal.LinearColor(1.0, 0.353237, 0.155705, 1.0))   # FFA06E (B01)
        c.set_editor_property("source_radius", 15.0)
        c.set_editor_property("attenuation_radius", 650.0)
        c.set_editor_property("cast_shadows", True)
        canales = unreal.LightingChannels()
        for k in ("channel0", "channel1", "channel2"):
            canales.set_editor_property(k, True)
        c.set_editor_property("lighting_channels", canales)
        unreal.log("[TELA] ILU_Lampara con valores de B01 ({} lm)".format(c.get_editor_property("intensity")))
    elif etiqueta == "ILU_LamparaTela":
        a.get_component_by_class(unreal.LocalLightComponent).set_visibility(False)
        unreal.log("[TELA] ILU_LamparaTela apagada")
