#!/bin/bash
# Kanner Kreations Jumbotron installer / updater. Run with:  bash /boot/firmware/jumbotron/install.sh
SRC="$(cd "$(dirname "$0")" && pwd)"
if [ ! -f "$SRC/index.html" ]; then echo "PROBLEM: index.html is missing next to install.sh. Copy the folder again."; exit 1; fi
echo "Stopping the old version..."
pkill -f jumbotron_server.py 2>/dev/null; pkill -f jumbotron-browser 2>/dev/null
echo "Copying the jumbotron files..."
rm -rf "$HOME/jumbotron"
cp -r "$SRC" "$HOME/jumbotron"
chmod +x "$HOME/jumbotron/launch.sh"
echo "Setting it to start by itself..."
mkdir -p "$HOME/.config/autostart"
cat > "$HOME/.config/autostart/jumbotron.desktop" <<DESK
[Desktop Entry]
Type=Application
Name=Jumbotron
Exec=$HOME/jumbotron/launch.sh
DESK
echo "Keeping the screen from going dark..."
sudo raspi-config nonint do_blanking 1 || echo "(screen-dark setting skipped)"
if [ -d /boot/firmware/jumbotron_v1 ]; then echo "Removing the old extra copy (jumbotron_v1) from the card..."; sudo rm -rf /boot/firmware/jumbotron_v1; fi
echo ""
echo "ALL DONE. The Pi restarts in 10 seconds and the jumbotron starts by itself."
sleep 10
sudo reboot
