#!/bin/bash
# Instala Rebelión Stock en la NanoPi clonando el repositorio de GitHub.
# Uso:  sudo bash instalar_git.sh https://github.com/USUARIO/REPO.git [rama]
set -euo pipefail
URL="${1:?Indicá la URL del repositorio}"; RAMA="${2:-main}"
[ "$(id -u)" = 0 ] || exec sudo bash "$0" "$@"
APP=/opt/rebelion
apt-get update
DEBIAN_FRONTEND=noninteractive apt-get install -y git python3 python3-venv python3-pip avahi-daemon chrony
timedatectl set-timezone America/Argentina/Buenos_Aires || true
hostnamectl set-hostname rebelion || true
systemctl enable --now avahi-daemon chrony || true
mkdir -p "$APP/datos"
[ -d "$APP/app/.git" ] || git clone --branch "$RAMA" "$URL" "$APP/app"
python3 -m venv "$APP/venv"
"$APP/venv/bin/pip" install --quiet -r "$APP/app/requirements.txt"
if [ ! -f /etc/rebelion.env ]; then
  read -r -s -p "Elegí la contraseña de administrador: " CLAVE; echo
  printf 'REBELION_ADMIN_PASSWORD=%s\nREBELION_DATA_DIR=%s/datos\n' "${CLAVE:-1917}" "$APP" > /etc/rebelion.env
  chmod 600 /etc/rebelion.env
fi
cat > /etc/systemd/system/rebelion.service <<EOF
[Unit]
Description=Rebelion Stock
After=network-online.target
Wants=network-online.target

[Service]
EnvironmentFile=/etc/rebelion.env
WorkingDirectory=$APP/app
ExecStart=$APP/venv/bin/python app.py
Restart=always
RestartSec=3

[Install]
WantedBy=multi-user.target
EOF
systemctl daemon-reload
systemctl enable --now rebelion
cp "$APP/app/nanopi/actualizar_git.sh" /usr/local/bin/rebelion-actualizar && chmod +x /usr/local/bin/rebelion-actualizar
echo "Listo: http://$(hostname -I | awk '{print $1}'):5000   ·   Para actualizar:  sudo rebelion-actualizar"
