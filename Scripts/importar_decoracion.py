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
CLASE_BP = "/Game/IKEA/Blueprints/BP_ObjetoDecorativo.BP_ObjetoDecorativo_C"
RETRASO_POP_INICIO, RETRASO_POP_PASO, DURACION_POP = 0.3, 0.07, 1.2

actors_sub = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
clase = unreal.EditorAssetLibrary.load_blueprint_class(CLASE_BP)
if clase is None:
    raise RuntimeError("No encontre " + CLASE_BP)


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

    # 1) Importar con el mismo pipeline que la sala (borra la importacion anterior de esta opcion)
    IKEA_PARAMS = dict(usd=usd_deco, destino="/Game/IKEA/Decoracion/" + base, etiqueta=etiqueta,
                       carpeta_outliner="Decoracion/" + base, conservar_luces=True)
    exec(open(script_sala, encoding="utf-8").read(), globals())
    importados = list(nuevos)  # noqa: F821 (lo define importar_sala.py)

    # 2) Componentes importados por nombre normalizado
    comps = {}
    for a in importados:
        for c in a.get_components_by_class(unreal.SceneComponent):
            comps.setdefault(norm(c.get_name()), c)

    def comp_de(nombre_blender):
        return comps.get(norm(nombre_blender))

    with unreal.ScopedEditorTransaction("Controladores de decoracion O{}".format(opcion)):
        for a in actors_sub.get_all_level_actors():
            if etiqueta_ctrl in a.tags:
                actors_sub.destroy_actor(a)

        sin_anim = [e for e in receta["elementos"] if not e["animados"]]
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
        if faltan:
            ejemplo = sorted(comps)[:25]
            unreal.log_warning("[IKEA] Elementos sin componente encontrado: {} | componentes de ejemplo: {}".format(faltan, ejemplo))
