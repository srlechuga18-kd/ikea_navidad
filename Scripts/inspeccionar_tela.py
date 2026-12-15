"""
Escribe a Scripts/reportes/tela_estado.txt el estado REAL de M_IKEA_Tela y MI_IKEA_Fabric_mat
(propiedades del material, nodos conectados con sus valores y lo que sobreescribe la instancia).
No cambia nada. Uso (Output Log, modo Python):
  exec(open("/Users/ale/Documents/Unreal Projects/IKEA_Navidad/Scripts/inspeccionar_tela.py").read())
"""
import unreal, os

mel = unreal.MaterialEditingLibrary
eal = unreal.EditorAssetLibrary
SALIDA = "/Users/ale/Documents/Unreal Projects/IKEA_Navidad/Scripts/reportes/tela_estado.txt"
os.makedirs(os.path.dirname(SALIDA), exist_ok=True)
_f = open(SALIDA, "w")


class _Lineas:
    """Escribe cada linea al archivo en el momento (si el editor truena, se ve hasta donde llego)."""
    def append(self, t):
        _f.write(t + "\n")
        _f.flush()


L = _Lineas()

PROPS_MAT = ["material_domain", "blend_mode", "shading_model", "two_sided", "opacity_mask_clip_value",
             "dithered_lod_transition", "use_material_attributes", "cast_dynamic_shadow_as_masked",
             "translucency_lighting_mode", "tangent_space_normal", "fully_rough", "use_emissive_for_dynamic_area_lighting",
             "screen_space_reflections", "contact_shadows", "subsurface_profile", "is_thin_surface",
             "allow_negative_emissive_color", "translucency_pass", "enable_responsive_aa"]
PROPS_EXPR = ["parameter_name", "default_value", "r", "constant", "texture", "code", "description", "output_type",
              "const_a", "const_b", "group", "sort_priority", "slider_min", "slider_max", "sampler_type",
              "coordinate_index", "u_tiling", "v_tiling"]
SALIDAS = ["MP_BASE_COLOR", "MP_METALLIC", "MP_SPECULAR", "MP_ROUGHNESS", "MP_EMISSIVE_COLOR", "MP_OPACITY",
           "MP_OPACITY_MASK", "MP_NORMAL", "MP_SUBSURFACE_COLOR", "MP_AMBIENT_OCCLUSION"]   # solo salidas reales (otras truenan el editor)


def props(obj, nombres):
    out = []
    for n in nombres:
        try:
            v = obj.get_editor_property(n)
        except Exception:
            continue
        if isinstance(v, str) and len(v) > 120:
            v = v.replace("\n", " | ")[:400]
        out.append("{}={}".format(n, v))
    return ", ".join(out)


mat = eal.load_asset("/Game/IKEA/Materials/M_IKEA_Tela")
L.append("===== M_IKEA_Tela =====")
L.append(props(mat, PROPS_MAT))
vistos = {}


def visitar(expr, prof):
    clave = expr.get_name()
    if clave in vistos:
        L.append("  " * prof + "-> (ver " + clave + ")")
        return
    vistos[clave] = expr
    L.append("  " * prof + "{} [{}] {}".format(clave, expr.get_class().get_name(), props(expr, PROPS_EXPR)))
    try:
        entradas = mel.get_inputs_for_material_expression(mat, expr)
    except Exception:
        entradas = []
    for i, e in enumerate(entradas):
        if e is not None:
            L.append("  " * (prof + 1) + "<entrada {}>".format(i))
            visitar(e, prof + 2)


for p in SALIDAS:
    L.append("(leyendo " + p + ")")
    try:
        n = mel.get_material_property_input_node(mat, getattr(unreal.MaterialProperty, p))
    except Exception:
        n = None
    if n is not None:
        L.append("SALIDA " + p)
        visitar(n, 1)

for ruta in ["/Game/IKEA/Materials/Auto/MI_IKEA_Fabric_mat"]:
    mi = eal.load_asset(ruta)
    L.append("\n===== " + ruta + " =====")
    L.append("padre=" + str(mi.get_editor_property("parent").get_path_name()))
    for nombre in mel.get_scalar_parameter_names(mi):
        L.append("escalar {} = {}".format(nombre, mel.get_material_instance_scalar_parameter_value(mi, nombre)))
    for nombre in mel.get_vector_parameter_names(mi):
        L.append("vector {} = {}".format(nombre, mel.get_material_instance_vector_parameter_value(mi, nombre)))
    for nombre in mel.get_texture_parameter_names(mi):
        t = mel.get_material_instance_texture_parameter_value(mi, nombre)
        L.append("textura {} = {}".format(nombre, t.get_path_name() if t else None))
    for nombre in mel.get_static_switch_parameter_names(mi):
        L.append("switch {} = {}".format(nombre, mel.get_material_instance_static_switch_parameter_value(mi, nombre)))
    for campo in ("scalar_parameter_values", "vector_parameter_values", "texture_parameter_values"):
        try:
            L.append("SOBREESCRITOS {}: {}".format(campo, [(str(x.parameter_info.name), getattr(x, "parameter_value", None)) for x in mi.get_editor_property(campo)]))
        except Exception as e:
            L.append("SOBREESCRITOS {}: ? {}".format(campo, e))
    try:
        bpo = mi.get_editor_property("base_property_overrides")
        L.append("BASE OVERRIDES: " + props(bpo, ["override_blend_mode", "blend_mode", "override_shading_model", "shading_model",
                                                    "override_two_sided", "two_sided", "override_opacity_mask_clip_value",
                                                    "opacity_mask_clip_value", "override_cast_dynamic_shadow_as_masked",
                                                    "cast_dynamic_shadow_as_masked", "override_dithered_lod_transition",
                                                    "dithered_lod_transition", "override_is_thin_surface", "is_thin_surface"]))
    except Exception as e:
        L.append("BASE OVERRIDES: ? {}".format(e))

L.append("===== FIN =====")
_f.close()
unreal.log("[TELA] Reporte escrito en " + SALIDA)
