"""
RIG DE LUCES FINAL (14 dic): kit de arte + lo nuestro que funciono mejor. Es la FUENTE DE VERDAD de la
iluminacion: se puede correr cuantas veces quieras (idempotente) y despues de cualquier reimport.

Uso (Output Log, modo Python, con el Play DETENIDO):
  exec(open("/Users/ale/Documents/Unreal Projects/IKEA_Navidad/Scripts/rig_final.py").read())

Que hace:
  1. La primera vez: convierte las KIT_B01..B07 en luces nuestras (ILU_...), les quita el tag RigKit
     (asi crear_rig_kit.py ya no las puede borrar) y las mueve a Iluminacion/Visible.
  2. Retira el rig viejo (no lo borra): le pone "_vieja", lo apaga y lo manda a Iluminacion/Retiradas.
  3. Crea las luces NUESTRAS que falten (NUEVAS, p. ej. ILU_RellenoPino) solo la primera vez.
  4. Aplica TODOS los valores de abajo (lumens, canales, cielo, exposicion, vineta, balance de blancos).
Para cambiar un valor: cambialo AQUI y vuelve a correr el script (no a mano en el nivel).
Las luces de los ADORNOS (velas, muneco, estrellas...) NO van aqui: van en importar_decoracion.py.
"""
import unreal

# ---------- Valores finales ----------
# nombre final: (etiqueta del kit de donde sale, lumens, canales (0,1,2))
LUCES = {
    "ILU_Lampara":       ("KIT_B01", 800.0, (True, False, False)),   # lampara LAUTERS (FFA06E, radio 15). 15 dic: se queda en 800 (el quemado se arreglo en M_IKEA_Tela)
    "ILU_SpotCentro":    ("KIT_B02", 424.0, (True, False, False)),   # techo centro, blanco frio
    "ILU_SpotCercano":   ("KIT_B03", 421.0, (True, False, False)),   # techo cerca, durazno
    "ILU_SpotIzq":       ("KIT_B04", 480.0, (True, False, False)),   # techo izquierda, ambar. 15 dic: 652 -> 480 (quemaba la pared)
    "ILU_SpotDer":       ("KIT_B05", 652.0, (True, False, False)),   # techo derecha, ambar
    "ILU_RellenoMueble": ("KIT_B06", 114.0, (True, False, False)),   # rect, mueble central y derecha
    "ILU_Corona":        ("KIT_B07", 114.0, (False, True, False)),   # SOLO la corona de la opcion 1 (canal 1)
    "ILU_Ventana":       (None,      240.0, (True, False, False)),   # NUESTRA: frio desde la izquierda
    "ILU_RellenoPino":   (None,       40.0, (True, False, False)),   # NUESTRA (15 dic): levanta el lado derecho del pino (Alex: 40)
}

# Luces NUESTRAS que el script crea si no existen. Solo se colocan la PRIMERA vez (a la derecha del pino,
# vista desde la camara, apuntando a el); si luego la mueves a mano, el script respeta tu posicion.
NUEVAS = {
    "ILU_RellenoPino": dict(color=unreal.Color(r=255, g=222, b=190, a=255),   # calido neutro
                            ancho=120.0, alto=160.0, radio=500.0, sombras=False),
}
MALLA_PINO = "SM_Plane_008"

# Colores fijados (Light Color, 0-255). Se aplican en cada corrida; las demas luces conservan el suyo.
COLORES = {
    "ILU_Ventana":     unreal.Color(r=255, g=222, b=190, a=255),   # 15 dic (Alex). Ademas usa temperatura 7500 K
    "ILU_RellenoPino": unreal.Color(r=255, g=222, b=190, a=255),
}   # malla del pino en la sala importada (Arbol_Navidad)
CIELO = 5.0                 # Sky Light con el HDRI Night (ILU_Cielo)
COMPENSACION = -3.0         # exposicion manual del ILU_PostProcess
VINETA = 0.3
TEMP_BLANCOS = 5500.0       # menos de 6500 = compensa hacia frio (el kit es muy calido)
# Rig viejo que ya no se usa (se apaga, no se borra)
RETIRADAS = ["ILU_LamparaTela", "ILU_RellenoFrontal", "ILU_Spot", "ILU_Derecha", "ILU_Techo", "ILU_RellenoIzq"]

actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
todos = {a.get_actor_label(): a for a in actors.get_all_level_actors()}
log = []


def canales(c):
    lc = unreal.LightingChannels()
    for i, v in enumerate(c):
        lc.set_editor_property("channel{}".format(i), v)
    return lc


def crear_relleno(nombre, cfg):
    """Crea un Rect Light a la derecha del pino (vista desde la camara del LED) apuntando a su centro."""
    pino = None
    for act in actors.get_all_level_actors():
        for c in act.get_components_by_class(unreal.StaticMeshComponent):
            if c.static_mesh and c.static_mesh.get_name() == MALLA_PINO:
                pino = c
                break
        if pino:
            break
    cam = None
    for act in actors.get_all_level_actors():
        cam = act.get_component_by_class(unreal.CameraComponent)
        if cam and "Camara" in act.get_actor_label():
            break
        cam = None
    if pino is None or cam is None:
        unreal.log_warning("[RIG] No pude crear {}: falta el pino ({}) o la camara (BP_CamaraLED)".format(nombre, MALLA_PINO))
        return None
    origen, extension, _ = unreal.SystemLibrary.get_component_bounds(pino)
    der = cam.get_right_vector()
    hacia_cam = cam.get_world_location() - origen
    hacia_cam.z = 0.0
    hacia_cam = hacia_cam.normal()
    r = max(extension.x, extension.y)
    pos = origen + der * (r + 80.0) + hacia_cam * (r * 0.8)
    pos.z = origen.z + extension.z * 0.2
    rot = unreal.MathLibrary.find_look_at_rotation(pos, origen)
    a = actors.spawn_actor_from_class(unreal.RectLight, pos, rot)
    a.set_actor_label(nombre)
    lc = a.get_component_by_class(unreal.RectLightComponent)
    lc.set_editor_property("light_color", cfg["color"])
    lc.set_editor_property("source_width", cfg["ancho"])
    lc.set_editor_property("source_height", cfg["alto"])
    lc.set_editor_property("attenuation_radius", cfg["radio"])
    lc.set_editor_property("cast_shadows", cfg["sombras"])
    log.append("{} creada en {}".format(nombre, [round(pos.x), round(pos.y), round(pos.z)]))
    return a


def retirar(a):
    nuevo = a.get_actor_label() + "_vieja"
    a.set_actor_label(nuevo)
    a.set_folder_path("Iluminacion/Retiradas")
    for c in a.get_components_by_class(unreal.LightComponentBase):
        c.set_visibility(False)
    log.append("retirada " + nuevo)


# 1. Rig viejo fuera del camino (incluida nuestra ILU_Lampara vieja si el kit la va a reemplazar)
for nombre in RETIRADAS:
    if nombre in todos:
        retirar(todos.pop(nombre))
kit_por_prefijo = {et[:7]: a for et, a in todos.items() if et.startswith("KIT_B0")}
for nombre, (kit, _, _) in LUCES.items():
    if kit and kit in kit_por_prefijo and nombre in todos:
        retirar(todos.pop(nombre))      # habia una ILU con ese nombre y la reemplaza la del kit

# 2. Luces finales
for nombre, (kit, lm, ch) in LUCES.items():
    a = todos.get(nombre)
    if a is None and kit in kit_por_prefijo:
        a = kit_por_prefijo[kit]
        a.set_actor_label(nombre)
        a.tags = [t for t in a.tags if t != unreal.Name("RigKit")]
        log.append("{} <- {}".format(nombre, kit))
    if a is None and nombre in NUEVAS:
        a = crear_relleno(nombre, NUEVAS[nombre])
    if a is None:
        unreal.log_warning("[RIG] No encontre {} (ni {}): corre pruebas/crear_rig_kit.py una vez".format(nombre, kit))
        continue
    a.set_folder_path("Iluminacion/Visible")
    c = a.get_component_by_class(unreal.LocalLightComponent)
    c.set_editor_property("intensity_units", unreal.LightUnits.LUMENS)
    c.set_editor_property("intensity", lm)
    c.set_editor_property("lighting_channels", canales(ch))
    if nombre in COLORES:
        c.set_editor_property("light_color", COLORES[nombre])
    c.set_visibility(True)

# 3. Cielo (por tipo: puede llamarse KIT_SkyLight_Night o ILU_Cielo)
for et, a in list(todos.items()):
    sc = a.get_component_by_class(unreal.SkyLightComponent)
    if sc is None:
        continue
    if et != "ILU_Cielo":
        a.set_actor_label("ILU_Cielo")
    a.tags = [t for t in a.tags if t != unreal.Name("RigKit")]
    a.set_folder_path("Iluminacion/Visible")
    sc.set_editor_property("intensity", CIELO)
    sc.set_visibility(True)
    try:
        sc.recapture_sky()
    except Exception:
        pass
    log.append("ILU_Cielo {}".format(CIELO))

# 4. Post process
pp = todos.get("ILU_PostProcess")
if pp is not None:
    s = pp.settings
    s.override_auto_exposure_bias = True
    s.auto_exposure_bias = COMPENSACION
    s.override_vignette_intensity = True
    s.vignette_intensity = VINETA
    s.override_white_temp = True
    s.white_temp = TEMP_BLANCOS
    pp.settings = s
    log.append("post: exp {} vineta {} temp {}".format(COMPENSACION, VINETA, TEMP_BLANCOS))

# 5. Las KIT_ que sobran (B08/B09: las luces de adornos ya son las de la decoracion) se apagan
# OJO: se revisa la etiqueta ACTUAL (a.get_actor_label()), no la llave del diccionario: las KIT_B01..B07
# ya se renombraron a ILU_ arriba y con la llave vieja tambien se apagaban (bug de la primera version).
for et, a in todos.items():
    if a.get_actor_label().startswith("KIT_B0"):
        for c in a.get_components_by_class(unreal.LightComponentBase):
            c.set_visibility(False)

unreal.log("[RIG] " + " | ".join(log))
