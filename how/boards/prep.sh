#!/bin/bash
# KiCad 5 boards -> KiCad 9 boards whose human routing passes the rule check (PCBWorld's own chain). D=data/pcbraw picks the second sample. Usage: prep.sh STEP [WORKERS]
cd "$(dirname "$0")/../.."; W=${2:-2}
src/tools/kicad.sh ${D:-data/pcbench} env PCBENCH_PCBS_ROOT=/work/PCBs PCBENCH_V9_ROOT=/work/v9 PCBENCH_NEWDRC_OUT=/work/newdrc \
  PYTHONPATH=/work/pw KICAD_CLI=/usr/bin/kicad-cli PCBNEW_PYTHON=/usr/bin/python3 nice -n 15 python3 pw/tools/datagen/pcbench_prep/$1.py --workers $W
