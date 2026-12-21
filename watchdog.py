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
    if old != os.getpid() and alive(old) and 'watchdog' in open('/proc/%d/cmdline' % old).read():
        # one watchdog is enough, unless that one is running older code than this file (after an update): then this one takes over
        started = os.stat('/proc/%d' % old).st_mtime
        if started >= os.path.getmtime(os.path.abspath(__file__)): raise SystemExit
        os.kill(old, signal.SIGTERM)
except (FileNotFoundError, ValueError, ProcessLookupError, PermissionError): pass
open(PID, 'w').write(str(os.getpid()))
BROWSER = ['--kiosk', '--noerrdialogs', '--disable-infobars', '--no-first-run', '--autoplay-policy=no-user-gesture-required',
           '--password-store=basic', '--user-data-dir=' + os.path.expanduser('~/.jumbotron-browser'), '--touch-events=enabled',
           '--ozone-platform-hint=auto', 'http://127.0.0.1:8765/index.html']
def restart_browser():
    # the screen stopped saying it's alive (white screen, crashed page): close the browser and open the jumbotron again
    import shutil
    b = shutil.which('chromium') or shutil.which('chromium-browser')
    if not b: return
    subprocess.run(['pkill', '-TERM', '-f', 'jumbotron-browser'], capture_output=True); time.sleep(5)
    subprocess.run(['pkill', '-KILL', '-f', 'jumbotron-browser'], capture_output=True); time.sleep(1)
    subprocess.Popen([b] + BROWSER, start_new_session=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    note('watchdog: the screen stopped answering for 2 minutes (white or frozen page), so the browser was restarted')
fails = 0; time.sleep(30)  # give the helper time to start
seen_beat = False; last_browser = 0
while True:
    try:
        ans = urllib.request.urlopen('http://127.0.0.1:8765/ping', timeout=5).read().decode().split(); fails = 0
        age = ans[1] if len(ans) > 1 else '-'
        if age != '-':
            if int(age) < 60: seen_beat = True
            elif seen_beat and int(age) > 120 and time.time() - last_browser > 300:
                last_browser = time.time(); seen_beat = False; restart_browser()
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
