#!/bin/bash
# Install chamber_preheat.py into a mainline Klipper tree (M191 waits on the nozzle).
set -euo pipefail

KLIPPER_DIR="${1:-$HOME/klipper}"
SRC="$(cd "$(dirname "$0")/.." && pwd)/klipper/extras/chamber_preheat.py"
DEST="$KLIPPER_DIR/klippy/extras/chamber_preheat.py"

if [[ ! -d "$KLIPPER_DIR/klippy/extras" ]]; then
  echo "Klipper extras directory not found: $KLIPPER_DIR/klippy/extras" >&2
  exit 1
fi

cp "$SRC" "$DEST"
echo "Installed chamber_preheat.py -> $DEST"
echo "Copy config/chamber_preheat.cfg and add [include chamber_preheat.cfg] after chamber_macros.cfg."
echo "Restart Klipper after updating config."
