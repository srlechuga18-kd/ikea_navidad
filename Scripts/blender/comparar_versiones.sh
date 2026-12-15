#!/bin/bash
# Compara las versiones nuevas de arte con las que tenemos importadas. NO toca Unreal ni Importar/Deco.
# Todo se escribe en Importar/comparar_1215/.  Uso (Terminal):
#   bash "/Users/ale/Documents/Unreal Projects/IKEA_Navidad/Scripts/blender/comparar_versiones.sh"
BL="/Applications/Blender 2.app/Contents/MacOS/Blender"
ARTE="/Users/ale/Documents/Montalvo/IKEA - Dic 2026/animaciones"
PROY="/Users/ale/Documents/Unreal Projects/IKEA_Navidad"
S="$PROY/Scripts/blender"
OUT="$PROY/Importar/comparar_1215"
mkdir -p "$OUT"
LOG="$OUT/log.txt"; : > "$LOG"

reporte() {   # $1 = archivo .blend, $2 = nombre del json
  echo "== Reporte $2" | tee -a "$LOG"
  "$BL" -b "$ARTE/$1" -P "$S/reporte_version.py" -- "$OUT/$2.json" >> "$LOG" 2>&1
}
exportar() {  # $1 = archivo .blend, $2 = salida .usd, $3.. = extras (--deco N)
  echo "== Exportar $2" | tee -a "$LOG"
  "$BL" -b "$ARTE/$1" -P "$S/exportar_usd.py" -- "$OUT/$2" "${@:3}" >> "$LOG" 2>&1
}

reporte SALA_A-SH01_Animation_v0004.blend A_v0004
reporte SALA_A-SH01_Animation_v0005.blend A_v0005
reporte SALA_B-SH01_Animation_v0001.blend B_v0001
reporte SALA_B-SH01_Animation_v0002.blend B_v0002
reporte SALA_C-SH01_Animation_v0001.blend C_v0001
reporte SALA_C-SH01_Animation_v0002.blend C_v0002

exportar SALA_A-SH01_Animation_v0005.blend sala_v0010.usd
exportar SALA_A-SH01_Animation_v0005.blend deco_o1.usd --deco 1
exportar SALA_B-SH01_Animation_v0002.blend deco_o2.usd --deco 2
exportar SALA_C-SH01_Animation_v0002.blend deco_o3.usd --deco 3

echo "== LISTO. Resultados en $OUT" | tee -a "$LOG"
grep -c "Traceback\|Error" "$LOG" | xargs -I{} echo "Errores en el log: {}"
