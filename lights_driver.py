#!/usr/bin/env python3
"""Runs as a small system service. It only takes finished colors from the jumbotron (this Pi only) and puts them on the strip.
The patterns live in leds.py, so new patterns arrive with normal updates and this file stays put.
Packet: b'JL', brightness (1 byte), then red, green, blue for each light."""
import os, signal, socket, sys, time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'lib'))
PORT = 8766; MAX = 120
LIMIT_MA = 800          # the strip never gets more than this, whatever is asked for (one 3 A supply runs everything)
MA_PER_CHANNEL = 20.0   # worst case for one color of one light at full

def limit(bright, rgb):
    """Brightness (0-255) that keeps the whole strip under LIMIT_MA."""
    ma = sum(rgb) / 255.0 * MA_PER_CHANNEL * bright / 255.0
    return bright if ma <= LIMIT_MA else int(bright * LIMIT_MA / ma)

def main():
    from rpi_ws281x import PixelStrip, Color
    strip = PixelStrip(MAX, 18, 800000, 10, False, 90, 0); strip.begin()
    def dark(*_):
        for i in range(MAX): strip.setPixelColor(i, 0)
        strip.show()
    def stop(*_): dark(); os._exit(0)
    signal.signal(signal.SIGTERM, stop); signal.signal(signal.SIGINT, stop)
    dark()
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM); s.bind(('127.0.0.1', PORT)); s.settimeout(3)
    lit = False
    while True:
        try: d = s.recv(3 + MAX * 3)
        except socket.timeout:
            if lit: dark(); lit = False      # the jumbotron stopped talking: go dark, don't freeze on a color
            continue
        if d[:2] != b'JL' or len(d) < 3: continue
        rgb = d[3:3 + (len(d) - 3) // 3 * 3]; n = len(rgb) // 3
        strip.setBrightness(limit(d[2], rgb))
        for i in range(MAX): strip.setPixelColor(i, Color(rgb[3 * i], rgb[3 * i + 1], rgb[3 * i + 2]) if i < n else 0)
        strip.show(); lit = True
if __name__ == '__main__': main()
