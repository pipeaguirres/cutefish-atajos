#!/bin/sh
# Instala Atajos de teclado de Cutefish para el usuario actual (sin sudo).
set -e
here="$(cd "$(dirname "$0")" && pwd)"
share="${XDG_DATA_HOME:-$HOME/.local/share}"
app_dir="$share/cutefish-atajos"
apps_dir="$share/applications"

mkdir -p "$app_dir" "$apps_dir"
cp "$here/cutefish_atajos.py" "$app_dir/cutefish_atajos.py"

# Se escribe la ruta real del usuario; los .desktop no expanden variables.
cat > "$apps_dir/cutefish-atajos.desktop" <<DESK
[Desktop Entry]
Type=Application
Name=Atajos de teclado
Comment=Ver y cambiar los atajos globales de Cutefish
Exec=/usr/bin/env python3 $app_dir/cutefish_atajos.py
Icon=preferences-desktop-keyboard
StartupWMClass=cutefish-atajos
Categories=Settings;
DESK

echo "Instalado en $app_dir"
echo "Búscala en el menú como «Atajos de teclado»."
