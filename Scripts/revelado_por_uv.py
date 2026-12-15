"""
Revelado v2 (15 dic): las guirnaldas que se enrollan se revelan A LO LARGO de la guirnalda (como en
Blender: la punta va dando la vuelta al pino), ya no por altura.
El exportador escribe en cada vertice su posicion a lo largo de la guirnalda (0 = inicio, 1 = punta) en un
canal UV extra ("zRevelado"). El material lee ese canal; el NUMERO de canal llega en RevDir.x (lo pone el
importador, porque depende de cuantos UVs trae cada malla).

Cambia el nodo "Revelado por altura" que creo agregar_revelado.py en M_IKEA_Ajuste/Foco/Plastico.
Idempotente. Uso (Output Log, modo Python, Play detenido):
  exec(open("/Users/ale/Documents/Unreal Projects/IKEA_Navidad/Scripts/revelado_por_uv.py").read())
"""
import unreal

mel = unreal.MaterialEditingLibrary
eal = unreal.EditorAssetLibrary
MAESTROS = ["/Game/IKEA/Materials/M_IKEA_Ajuste", "/Game/IKEA/Materials/M_IKEA_Foco", "/Game/IKEA/Materials/M_IKEA_Plastico"]
CODIGO = ("float idx = D.x;\n"
          "float u = idx < 0.5 ? U0.x : (idx < 1.5 ? U1.x : (idx < 2.5 ? U2.x : U3.x));\n"
          "return (u >= Lo - 0.0005 && u <= Hi + 0.0005) ? 1.0 : 0.0;")


def buscar_custom(mat):
    """Recorre el grafo desde Opacity Mask / Opacity hasta el nodo Custom del revelado."""
    vistos = set()
    pendientes = []
    for p in (unreal.MaterialProperty.MP_OPACITY_MASK, unreal.MaterialProperty.MP_OPACITY):
        n = mel.get_material_property_input_node(mat, p)
        if n is not None:
            pendientes.append(n)
    while pendientes:
        e = pendientes.pop()
        if e.get_name() in vistos:
            continue
        vistos.add(e.get_name())
        if isinstance(e, unreal.MaterialExpressionCustom) and str(e.get_editor_property("description")).startswith("Revelado"):
            return e
        for h in mel.get_inputs_for_material_expression(mat, e):
            if h is not None:
                pendientes.append(h)
    return None


for ruta in MAESTROS:
    mat = eal.load_asset(ruta)
    c = buscar_custom(mat) if mat else None
    if c is None:
        unreal.log_warning("[REV] {}: no encontre el nodo de revelado (corre antes agregar_revelado.py)".format(ruta))
        continue
    if c.get_editor_property("description") == "Revelado por guirnalda":
        unreal.log("[REV] {} ya usa el revelado por guirnalda".format(mat.get_name()))
        continue
    viejas = mel.get_inputs_for_material_expression(mat, c)      # P, Lo, Hi, D (en ese orden)
    entradas = []
    for n in ("P", "Lo", "Hi", "D", "U0", "U1", "U2", "U3"):
        ci = unreal.CustomInput()
        ci.set_editor_property("input_name", n)
        entradas.append(ci)
    c.set_editor_property("inputs", entradas)
    c.set_editor_property("code", CODIGO)
    c.set_editor_property("description", "Revelado por guirnalda")
    for nombre, nodo in zip(("P", "Lo", "Hi", "D"), viejas):
        if nodo is not None:
            mel.connect_material_expressions(nodo, "", c, nombre)
    pos_x = c.get_editor_property("material_expression_editor_x") - 300
    pos_y = c.get_editor_property("material_expression_editor_y") + 350
    for i in range(4):
        tc = mel.create_material_expression(mat, unreal.MaterialExpressionTextureCoordinate, pos_x, pos_y + 90 * i)
        tc.set_editor_property("coordinate_index", i)
        mel.connect_material_expressions(tc, "", c, "U{}".format(i))
    mel.recompile_material(mat)
    eal.save_loaded_asset(mat)
    unreal.log("[REV] {}: revelado por guirnalda (UV)".format(mat.get_name()))
