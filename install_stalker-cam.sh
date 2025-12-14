#!/usr/bin/env bash
set -euo pipefail

APP_NAME="Stalker-Cam"
SRC_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

# Destination
DEST_DIR="${HOME}/.local/share/stalker-cam"
APP_DIR="${HOME}/.local/share/applications"

mkdir -p "${DEST_DIR}"
mkdir -p "${APP_DIR}"

# Copy required files (expects ui_camcount.py and camcount.py in same folder as this installer)
for f in ui_camcount.py camcount.py stalker-cam.png; do
  if [[ ! -f "${SRC_DIR}/${f}" ]]; then
    echo "Puuttuu tiedosto: ${SRC_DIR}/${f}"
    echo "Varmista, että ui_camcount.py, camcount.py ja stalker-cam.png ovat samassa kansiossa install-skriptin kanssa."
    exit 1
  fi
done

cp -f "${SRC_DIR}/ui_camcount.py" "${DEST_DIR}/ui_camcount.py"
cp -f "${SRC_DIR}/camcount.py" "${DEST_DIR}/camcount.py"
cp -f "${SRC_DIR}/stalker-cam.png" "${DEST_DIR}/stalker-cam.png"

chmod +x "${DEST_DIR}/ui_camcount.py" || true
chmod +x "${DEST_DIR}/camcount.py" || true

# Desktop file
DESKTOP_FILE="${APP_DIR}/Stalker-Cam.desktop"
cat > "${DESKTOP_FILE}" <<EOF
[Desktop Entry]
Type=Application
Version=1.0
Name=Stalker-Cam
Comment=Camera watcher UI for camcount
Exec=python3 ${HOME}/.local/share/stalker-cam/ui_camcount.py
Path=${HOME}/.local/share/stalker-cam
Icon=${HOME}/.local/share/stalker-cam/stalker-cam.png
Terminal=false
Categories=Utility;Video;
StartupNotify=true
EOF

chmod +x "${DESKTOP_FILE}" || true

# Update desktop database if tool exists
if command -v update-desktop-database >/dev/null 2>&1; then
  update-desktop-database "${APP_DIR}" >/dev/null 2>&1 || true
fi

echo "Asennettu: ${APP_NAME}"
echo "Käynnistin: ${DESKTOP_FILE}"
echo "Jos ei näy valikossa heti, kirjaudu ulos ja sisään tai käynnistä Cinnamon uudelleen."
