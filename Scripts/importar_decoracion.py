"""
Importa la DECORACION exportada desde Blender (Importar/Deco/deco_oN.usd, uno por opcion) y crea un
BP_ObjetoDecorativo "controlador" por cada elemento, ya configurado:
  - Opcion (DA_P{pregunta}_O{opcion}), Retraso, Duracion
  - Raiz / FinalRaiz: el componente del elemento dentro del actor importado (se oculta/muestra entero)
  - Pistas: la animacion de arte muestreada (deco_oN_decoracion.json); sin pistas = "pop" de Unreal
Como correrlo: Tools > Execute Python Script... (despues de importar la sala).
Reutiliza importar_sala.py para importar, alinear con los marcadores, colgar de ANCLA_SALA y armar materiales.
"""
import unreal, os, glob, json, re

proyecto = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())
carpeta_deco = os.path.join(proyecto, "Importar", "Deco")
script_sala = os.path.join(proyecto, "Scripts", "importar_sala.py")
CLASE_BP = "/Game/IKEA/Blueprints/BP_ObjetoDecorativo"   # load_blueprint_class quiere la ruta del asset, sin ".X_C"
RETRASO_POP_INICIO, RETRASO_POP_PASO, DURACION_POP = 0.3, 0.07, 1.2

actors_sub = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
clase = unreal.EditorAssetLibrary.load_blueprint_class(CLASE_BP)
if clase is None:
    raise RuntimeError("No encontre " + CLASE_BP)


# Adornos opacos con la luz ADENTRO (el muneco es solido): pasan al canal 2 para no tapar su propia luz.
# El farol NO va aqui: tiene vidrios, su luz sale por ellos y su armazon debe verse iluminado.
ADORNOS_OPACOS_CON_LUZ = set()
# Adornos TRANSLUCIDOS con la luz adentro (papel de las estrellas, nieve del muneco): no hacen sombra, asi
# su luz los atraviesa (como el Translucent BSDF de Blender) y los ilumina por dentro -> con M_IKEA_Papel
# (Two Sided Foliage) se ven encendidos por fuera. Si estuvieran en el canal 2 su luz no los tocaria.
ADORNOS_TRANSLUCIDOS_CON_LUZ = {"SnowMan", "EstrellasVerde"}
# Luces de adornos por COLECCION de arte (los nombres Point.005, Point.006... se repiten entre opciones).
# (lumens por luz, color sRGB). Base: kit de arte B08/B09, bajados para nuestra exposicion.
LUCES_POR_COLECCION = {
    "SnowMan": (2.0, "FFE6BE"),          # O1 (14 dic: /3.5, con el rig final la exposicion subio 2 pasos)
    "Farol": (10.0, "FFE4C7"),           # O1
    # Velas: pegadas a la pared -> poca potencia y radio corto (una vela real alumbra su rinconcito)
    "Candelabro_Rojo": (0.6, "FFB46B", 120.0),  # O2: 5 velas, flama ~1900 K
    "Candle wide": (1.5, "FFB46B", 150.0),      # O3: vela ancha con portavelas
    "EstrellasVerde": (0.3, "FFE9B0", 220.0),    # O3: estrellas verdes con luz adentro (BFx): halo en la pared
    "CandleBoot": None,                         # O2: vela de la bota -> sin luz (se veia como luz suelta en el piso)
}
# 15 dic: grupos (pregunta, opcion) cuya animacion de arte arranca con mucho tiempo quieto al inicio.
# Se recorta ese inicio (todos los adornos del grupo por igual, asi se respeta el escalonado del arte),
# dejando MARGEN_INICIO cuadros antes del primer movimiento. Medido: P2O1 2.33 s, P2O3 1.75 s, P1O2 1.0 s.
RECORTAR_INICIO = {(1, 2), (2, 1), (2, 3)}
MARGEN_INICIO = 2   # cuadros (a 24 fps = 0.08 s)


def recortar_inicio(receta, opcion):
    def primer_mov(cs):
        for i, c in enumerate(cs):
            if any(abs(x - y) > 1e-3 for x, y in zip(c, cs[0])):
                return max(i - 1, 0)
        return None

    def primer_rev(cs):
        for i, c in enumerate(cs):
            if c[0] < 1e5 and c[1] >= c[0]:
                return i
        return None

    for (preg, opc) in RECORTAR_INICIO:
        if opc != opcion:
            continue
        elems = [e for e in receta["elementos"] if e.get("pregunta") == preg]
        inicios = [f for e in elems for f in
                   [primer_mov(a["cuadros"]) for a in e["animados"]] + [primer_rev(r["cuadros"]) for r in e.get("revelado", [])]
                   if f is not None]
        if not inicios:
            continue
        n = max(min(inicios) - MARGEN_INICIO, 0)
        if n == 0:
            continue
        for e in elems:
            for pista in e["animados"] + e.get("revelado", []):
                pista["cuadros"] = pista["cuadros"][n:] or pista["cuadros"][-1:]
            e["duracion"] = max(float(e["duracion"]) - n / float(e.get("fps", 24.0)), 0.0)
        unreal.log("[IKEA] P{} O{}: recorte {} cuadros de inicio quieto ({:.2f} s antes)".format(preg, opcion, n, n / 24.0))


LUZ_DEFAULT = (5.0, "FFD8A8")
ATENUACION_DEFAULT = 450.0


def color_hex(h):
    """'FFB46B' (sRGB, como el color picker) -> LinearColor."""
    def lin(v):
        v /= 255.0
        return v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4
    return unreal.LinearColor(lin(int(h[0:2], 16)), lin(int(h[2:4], 16)), lin(int(h[4:6], 16)), 1.0)
PIEZAS_DE_VIDRIO = {"cristales"}


def canal_revelado(comp):
    """Canal UV con la posicion a lo largo de la guirnalda (el exportador lo llama 'st1': siempre el SEGUNDO UV).
    OJO: NO leer los UVs de la malla desde Python (get_static_mesh_description / get_vertex_instance_uv): pedir un
    canal que no existe cierra el editor (15 dic). Solo se CUENTAN los canales."""
    mallas = [comp] + list(comp.get_children_components(True))
    for m in mallas:
        sm = m.get_editor_property("static_mesh") if isinstance(m, unreal.StaticMeshComponent) else None
        if sm is None:
            continue
        try:
            n = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem).get_num_uv_channels(sm, 0)
        except Exception as e:
            unreal.log_warning("[IKEA] {}: no pude contar los UVs ({}); uso el canal 1".format(comp.get_name(), e))
            return 1
        if n >= 2:
            unreal.log("[IKEA] {}: revelado en el canal UV 1 ({} canales en la malla {})".format(comp.get_name(), n, sm.get_name()))
            return 1
        unreal.log_warning("[IKEA] {}: la malla {} llego con {} canal(es) UV: Unreal no trajo el canal de revelado".format(
            comp.get_name(), sm.get_name(), n))
        return 0
    return 0


def nombre_sin_sufijo(txt):
    """'Malla_Cristales_0' -> 'cristales' (el export pone Malla_ a las mallas)."""
    return re.sub(r"[^a-z0-9]", "", re.sub(r"_\d+$", "", re.sub(r"^Malla_", "", txt)).lower())


def norm(txt):
    return re.sub(r"[^a-z0-9]", "", txt.lower())


def poner(actor, prop, valor):
    try:
        actor.set_editor_property(prop, valor)
        return True
    except Exception as e:
        unreal.log_error("[IKEA] {}: no pude asignar '{}' ({}). Revisa que la variable exista en BP_ObjetoDecorativo "
                         "y tenga Instance Editable.".format(actor.get_actor_label(), prop, e))
        return False


usds = sorted(glob.glob(os.path.join(carpeta_deco, "deco_o*.usd")))
if not usds:
    raise RuntimeError("No hay deco_o*.usd en " + carpeta_deco)

for usd_deco in usds:
    base = os.path.splitext(os.path.basename(usd_deco))[0]          # deco_o1
    opcion = int(re.search(r"deco_o(\d+)", base).group(1))
    etiqueta = "DecoImportada_O{}".format(opcion)
    etiqueta_ctrl = unreal.Name("DecoControl_O{}".format(opcion))
    receta = json.load(open(os.path.join(carpeta_deco, base + "_decoracion.json"), encoding="utf-8"))
    recortar_inicio(receta, opcion)

    # 1) Importar con el mismo pipeline que la sala (borra la importacion anterior de esta opcion)
    IKEA_PARAMS = dict(usd=usd_deco, destino="/Game/IKEA/Decoracion/" + base, etiqueta=etiqueta,
                       carpeta_outliner="Decoracion/" + base, conservar_luces=True)
    exec(open(script_sala, encoding="utf-8").read(), globals())
    importados = list(nuevos)  # noqa: F821 (lo define importar_sala.py)

    # 2) Componentes importados por nombre normalizado
    comps = {}
    for a in importados:
        for c in a.get_components_by_class(unreal.SceneComponent):
            # Unreal agrega _0, _1... al nombre del componente ("Empty_010_0"): se quita antes de comparar
            # (ojo: un objeto llamado "12" llega como "_12": ahi el numero ES el nombre, asi que se registran ambos)
            comps.setdefault(norm(re.sub(r"_\d+$", "", c.get_name())) or norm(c.get_name()), c)
            comps.setdefault(norm(c.get_name()), c)

    def comp_de(nombre_blender):
        return comps.get(norm(nombre_blender))

    # Luces importadas de esta opcion. Unreal les cambia el nombre si ya existe (Point_005 de O1 ->
    # Point_007 en O2), asi que se buscan por la POSICION que anoto el export (la mas cercana, < 5 cm).
    luces_libres = [a for a in importados if a.get_components_by_class(unreal.LocalLightComponent)]

    def buscar_luz(nombre_luz, pos):
        if pos is None:   # json viejo sin posiciones: por nombre
            return next((a for a in luces_libres if norm(a.get_actor_label()) == norm(nombre_luz)), None)
        objetivo = unreal.Vector(*pos)
        mejor = min(luces_libres, key=lambda a: (a.get_actor_location() - objetivo).length(), default=None)
        if mejor is None or (mejor.get_actor_location() - objetivo).length() > 5.0:
            return None
        luces_libres.remove(mejor)
        return mejor

    with unreal.ScopedEditorTransaction("Controladores de decoracion O{}".format(opcion)):
        for a in actors_sub.get_all_level_actors():
            if etiqueta_ctrl in a.tags:
                actors_sub.destroy_actor(a)

        sin_anim = [e for e in receta["elementos"] if not e["animados"] and not e.get("revelado")]
        # escalonado del "pop": de arriba hacia abajo
        orden_pop = {e["nombre"]: i for i, e in enumerate(sorted(sin_anim, key=lambda e: -e["centro"][2]))}
        creados, faltan = 0, []
        for e in receta["elementos"]:
            raiz = comp_de(e["nombre"])
            if raiz is None:
                faltan.append(e["nombre"])
                continue
            da = unreal.EditorAssetLibrary.load_asset("/Game/IKEA/Data/DA_P{}_O{}".format(e["pregunta"], e["opcion"]))
            ctrl = actors_sub.spawn_actor_from_class(clase, raiz.get_world_location(), unreal.Rotator(0, 0, 0))
            ctrl.set_actor_label("DECO_P{}_O{}_{}".format(e["pregunta"], e["opcion"], e["nombre"]))
            ctrl.set_folder_path("Decoracion/Controladores_O{}".format(opcion))
            ctrl.tags = [etiqueta_ctrl]
            # El controlador no dibuja nada propio: lo que se ve es la decoracion importada
            for m in ctrl.get_components_by_class(unreal.StaticMeshComponent):
                m.set_static_mesh(None)
            ok = poner(ctrl, "Opcion", da)
            ok &= poner(ctrl, "EtiquetaDeco", unreal.Name(etiqueta))
            ok &= poner(ctrl, "Raiz", unreal.Name(raiz.get_name()))
            ok &= poner(ctrl, "FinalRaiz", raiz.get_relative_transform())
            ok &= poner(ctrl, "FPS", float(e["fps"]))
            # Las luces del adorno (farol, muneco) llegan como actores sueltos: se cuelgan de su raiz
            # para que aparezcan y se escondan junto con el (MostrarElementoDeco propaga a los hijos).
            if e.get("luces") and e["coleccion"] in ADORNOS_OPACOS_CON_LUZ:
                # La luz vive DENTRO del adorno (muneco, farol). Para que haga sombra con los muebles sin que
                # su propio adorno la tape: el adorno pasa al canal 2 y su luz solo usa los canales 0 y 1.
                # (Un objeto solo bloquea las luces con las que comparte canal. Las ILU_ tienen 0+1+2, asi que
                # al adorno lo siguen iluminando.)
                solo2 = unreal.LightingChannels()
                solo2.set_editor_property("channel0", False)
                solo2.set_editor_property("channel2", True)
                n_adorno = 0
                for p in [raiz] + list(raiz.get_children_components(True)):
                    if isinstance(p, unreal.PrimitiveComponent):
                        p.set_editor_property("lighting_channels", solo2)
                        n_adorno += 1
                unreal.log("[IKEA] {}: {} piezas del adorno en canal 2".format(e["nombre"], n_adorno))
            if e["coleccion"] == "Corona":
                # B07 del kit (canal 1) ilumina solo la corona: la corona vive en los canales 0 y 1
                lc01 = unreal.LightingChannels()
                lc01.set_editor_property("channel1", True)
                for p in [raiz] + list(raiz.get_children_components(True)):
                    if isinstance(p, unreal.PrimitiveComponent):
                        p.set_editor_property("lighting_channels", lc01)
            if e.get("luces") and e["coleccion"] in ADORNOS_TRANSLUCIDOS_CON_LUZ:
                n_tr = 0
                for p in [raiz] + list(raiz.get_children_components(True)):
                    if isinstance(p, unreal.PrimitiveComponent):
                        p.set_cast_shadow(False)
                        n_tr += 1
                unreal.log("[IKEA] {}: {} piezas translucidas (sin sombra, su luz las atraviesa)".format(e["nombre"], n_tr))
            if e.get("luces"):
                # El vidrio de verdad deja pasar la luz: los cristales no hacen sombra. El resto del farol
                # (tapa, base, barrotes) si, y queda iluminado por dentro como una linterna real.
                for p in [raiz] + list(raiz.get_children_components(True)):
                    if isinstance(p, unreal.PrimitiveComponent) and nombre_sin_sufijo(p.get_name()) in PIEZAS_DE_VIDRIO:
                        p.set_cast_shadow(False)
                        unreal.log("[IKEA] {}: {} sin sombra (vidrio)".format(e["nombre"], p.get_name()))
            for nombre_luz in e.get("luces", []):
                luz = buscar_luz(nombre_luz, e.get("luces_pos", {}).get(nombre_luz))
                if luz is not None:
                    for lc in luz.get_components_by_class(unreal.LocalLightComponent):
                        canales = unreal.LightingChannels()
                        canales.set_editor_property("channel0", True)
                        canales.set_editor_property("channel1", True)
                        canales.set_editor_property("channel2", False)
                        lc.set_editor_property("lighting_channels", canales)
                        lc.set_editor_property("cast_shadows", True)   # los muebles ya no dejan pasar su luz
                        if e["coleccion"] not in LUCES_POR_COLECCION:
                            unreal.log_warning("[IKEA] Luz {} de {} sin valor en LUCES_POR_COLECCION: uso {} lm".format(
                                nombre_luz, e["coleccion"], LUZ_DEFAULT[0]))
                        conf = LUCES_POR_COLECCION.get(e["coleccion"], LUZ_DEFAULT)
                        if conf is None:
                            # Intensidad 0 ademas de ocultarla: al aparecer el adorno se vuelve visible con el
                            lc.set_editor_property("intensity", 0.0)
                            lc.set_visibility(False)
                            unreal.log("[IKEA] Luz {} de {}: apagada por tabla".format(nombre_luz, e["coleccion"]))
                            continue
                        lm, hx = conf[0], conf[1]
                        lc.set_editor_property("attenuation_radius", conf[2] if len(conf) > 2 else ATENUACION_DEFAULT)
                        lc.set_editor_property("intensity_units", unreal.LightUnits.LUMENS)
                        lc.set_editor_property("intensity", lm)
                        lc.set_editor_property("use_temperature", False)
                        lc.set_light_color(color_hex(hx))
                    luz.attach_to_component(raiz, unreal.Name("None"), unreal.AttachmentRule.KEEP_WORLD,
                                            unreal.AttachmentRule.KEEP_WORLD, unreal.AttachmentRule.KEEP_WORLD, False)
                    unreal.log("[IKEA] Luz {} ({} en Blender) colgada de {}".format(luz.get_actor_label(), nombre_luz, e["nombre"]))
                else:
                    unreal.log_warning("[IKEA] {}: no encontre la luz {}".format(e["nombre"], nombre_luz))
            pistas = []
            for an in e["animados"]:
                c = comp_de(an["objeto"])
                if c is None:
                    unreal.log_warning("[IKEA] {}: no encontre el componente animado '{}'".format(e["nombre"], an["objeto"]))
                    continue
                p = unreal.PistaAnimacion()
                p.set_editor_property("componente", unreal.Name(c.get_name()))
                p.set_editor_property("final", c.get_relative_transform())
                cuadros = []
                for q in an["cuadros"]:
                    rot = unreal.Quat(q[3], q[4], q[5], q[6]).rotator()
                    cuadros.append(unreal.Transform(unreal.Vector(q[0], q[1], q[2]), rot, unreal.Vector(q[7], q[8], q[9])))
                p.set_editor_property("cuadros", cuadros)
                pistas.append(p)
            # Guirnaldas que se enrollan (15 dic): pista de REVELADO por altura (RevMin/RevMax de sus
            # materiales, ver agregar_revelado.py) en vez de movimiento
            for rv in e.get("revelado", []):
                c = comp_de(rv["objeto"])
                if c is None:
                    unreal.log_warning("[IKEA] {}: no encontre el componente a revelar '{}'".format(e["nombre"], rv["objeto"]))
                    continue
                p = unreal.PistaAnimacion()
                p.set_editor_property("componente", unreal.Name(c.get_name()))
                p.set_editor_property("final", c.get_relative_transform())
                p.set_editor_property("revelado", [unreal.Vector2D(float(q[0]), float(q[1])) for q in rv["cuadros"]])
                # Revelado v2: RevDir.x = numero de canal UV con la posicion a lo largo de la guirnalda
                p.set_editor_property("rev_dir", unreal.Vector(float(canal_revelado(c)), 0.0, 0.0))
                pistas.append(p)
                unreal.log("[IKEA] {}: revelado de {} ({} cuadros)".format(e["nombre"], c.get_name(), len(rv["cuadros"])))
            ok &= poner(ctrl, "Pistas", pistas)
            if pistas:
                ok &= poner(ctrl, "Retraso", float(e["retraso"]))
                ok &= poner(ctrl, "Duracion", max(float(e["duracion"]), 0.05))
            else:
                ok &= poner(ctrl, "Retraso", RETRASO_POP_INICIO + RETRASO_POP_PASO * orden_pop.get(e["nombre"], 0))
                ok &= poner(ctrl, "Duracion", DURACION_POP)
            creados += 1
            if not ok:
                break
        unreal.log("[IKEA] Decoracion O{}: {} controladores creados ({} con animacion de arte, {} con pop)".format(
            opcion, creados, len(receta["elementos"]) - len(sin_anim), len(sin_anim)))
        # Luces que ningun adorno reclamo: se apagan (si no, quedan prendidas a 100 lm desde el inicio)
        for a in luces_libres:
            for lc in a.get_components_by_class(unreal.LocalLightComponent):
                lc.set_visibility(False)
            unreal.log_warning("[IKEA] Luz {} sin adorno: apagada".format(a.get_actor_label()))
        if faltan:
            ejemplo = sorted(comps)[:25]
            unreal.log_warning("[IKEA] Elementos sin componente encontrado: {} | componentes de ejemplo: {}".format(faltan, ejemplo))
