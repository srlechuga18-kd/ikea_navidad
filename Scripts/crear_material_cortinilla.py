"""
Crea M_UI_Cortinilla: la transicion de la cortinilla de diseno (Despedida -> Bienvenida) en UN material de UI.
Se pone en un Image a pantalla completa en W_LED y se anima su parametro "Tiempo" (segundos) desde una
animacion de UMG (track de Material Parameter). Asi no hay que hacer cientos de rombos como widgets.

Fases (segundos de "Tiempo"):
  0.00 - 0.45  Entra el damero de rombos (rojo + rosa) barriendo desde abajo-derecha y tapa la pantalla
  0.55 - 0.95  Los rombos rosas se encogen y queda rojo solido
  1.00 - 1.45  Se abre un rombo desde el centro que deja ver la sala (la ventana crece hasta salir de cuadro)
  >= 1.45      Transparente (la sala; el filtro rojo y los textos los anima W_LED)

Parametros: Tiempo, Aspecto (ancho/alto del LED = 1.6), ColorRojo (AC192C), ColorRosa, Tamano (rombos).

Uso (Output Log, modo Python), una vez:
  exec(open("/Users/ale/Documents/Unreal Projects/IKEA_Navidad/Scripts/crear_material_cortinilla.py").read())
"""
import unreal

mel = unreal.MaterialEditingLibrary
eal = unreal.EditorAssetLibrary
CARPETA, NOMBRE = "/Game/IKEA/UI", "M_UI_Cortinilla"
RUTA = CARPETA + "/" + NOMBRE

if eal.does_asset_exist(RUTA):
    eal.delete_asset(RUTA)     # se regenera completo (es un material de script, no se edita a mano)

mat = unreal.AssetToolsHelpers.get_asset_tools().create_asset(NOMBRE, CARPETA, unreal.Material, unreal.MaterialFactoryNew())
mat.set_editor_property("material_domain", unreal.MaterialDomain.MD_UI)
mat.set_editor_property("blend_mode", unreal.BlendMode.BLEND_TRANSLUCENT)


def escalar(nombre, valor, y):
    p = mel.create_material_expression(mat, unreal.MaterialExpressionScalarParameter, -900, y)
    p.set_editor_property("parameter_name", nombre)
    p.set_editor_property("default_value", valor)
    return p


def vector(nombre, color, y):
    p = mel.create_material_expression(mat, unreal.MaterialExpressionVectorParameter, -900, y)
    p.set_editor_property("parameter_name", nombre)
    p.set_editor_property("default_value", color)
    return p


uv = mel.create_material_expression(mat, unreal.MaterialExpressionTextureCoordinate, -900, -200)
tiempo = escalar("Tiempo", 0.0, -100)
aspecto = escalar("Aspecto", 1.6, 0)
tamano = escalar("Tamano", 0.16, 100)
rojo = vector("ColorRojo", unreal.LinearColor(0.413, 0.010, 0.025, 1.0), 200)     # AC192C
rosa = vector("ColorRosa", unreal.LinearColor(0.855, 0.580, 0.645, 1.0), 300)     # rosa palido del video

c = mel.create_material_expression(mat, unreal.MaterialExpressionCustom, -500, 0)
entradas = []
for n in ("UV", "T", "Aspecto", "Tam", "Rojo", "Rosa"):
    ci = unreal.CustomInput()
    ci.set_editor_property("input_name", n)
    entradas.append(ci)
c.set_editor_property("inputs", entradas)
c.set_editor_property("output_type", unreal.CustomMaterialOutputType.CMOT_FLOAT4)
c.set_editor_property("description", "Cortinilla rombos")
c.set_editor_property("code", r"""
// Coordenadas centradas, con el ancho corregido para que los rombos no se estiren
float2 p = (UV - 0.5) * float2(Aspecto, 1.0);
// Damero girado 45 grados -> rombos en pantalla
float2 q = float2(p.x + p.y, p.y - p.x) * 0.70710678;
float2 g = q / Tam;
float2 id = floor(g);
float2 f = frac(g) - 0.5;                         // posicion dentro de la celda (-0.5..0.5)
float rosaCelda = fmod(abs(id.x + id.y), 2.0);    // 1 = celda rosa, 0 = celda roja
// Centro de la celda en pantalla, para escalonar por diagonal (abajo-derecha primero)
float2 cq = (id + 0.5) * Tam;
float2 cp = float2(cq.x - cq.y, cq.x + cq.y) * 0.70710678;
// UV.y crece hacia ABAJO: abajo-derecha = x y y positivos. d va de -2 (arriba-izq) a 2 (abajo-der)
float d = cp.x / (Aspecto * 0.5) + cp.y / 0.5;
float diag = saturate(0.5 - d * 0.25);           // 0 = abajo-derecha, 1 = arriba-izquierda
float lado = max(abs(f.x), abs(f.y)) * 2.0;     // 0 al centro de la celda, 1 en su borde

// Fase A: cada rombo crece desde su centro, en ola diagonal
float a = saturate((T / 0.45) * 1.6 - diag * 0.6);
float cubierto = step(lado, a * 1.02);
// Fase B: los rosas se encogen
float b = saturate(((T - 0.55) / 0.40) * 1.6 - (1.0 - diag) * 0.6);
float rosaVisible = rosaCelda * step(lado, 1.0 - b);
// Fase C: ventana en rombo desde el centro (distancia "manhattan" = rombo)
float r = saturate((T - 1.0) / 0.45);
r = r * r * (3.0 - 2.0 * r);                      // ease in-out
float hueco = step(abs(p.x) + abs(p.y), r * (Aspecto * 0.5 + 0.5) * 1.05);

float3 col = lerp(Rojo, Rosa, rosaVisible);
float alfa = cubierto * (1.0 - hueco);
if (T >= 1.45) alfa = 0.0;
return float4(col, alfa);
""")
for nodo, nombre in ((uv, "UV"), (tiempo, "T"), (aspecto, "Aspecto"), (tamano, "Tam"), (rojo, "Rojo"), (rosa, "Rosa")):
    mel.connect_material_expressions(nodo, "", c, nombre)

rgb = mel.create_material_expression(mat, unreal.MaterialExpressionComponentMask, -200, -50)
for k, v in (("r", True), ("g", True), ("b", True), ("a", False)):
    rgb.set_editor_property(k, v)
alfa = mel.create_material_expression(mat, unreal.MaterialExpressionComponentMask, -200, 80)
for k, v in (("r", False), ("g", False), ("b", False), ("a", True)):
    alfa.set_editor_property(k, v)
mel.connect_material_expressions(c, "", rgb, "")
mel.connect_material_expressions(c, "", alfa, "")
mel.connect_material_property(rgb, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)   # en UI es "Final Color"
mel.connect_material_property(alfa, "", unreal.MaterialProperty.MP_OPACITY)
mel.recompile_material(mat)
eal.save_loaded_asset(mat)
unreal.log("[UI] Creado " + RUTA + " (anima el parametro Tiempo de 0 a 1.5)")
