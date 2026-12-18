#!/bin/bash
# Starts the jumbotron full screen. To close it: hold Alt and press F4.
cd "$HOME/jumbotron"
( while true; do python3 "$HOME/jumbotron/jumbotron_server.py"; sleep 2; done ) &
sleep 6
B=$(command -v chromium || command -v chromium-browser)
exec "$B" --kiosk --noerrdialogs --disable-infobars --no-first-run \
  --autoplay-policy=no-user-gesture-required --password-store=basic \
  --user-data-dir="$HOME/.jumbotron-browser" --touch-events=enabled --ozone-platform-hint=auto \
  "http://127.0.0.1:8765/index.html"
