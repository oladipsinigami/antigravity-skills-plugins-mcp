"""A separate Chrome just for Google Flow, running off-screen, so Flow jobs never take over the user's screen.

  python tools/flowchrome.py signin   one time: opens this Chrome ON screen, without remote debugging (Google refuses
                                      sign-in in a debuggable browser). Sign in to Google + flow.google.com, close it.
  python tools/flowchrome.py start    starts it off-screen with remote debugging on port 9333 (idempotent)
  python tools/flowchrome.py status   running? signed in to Flow?
  python tools/flowchrome.py show     move the window on screen (to watch a job); `hide` moves it back off-screen
  python tools/flowchrome.py stop     closes this Chrome (only processes using its own profile folder)
  python tools/flowchrome.py close-idle <s>   after s seconds, closes it if no Flow job holds the lock (flowgen starts this
                                      after every job: config flow.close_when_idle_s, owner Nov 15 2026)
  python tools/flowchrome.py reap     (Mac; start() runs it detached) closes the browser once no Flow job has run for
                                      config flow.close_unused_min minutes (default 20), Nov 19 2026

Own profile: %USERPROFILE%\\AdStudio\\FlowChrome (cookies and Google sign-in live there, apart from the user's Chrome).
On the Mac (Nov 14 2026): ~/AdStudio/FlowChrome, driven in Brave (or Google Chrome if Brave is missing; tools/machine.py).
Since Nov 15 2026 it runs headless there (no window, never in front, one tab per start: mac_headless, clean_session);
`signin` still opens a normal window, as Google needs one to sign in.
Not under %LOCALAPPDATA%: the Claude desktop app is a packaged app, so programs it starts write AppData into the app's
own private copy (Packages\\Claude_...\\LocalCache), and a profile signed in from one place looked signed out from
another (Oct 5 2026).
Switches: --disable-features=CalculateNativeWinOcclusion and --disable-backgrounding-occluded-windows keep an
off-screen window "visible" to Chrome, so it keeps painting and CDP clicks don't hang (tested Oct 5 2026: off-screen
at -2600,0, visibility "visible", clicks 0.03 s). OptimizationGuideModelDownloading is disabled in the same flag
(Nov 6 2026): it stops this profile re-downloading Chrome's ~4 GB on-device AI model. Remote debugging on a private port means no "Allow remote
debugging?" prompt. tools/flowgen.py uses it when config flow.browser = "background"."""
import json, os, shutil, subprocess, sys, time, urllib.request

try:
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import nowindow  # noqa: F401
except Exception:
    pass

PORT = 9333
PROFILE = os.environ.get('FLOW_CHROME_PROFILE') or os.path.join(os.path.expanduser('~'), '.google-flow-kit', 'FlowChrome')
CDP = f'http://127.0.0.1:{PORT}'
OFF = (-2600, 0); ON = (60, 40); SIZE = (1280, 900)
SWITCHES = ['--no-first-run', '--no-default-browser-check', '--disable-backgrounding-occluded-windows',
            '--disable-renderer-backgrounding', '--disable-background-timer-throttling',
            # one combined --disable-features flag: Chrome keeps only the LAST one when repeated.
            # OptimizationGuideModelDownloading: stop this bot profile re-downloading the ~4 GB on-device AI model
            # (audit Nov 6 2026); CalculateNativeWinOcclusion: keep the off-screen window painting (docstring).
            '--disable-features=CalculateNativeWinOcclusion,OptimizationGuideModelDownloading',
            # Audit Nov 7 2026: this profile is signed into Chrome with the owner's account and carries 21 of their extensions,
            # ~8 with content scripts on flow.google.com; Flow's "unusual activity" text names page-modifying extensions. The bot
            # Chrome runs with every extension off and Chrome sync off (the web sign-in cookies stay). profile_report() shows both.
            '--disable-extensions', '--disable-sync',
            # Owner, Nov 18 2026: the headless browser played Flow's clips out loud on the Mac (hover previews): never any sound.
            '--mute-audio',
            # Dec 26 2026: remote debugging alone does not set navigator.webdriver, but this also keeps the page from
            # flagging a CDP-driven session as automation; no fingerprint spoofing, just the browser's own switch.
            '--disable-blink-features=AutomationControlled']


def chrome():
    """The browser binary: checks env overrides and config flow.chrome_path first, then standard Chrome / Brave paths."""
    try:
        cfgv = (json.load(open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'config.json'), encoding='utf-8')).get('flow') or {}).get('chrome_path', '')
    except Exception:
        cfgv = ''
    overrides = [os.environ.get('FLOW_CHROME_PATH', ''), os.environ.get('ADSTUDIO_CHROME', ''), cfgv]
    if os.name != 'nt':
        cands = overrides + [
            '/Applications/Brave Browser.app/Contents/MacOS/Brave Browser',
            '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
            '/Applications/Chromium.app/Contents/MacOS/Chromium',
            shutil.which('brave-browser') or '', shutil.which('google-chrome') or '', shutil.which('chromium') or '',
        ]
    else:
        local = os.environ.get('LOCALAPPDATA', '')
        cands = overrides + [
            r'C:\Program Files\Google\Chrome\Application\chrome.exe',
            r'C:\Program Files (x86)\Google\Chrome\Application\chrome.exe',
            os.path.join(local, r'Google\Chrome\Application\chrome.exe'),
            r'C:\Program Files\BraveSoftware\Brave-Browser\Application\brave.exe',
            r'C:\Program Files (x86)\BraveSoftware\Brave-Browser\Application\brave.exe',
            os.path.join(local, r'BraveSoftware\Brave-Browser\Application\brave.exe'),
        ]
    for p in cands:
        if p and os.path.exists(p): return p
    sys.exit('flowchrome: no Chromium browser found (install Google Chrome or Brave, or set flow.chrome_path in config.json)')


def up():
    try: return json.load(urllib.request.urlopen(f'{CDP}/json/version', timeout=1))
    except Exception: return None


def procs():
    """PIDs of browser processes using OUR profile folder (never the user's own browser)."""
    if os.name != 'nt':  # Mac: match the --user-data-dir argument of our profile, whatever the browser
        out = subprocess.run(['pgrep', '-f', '--', f'--user-data-dir={PROFILE}'], capture_output=True, text=True).stdout
        return [int(x) for x in out.split() if x.isdigit() and int(x) != os.getpid()]
    needle = os.path.basename(os.path.normpath(PROFILE)).replace("'", "''")
    ps_cmd = (
        "Get-CimInstance Win32_Process -Filter \"Name='chrome.exe' OR Name='brave.exe'\" "
        f"| Where-Object {{ $_.CommandLine -like '*{needle}*' }} | ForEach-Object {{ $_.ProcessId }}"
    )
    out = subprocess.run(['powershell', '-NoProfile', '-Command', ps_cmd], capture_output=True, text=True,
                         encoding='utf-8', errors='replace').stdout
    return [int(x) for x in out.split() if x.isdigit() and int(x) != os.getpid()]


def main_procs():
    """Main browser process PIDs only (ignores orphaned --type=gpu-process / renderer helpers on Windows)."""
    if os.name != 'nt':
        return procs()
    needle = os.path.basename(os.path.normpath(PROFILE)).replace("'", "''")
    ps_cmd = (
        "Get-CimInstance Win32_Process -Filter \"Name='chrome.exe' OR Name='brave.exe'\" "
        f"| Where-Object {{ $_.CommandLine -like '*{needle}*' -and $_.CommandLine -notlike '*--type=*' }} "
        "| ForEach-Object { $_.ProcessId }"
    )
    out = subprocess.run(['powershell', '-NoProfile', '-Command', ps_cmd], capture_output=True, text=True,
                         encoding='utf-8', errors='replace').stdout
    return [int(x) for x in out.split() if x.isdigit() and int(x) != os.getpid()]


MAC = sys.platform == 'darwin'


def is_headless():
    """Run the isolated Flow browser with --headless=new (no window at all) on macOS or Windows.
    ADSTUDIO_FLOW_HEADLESS=0 (or config flow.mac_headless / flow.win_headless = false) switches back to a window."""
    v = os.environ.get('ADSTUDIO_FLOW_HEADLESS')
    if v is not None: return v != '0'
    try:
        fcfg = (json.load(open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'config.json'), encoding='utf-8')).get('flow') or {})
    except Exception:
        fcfg = {}
    if MAC: return bool(fcfg.get('mac_headless', True))
    if os.name == 'nt': return bool(fcfg.get('win_headless', True))
    return False


mac_headless = is_headless


def headless_ua():
    """The browser's own user agent with "HeadlessChrome" read as "Chrome" (a headless UA says so), probed once per browser
    version on a throwaway profile and port, and cached beside the profile."""
    exe = chrome(); st = os.stat(exe); key = f'{st.st_size}:{int(st.st_mtime)}'; cf = PROFILE + '-ua.json'
    try:
        c = json.load(open(cf, encoding='utf-8'))
        if c.get('key') == key and c.get('ua'): return c['ua']
    except (OSError, ValueError): pass
    import socket, tempfile
    s = socket.socket(); s.bind(('127.0.0.1', 0)); port = s.getsockname()[1]; s.close()
    tmp = tempfile.mkdtemp(prefix='flowchrome_ua_')
    kw = {'creationflags': 0x08000000} if os.name == 'nt' else {}
    p = subprocess.Popen([exe, '--headless=new', f'--user-data-dir={tmp}', f'--remote-debugging-port={port}', '--no-first-run', 'about:blank'],
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, **kw)
    ua = ''
    try:
        for _ in range(40):
            try: ua = json.load(urllib.request.urlopen(f'http://127.0.0.1:{port}/json/version', timeout=1)).get('User-Agent', ''); break
            except Exception: time.sleep(0.25)
    finally:
        p.terminate()
        try: p.wait(timeout=10)
        except Exception: p.kill()
        shutil.rmtree(tmp, ignore_errors=True)
    ua = ua.replace('HeadlessChrome', 'Chrome')
    if ua:
        os.makedirs(os.path.dirname(cf), exist_ok=True)
        with open(cf, 'w', encoding='utf-8') as f: json.dump({'key': key, 'ua': ua}, f)
    return ua


def clean_session():
    """The last session's tabs: a stop is a kill, so the browser restored every Flow tab of every earlier run on the next
    start (7 tabs before any job on Nov 15 2026). Only ever this profile's files, only while it is closed."""
    for n in ('Sessions', 'Current Session', 'Current Tabs', 'Last Session', 'Last Tabs'):
        p = os.path.join(PROFILE, 'Default', n)
        if os.path.isdir(p): shutil.rmtree(p, ignore_errors=True)
        elif os.path.exists(p):
            try: os.remove(p)
            except OSError: pass


def launch(args):
    os.makedirs(PROFILE, exist_ok=True)
    kw = {'creationflags': 0x00000008 | 0x00000200} if os.name == 'nt' else {'start_new_session': True}  # detached: outlives the caller
    subprocess.Popen([chrome(), f'--user-data-dir={PROFILE}'] + args, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                     close_fds=True, **kw)


REAPER_PID = PROFILE + '-reaper.pid'


def unused_min():
    """config flow.close_unused_min (default 20; 0 = never); ADSTUDIO_FLOW_UNUSED_MIN overrides (tests)."""
    try: return float(os.environ['ADSTUDIO_FLOW_UNUSED_MIN'])
    except (KeyError, ValueError): pass
    try: return float((json.load(open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'config.json'), encoding='utf-8')).get('flow') or {}).get('close_unused_min', 20))
    except Exception: return 20.0


def last_flow_activity():
    """Now while a Flow job holds the lock, else the newest write to Flow's status.json / ledger.jsonl."""
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import flowguard as FG
    if os.path.isdir(FG.guard_lock_path()): return time.time()
    ts = [os.path.getmtime(p) for p in (os.path.join(FG.guard_home(), n) for n in ('status.json', 'ledger.jsonl')) if os.path.exists(p)]
    return max(ts) if ts else 0.0


def reaper_alive():
    try:
        pid = int(open(REAPER_PID).read().split()[0])
    except (OSError, ValueError, IndexError):
        return False
    if os.name == 'nt':
        out = subprocess.run(['tasklist', '/FI', f'PID eq {pid}', '/NH'], capture_output=True, text=True,
                             encoding='utf-8', errors='replace').stdout
        return str(pid) in out
    try:
        os.kill(pid, 0)
        return True
    except OSError:
        return False


def reap(poll=60):
    """Owner, Nov 19 2026 (Brave crashed twice with this headless copy left running for hours): close-idle only runs after a
    flowgen job, so a browser started by hand (a probe, a status check, a harness session) stayed up forever, blocked Brave's
    own updates and took the owner's Dock clicks. This watcher lives as long as the browser and closes it (close_when_idle,
    under the Flow lock) once no Flow job has run for flow.close_unused_min minutes since it started. The next job's start()
    opens it again."""
    with open(REAPER_PID, 'w') as f: f.write(str(os.getpid()))
    born = time.time()
    try:
        while True:
            time.sleep(poll)
            if not up() and not procs(): return 'not running'
            m = unused_min()
            if m > 0 and time.time() - max(born, last_flow_activity()) >= m * 60:
                r = close_when_idle(0)
                if r in ('closed', 'not running'): return r
    finally:
        try: os.remove(REAPER_PID)
        except OSError: pass


def ensure_reaper():
    if (MAC or os.name == 'nt') and not reaper_alive() and unused_min() > 0 and os.environ.get('ADSTUDIO_FLOW_KEEP_OPEN') != '1':
        kw = {'creationflags': 0x00000008 | 0x00000200 | 0x08000000} if os.name == 'nt' else {'start_new_session': True}
        try: subprocess.Popen([sys.executable, os.path.abspath(__file__), 'reap'], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                              stderr=subprocess.DEVNULL, close_fds=True, **kw)
        except OSError: pass


def start(wait=20):
    if up(): ensure_reaper(); return True
    if main_procs(): sys.exit('flowchrome: it is open without remote debugging (the sign-in window?): close it, then start again')
    if procs(): stop()
    clean_session()
    if is_headless():
        ua = headless_ua()
        launch([f'--remote-debugging-port={PORT}', f'--window-size={SIZE[0]},{SIZE[1]}', '--headless=new']
               + ([f'--user-agent={ua}'] if ua else []) + SWITCHES + ['https://flow.google.com/'])
    elif MAC:
        launch([f'--remote-debugging-port={PORT}', f'--window-size={SIZE[0]},{SIZE[1]}'] + SWITCHES + ['https://flow.google.com/'])
    else:
        launch([f'--remote-debugging-port={PORT}', f'--window-position={OFF[0]},{OFF[1]}', f'--window-size={SIZE[0]},{SIZE[1]}'] + SWITCHES
               + ['https://flow.google.com/'])
    t0 = time.time()
    while time.time() - t0 < wait:
        if up(): ensure_reaper(); return True
        time.sleep(0.5)
    sys.exit('flowchrome: Chrome did not open its debugging port')


def stop():
    ids = procs()
    for i in ids:
        if os.name == 'nt': subprocess.run(['taskkill', '/PID', str(i), '/F'], capture_output=True)
        else:
            import signal
            try: os.kill(i, signal.SIGTERM)
            except ProcessLookupError: pass
    print(f'stopped ({len(ids)} processes)' if ids else 'not running')


def close_when_idle(wait_s):
    """Owner, Nov 15 2026: once the Flow work is done, close this window. flowgen starts this (detached) after every job
    releases the Flow lock. After wait_s it takes the same lock itself, so no job can start mid-close: a job that holds it
    means more work, and that job's own unlock schedules the next check. Only this profile's processes are ever closed."""
    time.sleep(max(0, wait_s))
    if not up() and not procs(): return 'not running'
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import flowguard as FG
    L = FG.guard_lock_path()
    try: os.makedirs(os.path.dirname(L), exist_ok=True); os.mkdir(L)
    except FileExistsError: return 'busy: a Flow job holds the lock'
    try:
        with open(os.path.join(L, 'pid'), 'w') as f: f.write(f'{os.getpid()} {time.time():.0f}')
        stop(); return 'closed'
    finally: shutil.rmtree(L, ignore_errors=True)


def harness(script):
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import flowgen
    env = {**os.environ, 'BU_CDP_URL': CDP, 'BU_NAME': 'flowbg', 'PYTHONUTF8': '1', 'BH_UPDATE_CHECK': '0'}
    r = subprocess.run([flowgen.harness()], input=script.encode(), capture_output=True, env=env, timeout=90)
    return r.stdout.decode('utf-8', 'replace').strip(), r.stderr.decode('utf-8', 'replace').strip()


def move(pos):
    out, err = harness(f'w=cdp("Browser.getWindowForTarget", targetId=current_tab()["targetId"]); '
                       f'cdp("Browser.setWindowBounds", windowId=w["windowId"], bounds={{"windowState":"normal"}}); '
                       f'cdp("Browser.setWindowBounds", windowId=w["windowId"], bounds={{"left":{pos[0]},"top":{pos[1]},"width":{SIZE[0]},"height":{SIZE[1]}}}); print("ok")')
    print(out or err[-300:])


def profile_emails():
    """Signed-in Google account email(s) recorded in the Flow browser profile's Preferences (read-only; [] if unreadable)."""
    try:
        pr = json.load(open(os.path.join(PROFILE, 'Default', 'Preferences'), encoding='utf-8'))
        if not isinstance(pr, dict): return []
        return [str(a['email']).strip() for a in (pr.get('account_info') or []) if isinstance(a, dict) and a.get('email')]
    except (OSError, ValueError, TypeError):
        return []


def profile_report():
    """What the Flow profile carries (read-only): extensions installed (all disabled at launch since Nov 7 2026) and the Chrome
    account sign-in (sync is disabled at launch). Lines for `status` and `ad.py doctor`; never raises."""
    lines = []
    try:
        sp = json.load(open(os.path.join(PROFILE, 'Default', 'Secure Preferences'), encoding='utf-8'))
        ext = [(v.get('manifest') or {}).get('name') or k for k, v in (sp.get('extensions', {}).get('settings', {}) or {}).items()
               if v.get('location') not in (5, 10) and (v.get('manifest') or {}).get('name')]
        off = '--disable-extensions' in SWITCHES
        lines.append(f'extensions in the profile: {len(ext)}' + (' (all off at launch)' if off else ' (RUNNING: remove them, see docs/FLOW.md)')
                     + (': ' + ', '.join(sorted(ext)[:6]) + (', ...' if len(ext) > 6 else '') if ext else ''))
    except (OSError, ValueError): lines.append('extensions in the profile: unknown (no Secure Preferences)')
    try:
        pr = json.load(open(os.path.join(PROFILE, 'Default', 'Preferences'), encoding='utf-8'))
        if not isinstance(pr, dict): raise ValueError('Preferences is not a JSON object')
        acc = [str(a['email']).strip() for a in (pr.get('account_info') or []) if isinstance(a, dict) and a.get('email')]
        lines.append(('Chrome account: ' + ', '.join(acc) if acc else 'Chrome account: none') + (' (sync off at launch)' if '--disable-sync' in SWITCHES else ' (sync ON)'))
    except (OSError, ValueError, TypeError): lines.append('Chrome account: unknown')
    return lines


def status():
    for ln in profile_report(): print(ln)
    if not up(): print('not running' + (' (open without remote debugging: the sign-in window?)' if procs() else '')); return False
    out, err = harness('tabs=[t for t in list_tabs() if "flow.google.com" in t["url"]]\n'
                       'switch_tab(tabs[0]["targetId"]) if tabs else new_tab("https://flow.google.com/")\n'
                       'wait_for_load(); import time; time.sleep(3)\n'
                       't=js("document.body.innerText") or ""; ax=str(cdp("Accessibility.getFullAXTree"))\n'
                       'print("signed in" if ("New project" in t or "Account details" in ax or "Google Account:" in ax) and "Sign in" not in t[:400] else "NOT signed in", page_info()["url"])')
    print('running on port', PORT, '|', out or err[-300:]); return 'signed in' in out


def main():
    cmd = (sys.argv[1:] or ['status'])[0]
    if cmd == 'signin':
        if up(): sys.exit('flowchrome: running in background mode: run  python tools/flowchrome.py stop  first')
        wait_close = '--wait' in sys.argv[2:]
        signin_args = [f'--window-position={ON[0]},{ON[1]}', f'--window-size={SIZE[0]},{SIZE[1]}', '--no-first-run', '--no-default-browser-check', '--disable-extensions', '--disable-sync',
                       'https://accounts.google.com/ServiceLogin?continue=https://flow.google.com/']
        if wait_close:
            os.makedirs(PROFILE, exist_ok=True)
            p = subprocess.Popen([chrome(), f'--user-data-dir={PROFILE}'] + signin_args)
            print('A separate Chrome window opened. Sign in to Google there, wait for flow.google.com to load, then close that window.', flush=True)
            p.wait()
            while procs():
                time.sleep(1)
            print('Sign-in window closed.', flush=True)
        else:
            launch(signin_args)
            print('A separate Chrome window opened. Sign in to Google there, open flow.google.com once, then close that window.')
    elif cmd == 'start': start(); print(f'running off-screen on port {PORT}')
    elif cmd == 'stop': stop()
    elif cmd == 'status': status()
    elif cmd in ('show', 'hide') and is_headless():
        key = 'win_headless' if os.name == 'nt' else 'mac_headless'
        print(f'flowchrome: headless mode is enabled (no window). To watch a job: stop it, then run with ADSTUDIO_FLOW_HEADLESS=0 (or set "{key}": false in config.json).')
    elif cmd == 'show': start(); move(ON)
    elif cmd == 'hide': start(); move(OFF)
    elif cmd == 'reap': print('flowchrome reap:', reap())
    elif cmd == 'close-idle': print('flowchrome close-idle:', close_when_idle(float(sys.argv[2]) if len(sys.argv) > 2 else 60))
    else: print(__doc__)


if __name__ == '__main__':
    main()
