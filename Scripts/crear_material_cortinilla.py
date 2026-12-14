"""
Crea M_UI_Cortinilla: la transicion de la cortinilla de diseno (Despedida -> Bienvenida) en UN material de UI.
Se pone en un Image a pantalla completa en W_LED y se anima su parametro "Tiempo" (segundos) desde una
animacion de UMG (track de Material Parameter).

Se construye PASO POR PASO (cada paso se aprueba antes de seguir):
  Paso 1 (0.00 - 0.45 s)  Dos planos con damero (rojo + rosa, girado ~30 grados) entran desde izquierda
                          y derecha y cierran un hueco diagonal. El patron viaja con cada plano.
                          Al cerrar, la pantalla queda cubierta.
  Paso 2 (0.45 - 0.95 s)  El cuadro rojo central se separa y crece (fijo, sin girar) hasta ser el fondo rojo;
                          mientras, el damero gira -16 grados.
  Paso 3 (0.70 - 1.30 s)  Se abre una ventana al centro (girada 16 grados respecto al cuadro rojo) que deja
                          ver la sala; empieza antes de que el rojo cubra todo. A 1.30 s: transparente.
  (siguientes pasos pendientes)

Parametros: Tiempo, Aspecto (ancho/alto del LED = 1.6), Tamano (cuadros), ColorRojo (AC192C), ColorRosa.

Uso (Output Log, modo Python):
  exec(open("/Users/ale/Documents/Unreal Projects/IKEA_Navidad/Scripts/crear_material_cortinilla.py").read())
"""
import unreal

mel = unreal.MaterialEditingLibrary
eal = unreal.EditorAssetLibrary
CARPETA, NOMBRE = "/Game/IKEA/UI", "M_UI_Cortinilla"
RUTA = CARPETA + "/" + NOMBRE

if eal.does_asset_exist(RUTA):
    # No se borra el asset (falla si esta abierto o en uso, y romperia referencias en widgets):
    # se reutiliza y se le quitan todos los nodos para reconstruirlo desde cero.
    mat = eal.load_asset(RUTA)
    mel.delete_all_material_expressions(mat)
else:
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
tamano = escalar("Tamano", 0.30, 100)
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
c.set_editor_property("description", "Cortinilla")
c.set_editor_property("code", r"""
// Coordenadas centradas; el ancho se corrige para que los cuadros no se estiren
float2 p = (UV - 0.5) * float2(Aspecto, 1.0);

// ---- PASO 2 (0.45 - 0.95 s): el damero gira un poco; el cuadro rojo central crece hasta ser el fondo ----
float z = saturate((T - 0.45) / 0.50);
z = z * z * (3.0 - 2.0 * z);             // ease in-out
float ang = radians(-16.0) * z;           // giro del damero (el cuadro central NO gira)
float ca = cos(ang), sa = sin(ang);
float2 pr = float2(p.x * ca + p.y * sa, -p.x * sa + p.y * ca);

// Dos ejes girados ~30 grados (del damero ya girado):
//   s  = distancia perpendicular al corte diagonal (negativo = lado izquierdo, positivo = derecho)
//   t2 = posicion a lo largo del corte
float s  = dot(pr, float2(0.866, 0.5));
float t2 = dot(pr, float2(-0.5, 0.866));

// ---- PASO 1: los dos planos cierran (0 - 0.45 s) ----
float v = saturate(T / 0.45);
float e = 1.0 - pow(1.0 - v, 3.0);       // ease out: rapido al inicio, frena al final
// Desplazamiento de cada plano (empieza fuera de cuadro y llega a 0 = cerrado)
float g = (1.0 - e) * (1.0 + 0.5 * Tam);

// La reticula esta centrada (+0.5) para que haya un cuadro ROJO justo en el centro de la pantalla.
// Cada plano trae COMPLETA la columna central de cuadros: su borde no corta cuadros,
// va por la orilla de la columna. Al cerrar, las dos columnas centrales se enciman
// exactamente y queda un cuadro rojo completo al centro.
float sL = s + g;                        // coordenada del patron del plano izquierdo (viaja con el)
float sR = s - g;                        // coordenada del patron del plano derecho
float izq = (sL < 0.5 * Tam) ? 1.0 : 0.0;    // cubre hasta la orilla derecha de su columna central
float der = (sR > -0.5 * Tam) ? 1.0 : 0.0;   // cubre desde la orilla izquierda de su columna central

// Donde se enciman, el plano izquierdo queda encima (al cerrar los dos son identicos)
float ss = (izq > 0.0) ? sL : sR;
float celda = fmod(abs(floor(ss / Tam + 0.5) + floor(t2 / Tam + 0.5)), 2.0);   // 0 = rojo, 1 = rosa

float alfa = max(izq, der);

// Cuadro central: usa los ejes SIN girar (se queda fijo) y crece de 1x a 6.5x (cubre toda la pantalla)
if (T >= 0.45)
{
    float s0 = dot(p, float2(0.866, 0.5));
    float t0 = dot(p, float2(-0.5, 0.866));
    float k = 1.0 + 5.5 * z;
    if (max(abs(s0), abs(t0)) < 0.5 * Tam * k)
    {
        celda = 0.0;     // rojo
        alfa = 1.0;
    }
}

// ---- PASO 3 (0.70 - 1.30 s): ventana al centro que deja ver la sala ----
// Empieza ANTES de que el cuadro rojo termine de cubrir la pantalla. Misma forma y angulo que el
// cuadro rojo (fija, sin girar). Acelera al abrir (ease in) y a 1.30 s ya salio de cuadro.
float vw = saturate((T - 0.70) / 0.60);
float kw = 6.6 * vw * vw;
{
    // Girada 16 grados respecto al cuadro rojo (mismo sentido que el damero) para que no parezca marco
    float cw = cos(radians(-16.0)), sw = sin(radians(-16.0));
    float2 pw = float2(p.x * cw + p.y * sw, -p.x * sw + p.y * cw);
    float s0 = dot(pw, float2(0.866, 0.5));
    float t0 = dot(pw, float2(-0.5, 0.866));
    if (max(abs(s0), abs(t0)) < 0.5 * Tam * kw)
        alfa = 0.0;      // hueco: se ve la sala
}
if (T >= 1.30) alfa = 0.0;

float3 col = lerp(Rojo, Rosa, celda);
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
unreal.log("[UI] Creado " + RUTA + " (paso 1: dos planos cierran, Tiempo 0 -> 0.45)")
