#!/bin/bash
# Actualiza la NanoPi desde GitHub sin tocar los datos.  Uso:  sudo rebelion-actualizar [rama]
set -euo pipefail
[ "$(id -u)" = 0 ] || exec sudo bash "$0" "$@"
APP=/opt/rebelion
mkdir -p "$APP/datos/backups"
cp -a "$APP/datos/rebelion.db" "$APP/datos/backups/antes_de_actualizar_$(date +%Y%m%d_%H%M%S).db" 2>/dev/null || true
cd "$APP/app"
git fetch --quiet origin
git reset --hard "origin/${1:-$(git rev-parse --abbrev-ref HEAD)}"
"$APP/venv/bin/pip" install --quiet -r requirements.txt
systemctl restart rebelion
sleep 2
systemctl is-active rebelion && echo "Actualizado a: $(git log -1 --format='%h %s')"
