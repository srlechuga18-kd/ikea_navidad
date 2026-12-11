"""
Importa los assets de UI y las fuentes de la carpeta compartida a /Game/IKEA/UI.

Uso (Output Log, modo Python):
  exec(open("/Users/ale/Documents/Unreal Projects/IKEA_Navidad/Scripts/importar_ui.py").read())

Texturas con ajustes de UI (sin mipmaps, grupo UI, compresion UserInterface2D = nitidas y con alfa).
Fuentes: se importan como Font Face; el Font compuesto (F_NotoIKEA) se arma a mano una vez.
Correrlo otra vez reemplaza los assets (si diseño manda versiones nuevas, solo reemplaza los PNG).
"""
import unreal, os

BASE = "/Users/ale/Documents/Montalvo/IKEA - Dic 2026"
DESTINO = "/Game/IKEA/UI"
TEXTURAS = {
    "Assets/Logo.png": "T_UI_Logo",
    "Assets/C1.png": "T_UI_EsquinaInfIzq",
    "Assets/C2.png": "T_UI_EsquinaSupDer",
    "Assets/Star 1.png": "T_UI_Destello",
}
FUENTES = {
    "Fonts/Noto Ikea/NotoIKEALatin-Regular.ttf": "FF_NotoIKEA_Regular",
    "Fonts/Noto Ikea/NotoIKEALatin-Bold.ttf": "FF_NotoIKEA_Bold",
    "Fonts/Noto Ikea/NotoIKEALatin-Italic.ttf": "FF_NotoIKEA_Italic",
    "Fonts/Noto Ikea/NotoIKEALatin-BoldItalic.ttf": "FF_NotoIKEA_BoldItalic",
}


def importar(ruta, carpeta, nombre):
    t = unreal.AssetImportTask()
    t.filename = ruta
    t.destination_path = carpeta
    t.destination_name = nombre
    t.automated = True
    t.replace_existing = True
    t.save = True
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([t])
    return unreal.EditorAssetLibrary.load_asset(carpeta + "/" + nombre)


for rel, nombre in TEXTURAS.items():
    tex = importar(os.path.join(BASE, rel), DESTINO, nombre)
    if tex is None:
        unreal.log_warning("[UI] No pude importar " + rel)
        continue
    tex.set_editor_property("lod_group", unreal.TextureGroup.TEXTUREGROUP_UI)
    tex.set_editor_property("mip_gen_settings", unreal.TextureMipGenSettings.TMGS_NO_MIPMAPS)
    tex.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_EDITOR_ICON)  # = UserInterface2D (RGBA)
    tex.set_editor_property("never_stream", True)
    unreal.EditorAssetLibrary.save_loaded_asset(tex)
    unreal.log("[UI] Textura {} lista".format(nombre))

for rel, nombre in FUENTES.items():
    ff = importar(os.path.join(BASE, rel), DESTINO + "/Fuentes", nombre)
    unreal.log("[UI] Fuente {}: {}".format(nombre, "ok" if ff else "FALLO"))
