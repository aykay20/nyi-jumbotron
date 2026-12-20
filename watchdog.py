#!/usr/bin/env python3
# Kanner Kreations Jumbotron: keeps the helper program honest.
# Every 15 seconds it asks the helper "are you there?". If the helper doesn't answer 3 times in a row,
# it stops the stuck helper; launch.sh starts a fresh one 2 seconds later. It writes each restart into problems.log.
import os, time, urllib.request, signal, subprocess
HERE = os.path.dirname(os.path.abspath(__file__))
PID = os.path.join(HERE, 'watchdog.pid')
LOG = os.path.join(HERE, 'problems.log')
def note(t):
    try:
        old = open(LOG).read().splitlines()[-199:] if os.path.isfile(LOG) else []
        open(LOG, 'w').write('\n'.join(old + [time.strftime('%a %I:%M:%S %p') + '  ' + t]) + '\n')
    except Exception: pass
def alive(pid):
    try: os.kill(pid, 0); return True
    except Exception: return False
try:
    old = int(open(PID).read().strip())
    if old != os.getpid() and alive(old) and 'watchdog' in open('/proc/%d/cmdline' % old).read(): raise SystemExit  # one watchdog is enough
except (FileNotFoundError, ValueError, ProcessLookupError, PermissionError): pass
open(PID, 'w').write(str(os.getpid()))
fails = 0; time.sleep(30)  # give the helper time to start
while True:
    try:
        urllib.request.urlopen('http://127.0.0.1:8765/ping', timeout=5).read(); fails = 0
    except Exception:
        fails += 1
        if fails >= 3:
            out = subprocess.run(['pgrep', '-f', 'jumbotron_server.py'], capture_output=True, text=True).stdout.split()
            for p in out:
                try: os.kill(int(p), signal.SIGKILL)
                except Exception: pass
            note('watchdog: the helper stopped answering for 45 seconds, so it was restarted')
            fails = 0; time.sleep(30)
    time.sleep(15)
