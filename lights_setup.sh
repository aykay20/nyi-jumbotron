#!/bin/bash
# One-time setup for the light strip. Started by the "Set up the lights" button on the control page.
set -e
SRC="$(cd "$(dirname "$0")" && pwd)"; D=/opt/jumbo-lights
[ "$(id -u)" = 0 ] || { echo "FAILED: needs sudo"; exit 1; }
echo "Step 1 of 3: getting the light program (this can take a few minutes)"
mkdir -p "$D/lib"
get() { python3 -m pip install -q --upgrade --target "$D/lib" rpi_ws281x==5.0.0; }
if ! PYTHONPATH="$D/lib" python3 -c 'import rpi_ws281x' 2>/dev/null; then
  if ! get; then
    echo "Getting two more pieces it needs"
    apt-get update -qq && DEBIAN_FRONTEND=noninteractive apt-get install -y -qq python3-pip python3-dev gcc && get
  fi
fi
PYTHONPATH="$D/lib" python3 -c 'import rpi_ws281x'
echo "Step 2 of 3: making the lights start by themselves"
install -m 644 "$SRC/lights_driver.py" "$D/lights_driver.py"
cat > /etc/systemd/system/jumbo-lights.service <<U
[Unit]
Description=Jumbotron light strip
[Service]
ExecStart=/usr/bin/python3 $D/lights_driver.py
Restart=always
RestartSec=3
[Install]
WantedBy=multi-user.target
U
systemctl daemon-reload
systemctl enable jumbo-lights.service
echo "Step 3 of 3: freeing the light pin"
# the headphone hole and the light strip share the same part of the chip; Bluetooth and HDMI sound are separate
echo "blacklist snd_bcm2835" > /etc/modprobe.d/jumbo-lights.conf
echo "SETUP DONE"
