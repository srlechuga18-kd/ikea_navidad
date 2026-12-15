"""
Exporta la sala de arte (.blend) a USD para importarla en Unreal.
Corre SIN abrir Blender, desde la Terminal:

  /Applications/Blender.app/Contents/MacOS/Blender -b "RUTA/archivo.blend" \
      -P "RUTA/IKEA_Navidad/Scripts/blender/exportar_usd.py" -- "RUTA/IKEA_Navidad/Importar/sala_vXXXX.usd"

Que hace:
  1. Excluye lo FISICO (sillon, tapete) y la camara de arte.
  2. Agrega 3 marcadores en el ORIGEN de Blender (MARKER_ORIGEN / MARKER_PROFUNDIDAD / MARKER_DERECHA)
     que el script de Unreal usa para orientar y escalar la sala sin adivinar ejes.
     La posicion final de la sala respecto al LED NO se decide aqui: se decide en Unreal (ANCLA_SALA).
  3. Convierte texturas .webp a PNG y escribe <sala>_materiales.json (materiales de producto IKEA).
  4. Exporta a USD: mallas, materiales (con texturas) y LUCES.
  No guarda ni modifica el .blend.
"""
import bpy, sys, os
from mathutils import Vector

# Colecciones que NO van a Unreal (son fisicas o de referencia)
EXCLUIR_COLECCIONES = {"Sofa", "Taipei Sofa", "TAGSPAR", "CAM"}

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
if not argv:
    raise SystemExit("Falta la ruta de salida: ... -- /ruta/sala_vXXXX.usd")
salida = os.path.abspath(argv[0])
os.makedirs(os.path.dirname(salida), exist_ok=True)
# Modo decoracion:  ... -- /ruta/Importar/Deco/deco_o1.usd --deco 1   (1 = numero de opcion de este archivo)
OPCION_DECO = int(argv[argv.index("--deco") + 1]) if "--deco" in argv else None
MODO_DECO = OPCION_DECO is not None


def recorrer(lc):
    yield lc
    for hijo in lc.children:
        yield from recorrer(hijo)


excluidas = []
for lc in recorrer(bpy.context.view_layer.layer_collection):
    if lc.name in EXCLUIR_COLECCIONES:
        lc.exclude = True
        excluidas.append(lc.name)
print("[IKEA] Colecciones excluidas:", excluidas)

# Nombres que empiezan con numero ("12", "12.001"): en USD quedan "_12" y Unreal no acepta ese nombre de
# componente (lo cambia a "SceneComponent"), asi que el elemento no se encuentra. Les ponemos prefijo (en memoria).
renombrados = []
for o in list(bpy.data.objects):
    if o.name[:1].isdigit():
        viejo = o.name
        o.name = "N" + viejo
        renombrados.append("{} -> {}".format(viejo, o.name))
if renombrados:
    print("[IKEA] Objetos renombrados (empezaban con numero):", renombrados)

# --- Decoracion: NO va en la sala (llega por su propio camino, con su animacion) ---
# Ocultamos todos sus objetos (aunque la coleccion tambien cuelgue de otro lado, p. ej. light linking).
# GEO = piezas fuente de arte (agujas, luces, bayas) que viven en el origen: tampoco van.
# Cada archivo de arte trae su propia coleccion: Decoracion_A (opcion 1), Decoracion_B (opcion 2)...
# Se toma cualquier coleccion que empiece con "Decoracion" (incluye Decoracion_Compartida).
COLECCIONES_DECORACION = {c.name for c in bpy.data.collections if c.name.startswith("Decoracion")} | {"GEO"}
print("[IKEA] Colecciones de decoracion:", sorted(COLECCIONES_DECORACION))
NO_ES_DECORACION = {"GEO"}  # piezas fuente de arte (agujas, luces, bayas) en el origen: no van a ningun lado
escena = bpy.context.scene

objs_deco = set()
for col in bpy.data.collections:
    if col.name in COLECCIONES_DECORACION and col.name not in NO_ES_DECORACION:
        objs_deco.update(col.all_objects)
objs_geo = set()
for col in bpy.data.collections:
    if col.name in NO_ES_DECORACION:
        objs_geo.update(col.all_objects)

# --- Guirnaldas que "se enrollan" (15 dic) ---
# Arte las anima con una malla que se DESLIZA sobre una curva (modificador Curve + mover el objeto).
# Esa deformacion no viaja en el USD: llega la guirnalda ya enrollada (frame final) y, si mandaramos el
# movimiento del objeto, en Unreal entraria volando desde 15-23 m. En su lugar medimos, cuadro por cuadro,
# QUE TRAMO de la espiral ya esta cubierto (en altura) y Unreal lo revela con el material (RevMin/RevMax).
# Se hace AQUI, antes de convertir curvas a malla (despues ya no existe el modificador Curve).
REVELADO = {}
if MODO_DECO:
    import numpy as _np
    _cand = [o for o in objs_deco
             if o.type == "MESH" and o.animation_data and o.animation_data.action
             and any(m.type == "CURVE" and m.object is not None and m.show_viewport for m in o.modifiers)]

    def _realizar_grupo():
        g = bpy.data.node_groups.get("IKEA_Realizar")
        if g is None:
            g = bpy.data.node_groups.new("IKEA_Realizar", "GeometryNodeTree")
            g.interface.new_socket(name="Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
            g.interface.new_socket(name="Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
            a, b, r = g.nodes.new("NodeGroupInput"), g.nodes.new("NodeGroupOutput"), g.nodes.new("GeometryNodeRealizeInstances")
            g.links.new(a.outputs[0], r.inputs[0])
            g.links.new(r.outputs[0], b.inputs[0])
        return g

    def _local(obj):
        """Vertices de la malla evaluada, en el espacio local del objeto."""
        dg = bpy.context.evaluated_depsgraph_get()
        ev = obj.evaluated_get(dg)
        me = ev.to_mesh()
        n = len(me.vertices)
        co = _np.empty(n * 3, dtype=_np.float64)
        me.vertices.foreach_get("co", co)
        ev.to_mesh_clear()
        return co.reshape(n, 3)

    for o in _cand:
        mc = [m for m in o.modifiers if m.type == "CURVE" and m.object is not None and m.show_viewport][-1]
        curva = mc.object
        # Si hay Geometry Nodes antes del Curve, sus piezas pueden ser INSTANCIAS: las volvemos malla real
        # justo antes del Curve, para contar los MISMOS vertices con y sin el Curve (mismo orden).
        if any(m.type == "NODES" for m in o.modifiers):
            mr = o.modifiers.new("IKEA_Realizar_Rev", "NODES")
            mr.node_group = _realizar_grupo()
            destino = list(o.modifiers).index(mc)
            try:
                o.modifiers.move(len(o.modifiers) - 1, destino)
            except Exception:
                with bpy.context.temp_override(object=o, active_object=o):
                    bpy.ops.object.modifier_move_to_index(modifier=mr.name, index=destino)
            print("[IKEA] {}: modificadores {}".format(o.name, [m.type for m in o.modifiers]))
        escena.frame_set(escena.frame_end)
        bpy.context.view_layer.update()
        final_loc = _local(o)
        # Coordenadas ANTES de enrollar (sin el Curve): la posicion de cada vertice A LO LARGO de la guirnalda
        mc.show_viewport = False
        bpy.context.view_layer.update()
        recta = _local(o)
        mc.show_viewport = True
        bpy.context.view_layer.update()
        if len(final_loc) == 0 or len(recta) != len(final_loc):
            print("[IKEA] AVISO revelado {}: vertices con Curve {} != sin Curve {} (se omite)".format(o.name, len(final_loc), len(recta)))
            continue
        eje = "XYZ".index(mc.deform_axis[-1])
        signo = -1.0 if mc.deform_axis.startswith("NEG") else 1.0
        recta_h = _np.c_[recta, _np.ones(len(recta))]

        def a_en_curva():
            """Coordenada de cada vertice sobre el eje que el Curve enrolla, en el espacio de la curva (frame actual)."""
            m = _np.array(curva.matrix_world.inverted() @ o.matrix_world)
            return (recta_h @ m.T)[:, eje] * signo

        escena.frame_set(escena.frame_end)
        bpy.context.view_layer.update()
        mw_final = o.matrix_world.copy()
        mwf = _np.array(mw_final)
        final = final_loc @ mwf[:3, :3].T + mwf[:3, 3]
        a_final = a_en_curva()
        a_min, a_max = float(a_final.min()), float(a_final.max())
        rango = max(a_max - a_min, 1e-9)
        u = (a_final - a_min) / rango                   # 0 = inicio de la guirnalda, 1 = su punta (en el frame final)
        cmin, cmax = final.min(axis=0) - 0.05, final.max(axis=0) + 0.05     # caja de la guirnalda enrollada (+5 cm)
        cuadros, err = [], []
        for f in range(escena.frame_start, escena.frame_end + 1):
            escena.frame_set(f)
            det = abs(o.matrix_world.to_3x3().determinant())
            pts = _local(o)
            if det < 1e-12 or len(pts) != len(u):
                cuadros.append([1.0e6, -1.0e6])          # escala 0: no se ve nada
                continue
            mw = _np.array(o.matrix_world)
            pts = pts @ mw[:3, :3].T + mw[:3, 3]
            sobre = _np.all((pts >= cmin) & (pts <= cmax), axis=1)   # vertices que ya estan sobre la espiral
            if not sobre.any():
                cuadros.append([1.0e6, -1.0e6])
                continue
            a_f = (a_en_curva()[sobre] - a_min) / rango
            cuadros.append([round(float(a_f.min()), 5), round(float(a_f.max()), 5)])
            # Comprobacion: un vertice sobre la espiral en este frame debe estar donde esta, en el frame final,
            # el vertice con la misma coordenada a lo largo de la guirnalda
            if f % 10 == 0 and sobre.sum() > 10:
                idx = _np.searchsorted(_np.sort(u), a_f[:: max(1, len(a_f) // 50)])
                orden = _np.argsort(u)
                cerca = final[orden[_np.clip(idx, 0, len(u) - 1)]]
                err.append(float(_np.median(_np.linalg.norm(cerca - pts[sobre][:: max(1, len(a_f) // 50)], axis=1))))
        ult = cuadros[-1]
        cambia = [i for i, c in enumerate(cuadros) if abs(c[0] - ult[0]) > 1e-3 or abs(c[1] - ult[1]) > 1e-3]
        REVELADO[o.name] = dict(dir=[0.0, 0.0, 0.0], cuadros=cuadros, cambia=cambia, u=u,
                                caja=[list(map(float, cmin + 0.05)), list(map(float, cmax - 0.05))])
        print("[IKEA] Revelado {}: {} vertices, frames {}-{}, final [{:.3f}, {:.3f}], largo {:.2f} m, error de comprobacion {} m".format(
            o.name, len(u), (cambia[0] if cambia else "-"), (cambia[-1] if cambia else "-"), ult[0], ult[1], rango,
            [round(e, 3) for e in err]))
    escena.frame_set(escena.frame_end)

# --- Curvas -> malla ---
# Las guirnaldas y tiras de luces son curvas (con bisel o Geometry Nodes). El USD las escribe como
# "BasisCurves" y Unreal NO las importa: por eso no salian los colgantes ni las luces.
# IMPORTANTE: se hace ANTES de borrar nada. Las hojas, focos y bayas de las guirnaldas son instancias
# de piezas fuente (coleccion GEO); si se borra GEO primero, la guirnalda queda como un alambre.
# Las convertimos a malla real (como "Object > Convert > Mesh"), en el ultimo frame, ya armadas.
curvas = [o for o in bpy.context.view_layer.objects
          if o.visible_get() and (o.type in ("CURVE", "CURVES", "SURFACE", "FONT")
                                  or (o.type == "MESH" and any(m.type == "NODES" for m in o.modifiers)))]
# (las mallas con Geometry Nodes tambien: su resultado depende de las piezas de GEO)
def _grupo_realizar():
    realizar = bpy.data.node_groups.get("IKEA_Realizar")
    if realizar is None:
        realizar = bpy.data.node_groups.new("IKEA_Realizar", "GeometryNodeTree")
        realizar.interface.new_socket(name="Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
        realizar.interface.new_socket(name="Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
        n_in = realizar.nodes.new("NodeGroupInput")
        n_out = realizar.nodes.new("NodeGroupOutput")
        n_real = realizar.nodes.new("GeometryNodeRealizeInstances")
        realizar.links.new(n_in.outputs[0], n_real.inputs[0])
        realizar.links.new(n_real.outputs[0], n_out.inputs[0])
    return realizar


def _convertir(lista, que):
    if not lista:
        return
    escena.frame_set(escena.frame_end)
    nombres = [o.name for o in lista]
    # Algunos Geometry Nodes dejan sus piezas como INSTANCIAS (cascabeles y focos de la repisa) y
    # "Convert to Mesh" las tira. Agregamos al final un modificador que las vuelve malla real.
    realizar = _grupo_realizar()
    for o in lista:
        try:
            o.modifiers.new("IKEA_Realizar", "NODES").node_group = realizar
        except Exception as e:
            print("[IKEA] No pude agregar Realize Instances a", o.name, e)
    try:
        with bpy.context.temp_override(selected_objects=lista, selected_editable_objects=lista,
                                       active_object=lista[0], object=lista[0]):
            bpy.ops.object.convert(target="MESH")
        print("[IKEA] {} convertidas a malla:".format(que), len(nombres), nombres[:10])
    except Exception as e:
        print("[IKEA] ERROR convirtiendo {} a malla:".format(que), e)


# PRIMERO las guirnaldas que se enrollan: si su curva espiral se convierte antes, su modificador Curve
# se queda sin curva y la guirnalda se exportaria RECTA. Asi quedan horneadas ya enrolladas (frame final).
enrolladas = [o for o in bpy.context.view_layer.objects if o.name in REVELADO]
_convertir(enrolladas, "Guirnaldas enrolladas")
# Su posicion FINAL en el mundo, ANTES de convertir su curva padre: arte las cuelga de la curva con
# "Path Animation" (la curva arrastra a sus hijos); al volverse malla ese efecto desaparece y la guirnalda
# se recorria ~2 m (asi llego a Unreal el 15 dic: desfasada y casi bajo el piso).
_mundo_final = {o.name: o.matrix_world.copy() for o in enrolladas}
for o in enrolladas:
    u = REVELADO[o.name]["u"]
    me = o.data
    if len(me.vertices) != len(u):
        print("[IKEA] AVISO revelado {}: la malla convertida tiene {} vertices y se midieron {}".format(o.name, len(me.vertices), len(u)))
        continue
    # Nombre "st1": el importador USD de Unreal solo trae los UVs que usa algun material o los que siguen su
    # convencion (st, st1, st2...). Con otro nombre ("zRevelado", 15 dic) lo tiraba y el material leia el UV
    # de textura: las guirnaldas se revelaban "al azar".
    for viejo in [l.name for l in me.uv_layers if l.name == "st1"]:
        me.uv_layers[viejo].name = "st1_arte"
    capa = me.uv_layers.new(name="st1")
    vi = _np.empty(len(me.loops), dtype=_np.int64)
    me.loops.foreach_get("vertex_index", vi)
    uv = _np.zeros((len(me.loops), 2), dtype=_np.float32)
    uv[:, 0] = u[vi]
    capa.data.foreach_set("uv", uv.ravel())
    print("[IKEA] Guirnalda enrollada {}: UV de revelado 'st1' escrito (UVs: {})".format(o.name, [l.name for l in me.uv_layers]))
for o in enrolladas:
    REVELADO[o.name].pop("u", None)
curvas = [o for o in curvas if o.name not in REVELADO]
_convertir(curvas, "Curvas")
escena.frame_set(escena.frame_end)
for _n, _mw in _mundo_final.items():
    _o = bpy.data.objects.get(_n)
    if _o is None:
        continue
    _o.animation_data_clear()        # su "animacion" ya es el revelado; si no, la accion la volveria a mover
    bpy.context.view_layer.update()
    _o.matrix_world = _mw
    bpy.context.view_layer.update()
    _d = max(abs(_o.matrix_world[i][j] - _mw[i][j]) for i in range(3) for j in range(4))
    print("[IKEA] Guirnalda enrollada {}: posicion final fijada (diferencia {:.5f})".format(_n, _d))

if not MODO_DECO:
    # SALA: fuera la decoracion. Ocultarla no basta (Blender 5 la escribe como prims "invisibles" y
    # Unreal la importa igual): la BORRAMOS de la escena en memoria (el .blend no se guarda).
    a_borrar = objs_deco | objs_geo
    for obj in list(a_borrar):
        bpy.data.objects.remove(obj, do_unlink=True)
    print("[IKEA] Objetos de decoracion fuera de la sala:", len(a_borrar))
    # Frame final: los muebles vienen animados ("se arman"); en el ultimo frame todo esta en su lugar
    escena.frame_set(escena.frame_end)
    # Piezas que Unreal debe recibir SEPARADAS (Unreal fusiona cada objeto con sus hijos en una sola malla):
    # las desemparentamos conservando su posicion. Asi a la tela/socket de la lampara les damos sombra/luz distinta.
    SEPARAR = ["Fabric", "Metal", "Glass.001"]
    separadas = []
    for nombre_obj in SEPARAR:
        o = bpy.data.objects.get(nombre_obj)
        if o is not None and o.parent is not None:
            mw = o.matrix_world.copy()
            o.parent = None
            o.matrix_world = mw
            separadas.append(nombre_obj)
    print("[IKEA] Piezas separadas para Unreal:", separadas)
    print("[IKEA] Exportando la sala en el frame", escena.frame_current, "de", escena.frame_start, "-", escena.frame_end)
else:
    from mathutils import Matrix
    import json as _json
    escena.frame_set(escena.frame_end)
    # Zona del pino (en el frame final, antes de borrar la sala)
    # Cajas 3D (min, max) en metros de Blender. Antes el pino era un CIRCULO en planta: los adornos de la
    # pared que quedan detras del pino (tiras de estrellas, corona) caian en P3 aunque estan en la pared.
    def caja(objs, margen=(0.0, 0.0, 0.0, 0.0)):
        pts = [o.matrix_world @ Vector(c) for o in objs if o.type == "MESH" for c in o.bound_box]
        if not pts:
            return None
        mxy, mabajo, marriba = margen[0], margen[1], margen[2]
        return (Vector((min(p.x for p in pts) - mxy, min(p.y for p in pts) - mxy, min(p.z for p in pts) - mabajo)),
                Vector((max(p.x for p in pts) + mxy, max(p.y for p in pts) + mxy, max(p.z for p in pts) + marriba)))
    def dentro(c, b):
        return b is not None and all(b[0][i] <= c[i] <= b[1][i] for i in range(3))
    arbol = bpy.data.objects.get("Arbol_Navidad")
    # P3: dentro de la caja del pino (+10 cm a los lados, +35 cm arriba por la estrella de la punta) PERO
    # sin pasar 35 cm detras de su tronco. El pino esta pegado a la pared: su caja llega hasta ella y las
    # estrellas de papel / corona de la pared quedaban "dentro". (Un cono tampoco sirve: el pino es mas
    # frondoso que un cono y dejaba fuera esferas del frente.) En Blender +Y = hacia la pared.
    caja_arbol = caja([arbol], (0.10, 0.0, 0.35)) if arbol else None
    if caja_arbol:
        eje_y = (caja_arbol[0].y + caja_arbol[1].y) / 2
    def en_pino(c):
        return dentro(c, caja_arbol) and c.y <= eje_y + 0.35
    # P2: sobre / colgando de los muebles del centro (repisa, IVAR, HEMNES): su planta +5 cm,
    # de 60 cm abajo (botas, guirnaldas que cuelgan) a 40 cm arriba (centro de los adornos que estan
    # encima; mas alto ya son adornos colgados en la pared, como las estrellas sobre el HEMNES)
    cajas_muebles = {}
    for nombre_col in ("Estante", "IVAR_MUEBLE", "HEMNES_CABINET"):
        col_m = bpy.data.collections.get(nombre_col)
        b = caja(list(col_m.all_objects), (0.05, 0.60, 0.40)) if col_m else None
        if b:
            cajas_muebles[nombre_col] = b
    print("[IKEA] Zonas: pino={} muebles={}".format(caja_arbol is not None, sorted(cajas_muebles)))
    # Unidad = objeto de decoracion mas alto cuyo padre NO es decoracion (+ todo lo que cuelga de el)
    def raiz(o):
        while o.parent is not None and o.parent in objs_deco:
            o = o.parent
        return o
    raices = sorted({raiz(o) for o in objs_deco}, key=lambda o: o.name)
    def descendientes(o):
        out = [o]
        for h in o.children:
            if h in objs_deco:
                out += descendientes(h)
        return out
    # Conservar decoracion + sus ancestros (para que las posiciones no cambien); borrar el resto
    conservar = set(objs_deco)
    for o in objs_deco:
        p = o.parent
        while p is not None:
            conservar.add(p)
            p = p.parent
    borrados = [o for o in bpy.data.objects if o not in conservar]
    for o in borrados:
        bpy.data.objects.remove(o, do_unlink=True)
    # Los ancestros que no son decoracion (p. ej. el Empty del pino) no deben dibujar nada
    print("[IKEA] Decoracion: {} objetos, {} unidades; borrados {} objetos de la sala".format(len(objs_deco), len(raices), len(borrados)))

    # Zona -> pregunta. P3 = pino, P2 = repisa y muebles, P1 = pared y techo
    FORZAR_PREGUNTA = {"Farol": 2, "Gnomo_Rojo_LINK": 2}   # por nombre de la coleccion del elemento
    ALTURA_PARED = 2.0                 # metros (Blender), centro del elemento
    VISIBLES = ("MESH", "CURVE", "FONT", "SURFACE", "META", "LIGHT")
    def coleccion_de(o):
        return o.users_collection[0].name if o.users_collection else ""
    def centro_mundo(objs):
        pts = []
        for o in objs:
            if o.name in REVELADO:      # guirnalda enrollada: su caja real (bound_box seria la malla sin deformar)
                mn, mx = REVELADO[o.name]["caja"]
                pts += [Vector(mn), Vector(mx)]
            elif o.type in ("MESH", "CURVE", "FONT", "SURFACE", "META"):
                pts += [o.matrix_world @ Vector(c) for c in o.bound_box]
        if not pts:
            pts = [o.matrix_world.translation for o in objs]
        return Vector((sum(p.x for p in pts) / len(pts), sum(p.y for p in pts) / len(pts), sum(p.z for p in pts) / len(pts)))
    CERO = Matrix.Diagonal((0.0, 0.0, 0.0, 1.0))
    def relativa(o):
        """Transform respecto a su padre (sin el movimiento del padre). Asi el vuelo del pino
        (que en nuestra sala ya esta fijo) no se cuela en sus adornos.
        Si el padre esta en escala 0 (aun no aparece) la inversa no existe: lo tratamos como invisible."""
        if o.parent is None:
            return o.matrix_world.copy()
        if abs(o.parent.matrix_world.to_3x3().determinant()) < 1e-9:
            return CERO.copy()
        return o.parent.matrix_world.inverted() @ o.matrix_world
    def tiene_accion(o):
        return bool(o.animation_data and o.animation_data.action)
    # Cada objeto de decoracion se muestrea respecto a su padre; luego nos quedamos con los que se mueven
    S = Matrix.Diagonal((1.0, -1.0, 1.0, 1.0))  # Unreal invierte Y respecto a Blender/USD
    # Solo se mueven los objetos con animacion PROPIA (keyframes). Los adornos que solo cuelgan del pino
    # no tienen: en la sala el pino ya esta, asi que usan el "pop" de Unreal.
    # (las guirnaldas que se enrollan NO: su "animacion" es el revelado medido arriba, no moverse)
    con_accion = [o for o in objs_deco if tiene_accion(o) and o.name not in REVELADO]
    finales = {o: relativa(o) for o in con_accion}
    muestras = {o: [] for o in con_accion}
    for f in range(escena.frame_start, escena.frame_end + 1):
        escena.frame_set(f)
        for o in con_accion:
            rel = relativa(o)
            muestras[o].append(CERO.copy() if rel == CERO else finales[o].inverted_safe() @ rel)
    escena.frame_set(escena.frame_end)
    fps = escena.render.fps / escena.render.fps_base
    identidad = Matrix.Identity(4)
    def frames_con_cambio(o):
        return [i for i, m in enumerate(muestras[o])
                if any(abs(m[a][b] - identidad[a][b]) > 1e-4 for a in range(4) for b in range(4))]
    elementos, omitidos = [], []
    for r in raices:
        objs = descendientes(r)
        # Sin piezas visibles (p. ej. el gorro de papel oculto por arte): el USD no las lleva
        if not any(o.type in VISIBLES and o.visible_get() for o in objs):
            omitidos.append(r.name)
            continue
        col = coleccion_de(r)
        c = centro_mundo(objs)
        if col in FORZAR_PREGUNTA:
            pregunta = FORZAR_PREGUNTA[col]
        elif en_pino(c):
            pregunta = 3                                   # en el pino
        elif any(dentro(c, b) for b in cajas_muebles.values()):
            pregunta = 2                                   # en la repisa o en un mueble
        else:
            pregunta = 1                                   # pared y techo (todo lo demas)
        # Objetos del elemento que se mueven (la raiz y tambien hijos con animacion propia, p. ej. estrellas)
        moviles = {o: frames_con_cambio(o) for o in objs if o in muestras}
        moviles = {o: fr for o, fr in moviles.items() if fr}
        revelar = {o: REVELADO[o.name] for o in objs if o.name in REVELADO and REVELADO[o.name]["cambia"]}
        animados, revelado = [], []
        if moviles or revelar:
            ini = min([fr[0] for fr in moviles.values()] + [rv["cambia"][0] for rv in revelar.values()])
            fin = min(max([fr[-1] for fr in moviles.values()] + [rv["cambia"][-1] for rv in revelar.values()]) + 1,
                      escena.frame_end - escena.frame_start)
            for o in sorted(revelar, key=lambda x: x.name):
                revelado.append(dict(objeto=o.name, dir=revelar[o]["dir"], cuadros=revelar[o]["cuadros"][ini:fin + 1]))
            for o in sorted(moviles, key=lambda x: x.name):
                cuadros = []
                for m in muestras[o][ini:fin + 1]:
                    t, q, e = (S @ m @ S).decompose()
                    cuadros.append([round(t.x * 100, 4), round(t.y * 100, 4), round(t.z * 100, 4),
                                    round(q.x, 6), round(q.y, 6), round(q.z, 6), round(q.w, 6),
                                    round(e.x, 5), round(e.y, 5), round(e.z, 5)])
                animados.append(dict(objeto=o.name, cuadros=cuadros))
            retraso, duracion = ini / fps, (fin - ini) / fps
        else:
            retraso, duracion = 0.0, 0.0
        luces = [o.name for o in objs if o.type == "LIGHT"]
        # Posicion de cada luz en Unreal (cm). Unreal renombra las luces si el nombre ya existe en el
        # nivel (Point_005 de la opcion 1 -> la Point.005 de la opcion 2 llega como Point_007), asi que
        # el importador las busca por POSICION, no por nombre. Unreal X = Blender Y, Y = Blender X.
        luces_pos = {o.name: [round(o.matrix_world.translation.y * 100, 2), round(o.matrix_world.translation.x * 100, 2),
                              round(o.matrix_world.translation.z * 100, 2)] for o in objs if o.type == "LIGHT"}
        elementos.append(dict(nombre=r.name, coleccion=col, pregunta=pregunta, opcion=OPCION_DECO,
                              objetos=[o.name for o in objs], centro=[round(c.x, 3), round(c.y, 3), round(c.z, 3)],
                              retraso=round(retraso, 4), duracion=round(duracion, 4), fps=fps,
                              animados=animados, revelado=revelado, luces=luces, luces_pos=luces_pos))
    # Luces sueltas (sin padre) como la vela de CandleBoot: arte no las emparento con su adorno.
    # Solas serian un elemento que no se ve y la luz quedaria prendida desde el inicio.
    # Se cuelgan del elemento con geometria mas cercano de su misma coleccion.
    solo_luz = [e for e in elementos if e["luces"] and len(e["luces"]) == len(e["objetos"])]
    for e in solo_luz:
        candidatos = [x for x in elementos if x["coleccion"] == e["coleccion"] and x not in solo_luz]
        if not candidatos:
            print("[IKEA] AVISO: luz suelta {} sin adorno en su coleccion {}".format(e["nombre"], e["coleccion"]))
            continue
        dest = min(candidatos, key=lambda x: (Vector(x["centro"]) - Vector(e["centro"])).length)
        dest["luces"] += e["luces"]
        dest["luces_pos"].update(e["luces_pos"])
        elementos.remove(e)
        print("[IKEA] Luz suelta {} -> colgada de {} ({})".format(e["luces"], dest["nombre"], e["coleccion"]))
    if omitidos:
        print("[IKEA] Elementos sin geometria (omitidos):", omitidos)
    ruta_deco = os.path.splitext(salida)[0] + "_decoracion.json"
    with open(ruta_deco, "w", encoding="utf-8") as fjs:
        _json.dump(dict(opcion=OPCION_DECO, fps=fps, elementos=elementos), fjs, indent=1, ensure_ascii=False)
    print("[IKEA] Decoracion -> " + ruta_deco)
    for e in sorted(elementos, key=lambda e: (e["pregunta"], e["coleccion"], e["nombre"])):
        print("[IKEA]   P{} O{}  {:24s} col={:24s} anim={:>5.2f}s  centro=({:5.2f},{:5.2f},{:5.2f})  animados={}{}".format(
            e["pregunta"], e["opcion"], e["nombre"][:24], e["coleccion"][:24], e["duracion"], *e["centro"],
            len(e["animados"]) + len(e["revelado"]), "  luces={}".format(e["luces"]) if e["luces"] else ""))

# --- Ancla: el ORIGEN de la escena de arte ---
# El encuadre (donde queda la sala respecto al LED) se decide en Unreal con el actor ANCLA_SALA.
# Aqui solo marcamos el origen de Blender para que Unreal sepa orientar y escalar la sala.
ancla = Vector((0.0, 0.0, 0.0))

# --- Marcadores de alineacion (en Blender: +Y = hacia el fondo de la sala, +X = derecha) ---
# Son cubitos de 2 cm (no "empties"): el importador USD de Unreal no siempre crea actores para
# prims vacios, pero las mallas siempre llegan.
def cubito(nombre, centro, lado=0.02):
    h = lado / 2
    verts = [(x, y, z) for x in (-h, h) for y in (-h, h) for z in (-h, h)]
    caras = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]
    malla = bpy.data.meshes.new(nombre)
    malla.from_pydata(verts, [], caras)
    obj = bpy.data.objects.new(nombre, malla)
    obj.location = centro
    bpy.context.scene.collection.objects.link(obj)


for nombre, offset in (("MARKER_ORIGEN", (0, 0, 0)), ("MARKER_PROFUNDIDAD", (0, 1, 0)), ("MARKER_DERECHA", (1, 0, 0))):
    cubito(nombre, ancla + Vector(offset))
bpy.context.view_layer.update()

# --- Texturas WEBP -> PNG (Unreal no importa .webp) ---
# Cambiar solo file_format no basta: el exportador USD copia el archivo original (.webp).
# Por eso guardamos un PNG real en Importar/textures_png y reemplazamos la imagen en todos sus usos.
carpeta_png = os.path.join(os.path.dirname(os.path.abspath(salida)), "textures_png")
os.makedirs(carpeta_png, exist_ok=True)
convertidas, fallidas = [], []
for img in list(bpy.data.images):
    ruta = (img.filepath or "").lower()
    es_webp = img.file_format == 'WEBP' or img.name.lower().endswith('.webp') or ruta.endswith('.webp')
    if not es_webp:
        continue
    # Ojo: "Basecolor_0.001" NO tiene extension; el ".001" es el sufijo de Blender para nombres repetidos.
    # Solo quitamos extensiones reales y cambiamos los puntos por "_" para que cada imagen tenga su propio PNG.
    base = img.name
    for ext in (".webp", ".png", ".jpg", ".jpeg"):
        if base.lower().endswith(ext):
            base = base[:-len(ext)]
    base = base.replace(".", "_").replace("/", "_").replace("\\", "_")
    png = os.path.join(carpeta_png, base + ".png")
    try:
        img.file_format = 'PNG'
        img.save(filepath=png)
        nueva = bpy.data.images.load(png, check_existing=False)
        nueva.colorspace_settings.name = img.colorspace_settings.name  # Non-Color para metal/rugosidad/normales
        nueva.alpha_mode = img.alpha_mode
        img.user_remap(nueva)
        nueva.name = base + ".png"
        convertidas.append(nueva.name)
    except Exception as e:
        fallidas.append("{} ({})".format(img.name, e))
print("[IKEA] Texturas WEBP convertidas a PNG:", len(convertidas), convertidas[:6])
if fallidas:
    print("[IKEA] ERROR convirtiendo WEBP:", fallidas)

# --- Nombres de material seguros ---
# En Blender -> USD -> Unreal, un numero al final del nombre se toma como "numero de copia" y se pierde
# ("pintura-2026-09-21-18" llega como "..._2026_09_21"), y dos materiales pueden terminar con el mismo nombre.
# Renombramos (solo en memoria, el .blend no se guarda) a letras/numeros/_ terminando en "_mat".
import re
usados_nombres = set()
for mat in list(bpy.data.materials):  # list(): al renombrar, Blender reordena y repetiria algunos
    seguro = re.sub(r"[^A-Za-z0-9_]", "_", mat.name).strip("_") or "material"
    if seguro[0].isdigit():
        seguro = "m_" + seguro
    seguro = seguro[:54]  # Blender corta los nombres a 63 caracteres: dejamos espacio para el sufijo
    candidato, n = seguro + "_mat", 0
    while candidato in usados_nombres:
        n += 1
        candidato = "{}_{}_mat".format(seguro, chr(ord("a") + n - 1) if n <= 26 else n)
    usados_nombres.add(candidato)
    mat.name = candidato
print("[IKEA] Materiales renombrados con sufijo _mat:", len(usados_nombres))

# --- Materiales de producto IKEA (metal/rugosidad empacados, recorte por alfa) ---
# El exportador USD no entiende Separate Color ni el recorte por alfa con nodos Math.
# Escribimos <sala>_materiales.json para que importar_sala.py arme esos materiales en Unreal
# con M_IKEA_Producto (texturas + valores), sin tocar nada a mano.
import json


def exr_a_png(img, ruta_exr):
    """Unreal importa los .exr como textura HDR y las normales/rugosidad salen mal (el piso quedaba con la
    normal inclinada). Copiamos los pixeles tal cual (datos, sin gestion de color) a un PNG."""
    import numpy as np
    png = os.path.splitext(ruta_exr)[0] + ".png"
    if os.path.dirname(png) != carpeta_png:
        png = os.path.join(carpeta_png, os.path.basename(png))
    w, h = img.size
    px = np.empty(w * h * 4, dtype=np.float32)
    img.pixels.foreach_get(px)
    nueva = bpy.data.images.new("ikea_tmp_png", w, h, alpha=True, float_buffer=False, is_data=True)
    nueva.pixels.foreach_set(np.clip(px, 0.0, 1.0))
    nueva.filepath_raw = png
    nueva.file_format = 'PNG'
    nueva.save()
    bpy.data.images.remove(nueva)
    print("[IKEA] EXR -> PNG:", os.path.basename(png))
    return png


def archivo_de(img):
    """Ruta en disco de la imagen; si esta empacada o no existe, guarda un PNG en textures_png."""
    if img is None:
        return None
    ruta = _archivo_de(img)
    es_dato = img.colorspace_settings.is_data or img.colorspace_settings.name in ("Non-Color", "Raw", "Linear")
    if ruta and ruta.lower().endswith(".exr") and es_dato:   # solo mapas de datos (normal, rugosidad)
        try:
            return exr_a_png(img, ruta)
        except Exception as e:
            print("[IKEA] ERROR convirtiendo EXR", img.name, e)
    return ruta


def _archivo_de(img):
    ruta = bpy.path.abspath(img.filepath) if img.filepath else ""
    if ruta and os.path.isfile(ruta) and not img.packed_file:
        return ruta
    base = img.name
    for ext in (".webp", ".png", ".jpg", ".jpeg"):
        if base.lower().endswith(ext):
            base = base[:-len(ext)]
    # Se guarda en su MISMO formato: cambiar img.file_format aqui haria que el USD apunte a un archivo que no existe
    ext = {"JPEG": ".jpg", "PNG": ".png", "TARGA": ".tga", "OPEN_EXR": ".exr", "TIFF": ".tif"}.get(img.file_format, ".png")
    copia = os.path.join(carpeta_png, base.replace(".", "_").replace("/", "_") + ext)
    try:
        img.save(filepath=copia)
        return copia
    except Exception as e:
        print("[IKEA] ERROR guardando", img.name, e)
        return None


def origen(socket):
    return socket.links[0].from_node if socket is not None and socket.is_linked else None


def imagen_arriba(nodo, profundidad=4):
    """Primera Image Texture subiendo por las conexiones (para Alpha -> Math -> Image)."""
    if nodo is None or profundidad < 0:
        return None
    if nodo.type == "TEX_IMAGE":
        return nodo
    for inp in nodo.inputs:
        if inp.enabled and inp.is_linked:
            r = imagen_arriba(inp.links[0].from_node, profundidad - 1)
            if r:
                return r
    return None


materiales_producto = []
usados = {}
for obj in bpy.context.view_layer.objects:
    if obj.type == "MESH" and obj.visible_get():
        for slot in obj.material_slots:
            if slot.material:
                usados.setdefault(slot.material.name, []).append(obj.name)
for nombre_mat, objs in sorted(usados.items()):
    mat = bpy.data.materials[nombre_mat]
    if not getattr(mat, "use_nodes", True) if bpy.app.version < (5, 0, 0) else False:  # Blender 5: siempre usa nodos
        continue
    bsdf = next((n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
    if bsdf is None:
        continue
    color = origen(bsdf.inputs["Base Color"])
    if color is None or color.type != "TEX_IMAGE":
        continue  # los ajustes de color (Color Ramp, Hue/Sat...) van por otro camino
    met, rug = origen(bsdf.inputs["Metallic"]), origen(bsdf.inputs["Roughness"])
    sep = met if met is not None and met.type == "SEPARATE_COLOR" else (rug if rug is not None and rug.type == "SEPARATE_COLOR" else None)
    tex_mr = imagen_arriba(origen(sep.inputs["Color"])) if sep else None
    alfa = origen(bsdf.inputs["Alpha"])
    tex_alfa = imagen_arriba(alfa) if alfa is not None else None
    if tex_mr is None and tex_alfa is None:
        continue  # el USD ya lo trae bien
    nmap = origen(bsdf.inputs["Normal"])
    tex_n = imagen_arriba(origen(nmap.inputs["Color"])) if nmap is not None and nmap.type == "NORMAL_MAP" else None
    materiales_producto.append(dict(
        material=nombre_mat,
        objetos=objs,
        color=archivo_de(color.image),
        metalrug=archivo_de(tex_mr.image) if tex_mr else None,
        normal=archivo_de(tex_n.image) if tex_n else None,
        recorte=tex_alfa is not None,
        rugosidad=float(bsdf.inputs["Roughness"].default_value),
        metal=float(bsdf.inputs["Metallic"].default_value),
    ))

# --- Materiales con AJUSTE DE COLOR (Hue/Sat/Value, Brightness/Contrast, Mix multiplicar, color plano) ---
# Recetas para M_IKEA_Ajuste: color = (ColorTex o ColorBase) * Tinte * Brillo.
# Lo que no sabemos traducir (Color Ramp, RGB Curves...) se reporta y va a la tabla manual de Unreal.
productos = {m["material"] for m in materiales_producto}


def estimar_valor(sock):
    """Valor PROMEDIO aproximado (0-1) de un socket escalar: sirve para factores de Mix conectados
    (p. ej. la escarcha de PineNeedle: ramp(gradiente) x ramp(ruido))."""
    if not sock.is_linked:
        v = sock.default_value
        return sum(list(v)[:3]) / 3 if hasattr(v, "__len__") else float(v)
    n = sock.links[0].from_node
    if n.type == "VALTORGB":
        ent = n.inputs["Fac"]
        fuente = ent.links[0].from_node.type if ent.is_linked else ""
        if fuente == "TEX_NOISE":   # el ruido casi siempre cae alrededor de 0.5
            xs = [0.5 + 0.12 * (i - 10) / 10 for i in range(21)]
        else:                       # gradiente / coordenadas: parejo de 0 a 1
            xs = [i / 40 for i in range(41)]
        vals = [n.color_ramp.evaluate(x) for x in xs]
        return sum((v[0] + v[1] + v[2]) / 3 for v in vals) / len(vals)
    if n.type == "MIX" and getattr(n, "blend_type", "") == "MULTIPLY":
        ent = [i for i in n.inputs if i.enabled and i.type == "RGBA"]
        if len(ent) == 2:
            return estimar_valor(ent[0]) * estimar_valor(ent[1])
    if n.type == "MATH" and n.operation == "MULTIPLY":
        return estimar_valor(n.inputs[0]) * estimar_valor(n.inputs[1])
    return 0.5


def color_plano(sock):
    """Color fijo (sin textura) que produce un socket; None si depende de una imagen u otro nodo raro."""
    if not sock.is_linked:
        return list(sock.default_value)[:3]
    n = sock.links[0].from_node
    if n.type == "RGB":
        return list(n.outputs[0].default_value)[:3]
    if n.type == "VALTORGB":
        els = n.color_ramp.elements
        return [sum(e.color[i] for e in els) / len(els) for i in range(3)]
    if n.type == "HUE_SAT":
        c = color_plano(n.inputs["Color"])
        if c is None:
            return None
        sat, val = n.inputs["Saturation"].default_value, n.inputs["Value"].default_value
        l = 0.3 * c[0] + 0.59 * c[1] + 0.11 * c[2]
        return [max(0.0, (l + (x - l) * sat) * val) for x in c]
    return None


def valores_textura(sock, lado=32):
    """Colores LINEALES (como los ve el shader) de la textura que alimenta un socket, en una copia
    reducida a lado x lado. [] si no hay textura de imagen antes."""
    n = sock.links[0].from_node if sock.is_linked else None
    pasos = 0
    while n is not None and n.type != "TEX_IMAGE" and pasos < 6:
        ent = next((i for i in n.inputs if i.is_linked and i.type == "RGBA"), None)
        n = ent.links[0].from_node if ent else None
        pasos += 1
    if n is None or n.type != "TEX_IMAGE" or n.image is None:
        return []
    try:
        copia = n.image.copy()
        copia.scale(lado, lado)
        px = list(copia.pixels)
        srgb = copia.colorspace_settings.name.lower().startswith("srgb") and not copia.is_float
        bpy.data.images.remove(copia)
    except Exception as e:
        print("[IKEA] No pude leer pixeles de", n.image.name, e)
        return []
    def lin(v):
        return v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4
    out = []
    for i in range(0, len(px), 4):
        rgb = px[i:i + 3]
        out.append([lin(v) for v in rgb] if srgb else rgb)
    return out


def seguir_color(socket, receta, notas):
    """Recorre la cadena de Base Color hacia atras. Devuelve False si hay un nodo que no sabemos traducir."""
    if not socket.is_linked:
        receta["color_base"] = list(socket.default_value)[:3]
        return True
    nodo = socket.links[0].from_node
    if nodo.type == "TEX_IMAGE":
        receta["color"] = archivo_de(nodo.image)
        return receta["color"] is not None
    if nodo.type == "HUE_SAT":
        receta["brillo"] *= nodo.inputs["Value"].default_value
        # Saturacion: M_IKEA_Ajuste la aplica con el parametro "Saturacion" (antes se ignoraba y todo salia gris)
        receta["saturacion"] = receta.get("saturacion", 1.0) * nodo.inputs["Saturation"].default_value
        if abs(nodo.inputs["Hue"].default_value - 0.5) > 0.02:
            notas.append("hue ignorado (h={:.3f})".format(nodo.inputs["Hue"].default_value))
        return seguir_color(nodo.inputs["Color"], receta, notas)
    if nodo.type == "VALTORGB":
        # Color Ramp: lo aproximamos con el promedio de sus colores (corona: dos verdes parecidos)
        els = nodo.color_ramp.elements
        prom = [sum(e.color[i] for e in els) / len(els) for i in range(3)]
        receta["color_base"] = prom
        notas.append("color ramp aproximado con su color promedio")
        return True
    if nodo.type == "BRIGHTCONTRAST":
        b, c = nodo.inputs["Bright"].default_value, nodo.inputs["Contrast"].default_value
        if abs(b) > 0.02 or abs(c) > 0.02:
            notas.append("brightness/contrast aproximado (b={:.2f} c={:.2f})".format(b, c))
            receta["brillo"] *= max(0.0, 1.0 + c + b)
        return seguir_color(nodo.inputs["Color"], receta, notas)
    if nodo.type == "MIX" and getattr(nodo, "data_type", "") == "RGBA" and nodo.blend_type == "MULTIPLY":
        ent = [i for i in nodo.inputs if i.enabled]
        fac = next((i for i in ent if i.name in ("Factor", "Fac")), None)
        colores = [i for i in ent if i.type == "RGBA"]
        if fac is None or fac.is_linked or len(colores) != 2:
            return False
        ligado = [c for c in colores if c.is_linked]
        fijo = [c for c in colores if not c.is_linked]
        if not ligado:
            # Dos colores fijos (esferas Sphere_Pattern00): el resultado es un color plano
            f = fac.default_value
            a, b = list(colores[0].default_value)[:3], list(colores[1].default_value)[:3]
            receta["color_base"] = [x * (1 - f + f * y) for x, y in zip(a, b)]
            return True
        if len(ligado) == 2:
            # textura x oclusion (AO): seguimos la textura principal (A); el AO solo oscurece un poco
            notas.append("multiply con 2 texturas: se usa la primera")
            return seguir_color(ligado[0], receta, notas)
        if len(ligado) != 1 or len(fijo) != 1:
            return False
        f = fac.default_value
        receta["tinte"] = [1 - f + f * x for x in list(fijo[0].default_value)[:3]]
        return seguir_color(ligado[0], receta, notas)
    if nodo.type == "MIX" and getattr(nodo, "data_type", "") == "RGBA" and nodo.blend_type == "MIX":
        # Mix normal con factor fijo en 0 o 1 = "usa A" o "usa B" (arte lo usa como interruptor).
        ent = [i for i in nodo.inputs if i.enabled]
        fac = next((i for i in ent if i.name in ("Factor", "Fac")), None)
        colores = [i for i in ent if i.type == "RGBA"]
        if fac is not None and not fac.is_linked and len(colores) == 2:
            elegido = colores[1] if fac.default_value >= 0.5 else colores[0]
            if 0.05 < fac.default_value < 0.95:
                notas.append("mix {:.2f} aproximado al lado mas fuerte".format(fac.default_value))
            return seguir_color(elegido, receta, notas)
        if fac is not None and fac.is_linked and len(colores) == 2:
            # Factor conectado (mascara procedural, p. ej. escarcha sobre las agujas): sin textura de por
            # medio se aproxima con la mezcla PROMEDIO de los dos colores.
            ca, cb = color_plano(colores[0]), color_plano(colores[1])
            if ca is not None and cb is not None:
                f = min(max(estimar_valor(fac), 0.0), 1.0)
                receta["color_base"] = [x * (1 - f) + y * f for x, y in zip(ca, cb)]
                notas.append("mix con mascara procedural: {:.0f}% del color B".format(f * 100))
                return True
    if nodo.type == "MIX" and getattr(nodo, "data_type", "") == "RGBA" and nodo.blend_type in ("SOFT_LIGHT", "OVERLAY"):
        # Soft Light / Overlay = variacion sutil encima de una textura (rock_wall: variacion por objeto).
        # Se usa la textura base (A); la variacion se pierde.
        a = next((i for i in nodo.inputs if i.enabled and i.type == "RGBA"), None)
        if a is not None and a.is_linked:
            notas.append("{} aproximado con la entrada A".format(nodo.blend_type.lower()))
            return seguir_color(a, receta, notas)
    if nodo.type == "MIX_RGB" and nodo.blend_type in ("MIX", "MULTIPLY"):
        # Nodo Mix viejo (MixRGB): mismas reglas que el Mix nuevo
        fac, c1, c2 = nodo.inputs["Fac"], nodo.inputs["Color1"], nodo.inputs["Color2"]
        if not fac.is_linked:
            f = fac.default_value
            if nodo.blend_type == "MIX":
                return seguir_color(c2 if f >= 0.5 else c1, receta, notas)
            ligado = [c for c in (c1, c2) if c.is_linked]
            fijo = [c for c in (c1, c2) if not c.is_linked]
            if len(ligado) == 2:
                notas.append("multiply con 2 texturas: se usa la primera")
                return seguir_color(ligado[0], receta, notas)
            if len(ligado) == 1 and len(fijo) == 1:
                receta["tinte"] = [t * (1 - f + f * x) for t, x in zip(receta["tinte"], list(fijo[0].default_value)[:3])]
                return seguir_color(ligado[0], receta, notas)
    if nodo.type == "CURVE_RGB":
        # RGB Curves -> lo aproximamos como un tinte por canal (ganancia que mejor ajusta la curva).
        # Asi la madera de la lampara y similares salen con el tono que les dio arte.
        m = nodo.mapping
        try:
            m.initialize()
        except Exception:
            pass
        # La ganancia se mide con los valores que la textura REALMENTE tiene (no tonos medios fijos):
        # la madera de la lampara es casi negra y su curva levanta sombras; medida en tonos medios daba x1.5
        # y en sus valores reales da mucho mas.
        muestras = valores_textura(nodo.inputs["Color"])
        g = []
        for c in range(3):
            xs = [p[c] for p in muestras] if muestras else [0.1, 0.25, 0.4, 0.55, 0.7, 0.85]
            xs = [x for x in xs if x > 1e-4] or [0.1, 0.25, 0.4, 0.55, 0.7, 0.85]
            ys = [m.evaluate(m.curves[c], m.evaluate(m.curves[3], x)) for x in xs]
            g.append(sum(x * y for x, y in zip(xs, ys)) / sum(x * x for x in xs))
        if muestras:
            notas.append("curva medida en {} pixeles de la textura".format(len(muestras)))
        f = nodo.inputs["Fac"].default_value if not nodo.inputs["Fac"].is_linked else 1.0
        receta["tinte"] = [t * (1 - f + f * gi) for t, gi in zip(receta["tinte"], g)]
        notas.append("RGB Curves aproximado como tinte ({:.2f}, {:.2f}, {:.2f})".format(*g))
        return seguir_color(nodo.inputs["Color"], receta, notas)
    notas.append("nodo no soportado en color: " + nodo.bl_idname)
    return False


def mapeo_de(texs):
    """(escala, rotacion_z en radianes) del primer nodo Mapping que alimente alguna de estas texturas."""
    for t in texs:
        sock = t.inputs.get("Vector")
        n = origen(sock) if sock is not None else None
        while n is not None and n.type == "REROUTE":
            n = origen(n.inputs[0])
        if n is None or n.type != "MAPPING":
            continue
        sc = n.inputs["Scale"]
        if sc.is_linked:
            v = sc.links[0].from_node
            escala = float(v.outputs[0].default_value) if v.type == "VALUE" else 1.0
        else:
            escala = float(sc.default_value[0])
        return escala, float(n.inputs["Rotation"].default_value[2])
    return 1.0, 0.0


materiales_ajuste, no_soportados, materiales_vidrio = [], [], []
for nombre_mat, objs in sorted(usados.items()):
    if nombre_mat in productos:
        continue
    mat = bpy.data.materials[nombre_mat]
    if not getattr(mat, "use_nodes", True) if bpy.app.version < (5, 0, 0) else False:  # Blender 5: siempre usa nodos
        continue
    bsdf = next((n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
    if bsdf is None:
        # Sin Principled pero de vidrio/plastico (Glass, Refraction, Translucent): p. ej. "Plastic_Transparent",
        # las estrellitas de la guirnalda de la opcion 2 (el foco va ADENTRO). Antes se quedaba con el material
        # crudo del USD: opaco (tapaba la luz) y sin el revelado de la animacion.
        tipos = {n.type: n for n in mat.node_tree.nodes}
        nodo_v = next((tipos[t] for t in ("BSDF_GLASS", "BSDF_REFRACTION", "BSDF_TRANSLUCENT") if t in tipos), None)
        if nodo_v is not None and MODO_DECO:
            col = nodo_v.inputs.get("Color")
            materiales_vidrio.append(dict(material=nombre_mat, objetos=objs, transmision=1.0, motivo=[nodo_v.type],
                                          color=None if (col is None or col.is_linked) else list(col.default_value)[:3]))
        continue
    origen_color = origen(bsdf.inputs["Base Color"])
    if origen_color is not None and origen_color.type == "TEX_IMAGE":
        continue  # el USD lo trae bien
    em = bsdf.inputs.get("Emission Strength")
    if em is not None and (em.is_linked or em.default_value > 0) and (
            bsdf.inputs["Emission Color"].is_linked or max(list(bsdf.inputs["Emission Color"].default_value)[:3]) > 0):
        continue  # brilla (focos de las guirnaldas): el USD trae el emisivo; M_IKEA_Ajuste no lo tiene
    tr = bsdf.inputs.get("Transmission Weight") or bsdf.inputs.get("Transmission")
    alfa_fija = bsdf.inputs["Alpha"]
    # Translucent NO cuenta: es papel/cera/nieve que deja pasar luz difusa pero NO se ve a traves
    # (estrellas verdes, muneco, vela). Solo Glass/Refraction/Transmission/alfa = se ve lo de adentro.
    nodos_transp = {n.type for n in mat.node_tree.nodes} & {"BSDF_GLASS", "BSDF_REFRACTION"}
    transparente = (tr is not None and (tr.is_linked or tr.default_value > 0.5)) or bool(nodos_transp) or (
        not alfa_fija.is_linked and alfa_fija.default_value < 0.9)
    if transparente and MODO_DECO:   # solo decoracion: en la sala, Fabric (alfa 0.8) va a M_IKEA_Tela
        # Plastico/vidrio transparente (estrellitas de las tiras: el foco va ADENTRO). Con ajuste opaco
        # tapaba el foco: va a M_IKEA_Vidrio.
        bc = bsdf.inputs["Base Color"]
        # Tambien cuenta: Transmission conectada (mascara), nodos Translucent/Glass (capuchones de los focos
        # del pino en C) o Alpha fija < 0.9.
        materiales_vidrio.append(dict(material=nombre_mat, objetos=objs,
                                      transmision=float(tr.default_value) if tr is not None else 0.0,
                                      motivo=sorted(nodos_transp) or ("alpha" if not alfa_fija.is_linked and alfa_fija.default_value < 0.9 else "transmission"),
                                      color=None if bc.is_linked else list(bc.default_value)[:3]))
        continue
    a = bsdf.inputs["Alpha"]
    mascara = None
    if a.is_linked and a.links[0].from_node.type == "TEX_IMAGE" and a.links[0].from_socket.name == "Color":
        # Recorte con una mascara aparte (hojas de la corona y de la planta): M_IKEA_Ajuste la usa como RecorteTex
        mascara = a.links[0].from_node
    receta, notas = dict(material=nombre_mat, objetos=objs, brillo=1.0, tinte=[1.0, 1.0, 1.0]), []
    if not seguir_color(bsdf.inputs["Base Color"], receta, notas):
        no_soportados.append("{} ({})".format(nombre_mat, "; ".join(notas)))
        continue
    rug = origen(bsdf.inputs["Roughness"])
    if rug is not None and rug.type == "TEX_IMAGE":
        receta["rugosidad_tex"] = archivo_de(rug.image)
    else:
        receta["rugosidad"] = float(bsdf.inputs["Roughness"].default_value) if rug is None else 0.6
    nmap = origen(bsdf.inputs["Normal"])
    tex_n = imagen_arriba(origen(nmap.inputs["Color"])) if nmap is not None and nmap.type == "NORMAL_MAP" else None
    receta["normal"] = archivo_de(tex_n.image) if tex_n else None
    if nmap is not None and nmap.type == "NORMAL_MAP":
        receta["normal_fuerza"] = float(nmap.inputs["Strength"].default_value)
    # Escala y rotacion de las UV (nodo Mapping antes de las texturas). Sin esto, el piso salia con las
    # tablas giradas 90 grados y el relieve de la pared estirado (escala 1 en un muro de 9 m).
    texs = [n for n in mat.node_tree.nodes if n.type == "TEX_IMAGE"]
    escala, rot = mapeo_de(texs)
    receta["recorte_tex"] = archivo_de(mascara.image) if mascara is not None else None
    receta["uv_escala"] = escala
    receta["uv_rot"] = rot
    receta["notas"] = notas
    met = bsdf.inputs["Metallic"]
    receta["metal"] = float(met.default_value) if not met.is_linked else 0.0   # esferas de la corona: metalicas
    materiales_ajuste.append(receta)

# Diagnostico: que receta le toco a cada material de las guirnaldas que se enrollan
for _n in REVELADO:
    for _m, _objs in usados.items():
        if _n in _objs:
            _r = ("ajuste" if any(r["material"] == _m for r in materiales_ajuste) else
                  "vidrio" if any(r["material"] == _m for r in materiales_vidrio) else "otro (emisivo, producto o sin traducir)")
            _mt = bpy.data.materials.get(_m)
            _tipos = sorted({nd.type for nd in _mt.node_tree.nodes}) if _mt and _mt.node_tree else []
            print("[IKEA] Material de guirnalda {} -> {} | {} | nodos {}".format(_m, _r, _n, _tipos))

# --- Materiales que BRILLAN con color plano (focos, tiras LED, estrellas de luz) ---
# El USD lleva el emisivo, pero Unreal lo importa debil o sin el color. Los mandamos a M_IKEA_Foco
# (como Emission_001 de la v0003) con su color de Blender. Los que brillan con TEXTURA (flamas) no:
# siguen como producto, porque su forma sale de la textura.
def valor_color(sock):
    """Color fijo de un socket (o de un nodo RGB conectado); None si viene de una textura u otro nodo."""
    if not sock.is_linked:
        return list(sock.default_value)[:3]
    n = sock.links[0].from_node
    while n.type == "REROUTE":
        if not n.inputs[0].is_linked:
            return None
        n = n.inputs[0].links[0].from_node
    if n.type == "RGB":
        return list(n.outputs[0].default_value)[:3]
    if n.type == "BLACKBODY" and not n.inputs["Temperature"].is_linked:
        return "K{:.0f}".format(n.inputs["Temperature"].default_value)
    return None

def info_emision(mat):
    if not getattr(mat, "node_tree", None):
        return None
    for n in mat.node_tree.nodes:
        if n.type == "BSDF_PRINCIPLED":
            col, fz = n.inputs["Emission Color"], n.inputs["Emission Strength"]
        elif n.type == "EMISSION":
            col, fz = n.inputs["Color"], n.inputs["Strength"]
        else:
            continue
        fuerza = 1.0 if fz.is_linked else float(fz.default_value)
        if fuerza <= 0:
            continue
        c = valor_color(col)
        if c is None:
            continue          # emisivo con textura u otra logica: no lo tocamos
        if not isinstance(c, str) and max(c) <= 0:
            continue
        return dict(color=c, fuerza=fuerza, nodo=n.type)
    return None

materiales_emisivos = []
for nombre_mat, objs in sorted(usados.items()):
    m = bpy.data.materials.get(nombre_mat)
    info = info_emision(m) if m else None
    if info:
        info.update(material=nombre_mat, objetos=objs)
        materiales_emisivos.append(info)
print("[IKEA] Materiales emisivos (-> M_IKEA_Foco):", [(e["material"], e["color"], round(e["fuerza"], 2)) for e in materiales_emisivos])

# --- Diagnostico: arbol de nodos de los materiales que no se pudieron traducir ---
def describir_arbol(mat):
    lineas = ["== " + mat.name]
    for n in mat.node_tree.nodes:
        extra = ""
        if n.type == "TEX_IMAGE" and n.image:
            extra = " img=" + n.image.name
        for att in ("blend_type", "data_type"):
            if hasattr(n, att):
                extra += " {}={}".format(att, getattr(n, att))
        fijos = ["{}={}".format(i.name, [round(x, 3) for x in i.default_value][:4] if hasattr(i.default_value, "__len__") else round(i.default_value, 3))
                 for i in n.inputs if i.enabled and not i.is_linked and hasattr(i, "default_value") and i.type in ("RGBA", "VALUE", "VECTOR")]
        lineas.append("  [{}] {}{} | {}".format(n.type, n.name, extra, ", ".join(fijos)[:300]))
    for l in mat.node_tree.links:
        lineas.append("  {}.{} -> {}.{}".format(l.from_node.name, l.from_socket.name, l.to_node.name, l.to_socket.name))
    return "\n".join(lineas)

if no_soportados:
    with open(os.path.splitext(salida)[0] + "_no_traducidos.txt", "w", encoding="utf-8") as fdbg:
        for x in no_soportados:
            m = bpy.data.materials.get(x.split(" (")[0])
            if m and getattr(m, "node_tree", None):
                fdbg.write(describir_arbol(m) + "\n\n")

ruta_json = os.path.splitext(salida)[0] + "_materiales.json"
with open(ruta_json, "w", encoding="utf-8") as f:
    print("[IKEA] Materiales transparentes (-> M_IKEA_Vidrio):", [m["material"] for m in materiales_vidrio])
    json.dump({"producto": materiales_producto, "ajuste": materiales_ajuste, "emisivo": materiales_emisivos,
               "vidrio": materiales_vidrio},
              f, indent=2, ensure_ascii=False)
print("[IKEA] Materiales de producto:", len(materiales_producto), "| con ajuste de color:", len(materiales_ajuste), "->", ruta_json)
print("[IKEA] Sin traducir (van a la tabla manual de Unreal):", no_soportados)

# --- Mapas UV sobrantes ---
# Si una malla trae 2+ mapas UV, el USD los lleva todos y Unreal puede usar el equivocado como UV0.
# Caso real: el pino trae "UVMap" (el bueno) y "UVChannel_1", que en las hojas vale (0,0) en todos
# los vertices -> las hojas leen la esquina transparente de la textura y desaparecen.
# Dejamos solo el mapa de render activo (y los que algun nodo de sus materiales pida por nombre).
quitados = []
for me in {o.data for o in bpy.data.objects if o.type == "MESH" and o.data is not None}:
    uvs = getattr(me, "uv_layers", None)
    if uvs is None or len(uvs) < 2:
        continue
    usados = set()
    for mat in me.materials:
        if mat and getattr(mat, "node_tree", None):
            for n in mat.node_tree.nodes:
                nombre_uv = getattr(n, "uv_map", "")
                if nombre_uv:
                    usados.add(nombre_uv)
    activo = next((u.name for u in uvs if u.active_render), uvs[0].name)
    for nombre_uv in [u.name for u in uvs]:
        if nombre_uv != activo and nombre_uv not in usados and nombre_uv != "st1":
            try:
                uvs.remove(uvs[nombre_uv])
                quitados.append("{}:{}".format(me.name, nombre_uv))
            except Exception as e:   # mallas enlazadas desde otra biblioteca no se pueden editar
                print("[IKEA] No pude quitar UV", me.name, nombre_uv, e)
print("[IKEA] Mapas UV sobrantes quitados:", quitados)

# --- Nombres de mallas unicos (solo decoracion) ---
# El USD escribe cada objeto como Xform (nombre del OBJETO) con su malla adentro (nombre de la MALLA).
# Al convertir curvas, Blender nombra las mallas como otros objetos ("NurbsPath.004" es la malla de la
# guirnalda dorada Y el objeto de una tira de estrellas). En Unreal ambos quedan "NurbsPath_004_x" y el
# controlador de la tira agarraba la guirnalda: la tira y la estrella LED nunca se escondian.
# Prefijo "Malla_" en las mallas: ningun nombre de malla puede chocar con un nombre de objeto.
if MODO_DECO:
    n_mallas = 0
    for o in bpy.data.objects:
        if o.type == "MESH" and o.data is not None and not o.data.name.startswith("Malla_"):
            try:
                o.data.name = "Malla_" + o.name
                n_mallas += 1
            except Exception as e:   # mallas enlazadas de otra biblioteca
                print("[IKEA] No pude renombrar la malla de", o.name, e)
    print("[IKEA] Mallas renombradas (Malla_<objeto>):", n_mallas)

# --- Exportar (solo pasamos opciones que existan en esta version de Blender) ---
props = {p.identifier for p in bpy.ops.wm.usd_export.get_rna_type().properties}
deseadas = dict(
    filepath=salida,
    selected_objects_only=False,
    visible_objects_only=True,
    export_animation=False,
    export_hair=False,
    export_uvmaps=True,
    export_normals=True,
    export_materials=True,
    generate_preview_surface=True,
    export_textures=True,
    export_textures_mode='NEW',
    overwrite_textures=True,
    relative_paths=True,
    export_lights=True,
    export_cameras=False,
    convert_world_material=False,
    root_prim_path="/sala",
    evaluation_mode='RENDER',
)
kwargs = {k: v for k, v in deseadas.items() if k in props}
print("[IKEA] Exportando a", salida)
resultado = bpy.ops.wm.usd_export(**kwargs)
print("[IKEA] Resultado:", resultado)
