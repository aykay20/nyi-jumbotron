#!/usr/bin/env python3
"""Power check for the Islanders jumbotron's helper server (Raspberry Pi 4).

The jumbotron page reads a "throttled" value from the server's /info answer.
During the test replay (press T, or tap the screen 3 times) it checks every
2 seconds and shows a POWER CHECK card at the end: POWER OK, LOW VOLTAGE,
or NOT MEASURED (when /info has no "throttled" yet).

How to add it to the helper server (port 8765):
  1. Copy this file next to the server.
  2. In the server:      import power_watch
                         power_watch.start()          # once, at start-up
  3. Where the server builds the /info answer, add:
                         info["throttled"] = power_watch.latest()
  4. Optional: before sending an LED effect, scale its brightness:
                         brightness = power_watch.led_cap(brightness)

It only reads `vcgencmd get_throttled`, which ships with Raspberry Pi OS.
Bit 0 = voltage is low right now. Bit 16 = voltage has been low since boot.
"""
import subprocess
import threading
import time
from pathlib import Path

LOG = Path(__file__).resolve().parent / "power.log"
CHECK_EVERY = 2.0   # seconds
DIM_FACTOR = 0.6    # LED brightness multiplier after the voltage has dipped

_state = {"value": None, "dipped": False}


def read_throttled():
    """Return the get_throttled number (e.g. 0x50005) as a hex string, or None."""
    try:
        out = subprocess.run(["vcgencmd", "get_throttled"], capture_output=True,
                             text=True, timeout=2).stdout.strip()
        return out.split("=", 1)[1] if "=" in out else None   # "throttled=0x0"
    except Exception:
        return None


def latest():
    """The last reading, for /info. None if vcgencmd isn't available."""
    return _state["value"]


def led_cap(brightness):
    """Lower LED brightness once the supply has dipped, to protect the 3 A budget."""
    return int(brightness * DIM_FACTOR) if _state["dipped"] else brightness


def _loop():
    last_low = False
    while True:
        v = read_throttled()
        _state["value"] = v
        if v is not None:
            n = int(v, 16)
            low = bool(n & 0x1)
            if low:
                _state["dipped"] = True
            if low != last_low:   # write a line only when it changes
                with LOG.open("a") as f:
                    f.write(time.strftime("%Y-%m-%d %H:%M:%S") +
                            (" LOW VOLTAGE " if low else " voltage ok ") + v + "\n")
            last_low = low
        time.sleep(CHECK_EVERY)


def start():
    threading.Thread(target=_loop, daemon=True).start()


if __name__ == "__main__":
    print("throttled =", read_throttled())
