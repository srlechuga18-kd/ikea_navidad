#!/bin/bash
# Exporta la decoracion de las versiones de arte del 15 dic a Importar/Deco (lo que lee importar_decoracion.py).
# Respaldo de la anterior: Importar/Deco_respaldo_14dic.
#   bash "/Users/ale/Documents/Unreal Projects/IKEA_Navidad/Scripts/blender/exportar_deco_final.sh"
BL="/Applications/Blender 2.app/Contents/MacOS/Blender"
ARTE="/Users/ale/Documents/Montalvo/IKEA - Dic 2026/animaciones"
PROY="/Users/ale/Documents/Unreal Projects/IKEA_Navidad"
OUT="$PROY/Importar/Deco"
LOG="$OUT/log_export_15dic.txt"; : > "$LOG"
for par in "SALA_A-SH01_Animation_v0005.blend 1" "SALA_B-SH01_Animation_v0002.blend 2" "SALA_C-SH01_Animation_v0002.blend 3"; do
  set -- $par
  echo "== deco_o$2 <- $1" | tee -a "$LOG"
  "$BL" -b "$ARTE/$1" -P "$PROY/Scripts/blender/exportar_usd.py" -- "$OUT/deco_o$2.usd" --deco $2 >> "$LOG" 2>&1
done
echo "== LISTO" | tee -a "$LOG"
grep "Revelado\|ERROR\|Traceback" "$LOG"
