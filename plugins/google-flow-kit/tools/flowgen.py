"""Generations on Google Flow (flow.google.com) through the user's signed-in Chrome, driven by browser-harness
(browser-use). Called by the job scripts Ad Studio writes (via `apigen.py flow ...`), never on its own.

  python flowgen.py <kind> <out_file> [options]
  python flowgen.py images <jobs.json> [--dry-run]   several stills at once (below)
  python flowgen.py videos <jobs.json> [--dry-run]   several Omni takes at once (flow.parallel_video; see videos())
  python flowgen.py omni-scan [--force]              reads Flow's model menu and cost labels, no prompt, no generate (docs/OMNI.md)
  python flowgen.py credits    Flow's balances now: the plan's Google Flow credits (+ reset date) and the backup AI credits
                               Flow spends once those run out; kept in .flow_credits/flow_credits.json(l)
    kind      image  Nano Banana Pro still (0 Flow credits on the PRO plan), downloaded at --resolution 1K (Flow's
                     original size, the default since Oct 5 2026) or 2K (Flow's upscale, ~16 s more)
              omni   Gemini Omni Flash clip (the model: flowguard.guard_omni_model, 1.2 once Flow offers it): first --image = start frame (Frames mode); with --ingredients the
                     images are references instead (Ingredients mode). 4/6/8/10 s, 720p: 7/10/12/15 Flow credits
    options   --prompt-file F  --image F (repeatable, in order)  --end-image F  --ingredients
              --duration N  --resolution 720p|360p  --aspect 9:16  --timeout S  --dry-run
              --model M  Flow's model menu text for stills (default Nano Banana Pro; e.g. "Nano Banana 2.1")
              --recover  download the pending job's result from the ad's Flow project, generating nothing (a job that
                         generated but failed to download: never pay for it twice). Its <out>.task lists every tile the
                         project had at the submit (since Oct 17 2026): the result is the one tile of its kind that is new
                         since then and no other output of the ad (keys in clips|frames/*.flow.json); none yet or more than
                         one = nothing downloaded, the .task stays. An older .task (no list): the newest tile, by hand only.

images (Oct 17 2026): the stills of a job file ({"parallel": 4, "jobs": [{"out", "prompt_file", "images": [...], "aspect",
  "resolution", "model"}]}, written by ad.py frames as jobs/frames.flow.json) generate side by side in the ad's Flow project:
  every reference is uploaded first, then the prompts are submitted back to back (at most "parallel" generating at once)
  and each new tile is matched to its still by its place in the grid (tools/flow_map.py: Flow adds a submit's tile at the
  top and keeps submit order), checked against its prompt label, and downloaded as soon as it is done. A still that
  depends on another still of the file (one of its images is that still or its _ref.jpg), or one already there, is left
  out. Anything not made here (a surprise on the page stops the submits) is reported, and its own job line makes it one at
  a time. Stills cost 0 credits, so none is recovered: its .task is dropped and the job line makes it again.
  Omni clips (paid) always go one at a time.

One Flow job at a time, machine-wide (one Chrome tab): a lock in tools/flowguard.py's folder, shared by every git worktree since Nov 5
2026 (an `images` batch holds it throughout). Every generation first passes the Flow guard (flowguard.py, docs/FLOW.md "Flow guard"). Each ad project gets its own
Flow project, remembered in jobs/flow_project.json (the job scripts run from the project folder). Uploads are
named <stem>_<hash>.<ext>, so an unchanged reference is reused instead of uploaded again, and a redone frame is
uploaded fresh. Needs: Chrome with remote debugging allowed (chrome://inspect/#remote-debugging) and browser-harness
on PATH or in ~/.local/bin. Chrome freezes background tabs: Flow comes to the front while a job runs."""
try:  # owner, Nov 11 2026: no console windows from background runs (tools/nowindow.py)
    import os as _nw_os, sys as _nw_sys
    _nw_sys.path.insert(1, _nw_os.path.dirname(_nw_os.path.abspath(__file__)))
    import nowindow  # noqa: F401  (patches subprocess.Popen: CREATE_NO_WINDOW on every child)
except Exception:
    pass
import glob, hashlib, json, os, re, shutil, subprocess, sys, tempfile, time
from contextlib import nullcontext

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
if HERE not in sys.path: sys.path.insert(0, HERE)
import flowguard as FG
class _LocalLedger:
    @staticmethod
    def append(row):
        try:
            with open('spend.jsonl', 'a', encoding='utf-8') as f:
                f.write(json.dumps(row, ensure_ascii=False) + '\n')
        except OSError:
            pass
    @staticmethod
    def flow_fields(kind='new'):
        return {'flow_source': kind}
JL = _LocalLedger
MODELS = {'image': 'Nano Banana 3', 'omni': FG.guard_omni_prefs()[0][-1]}
OMNI_CREDITS = {4: 7, 6: 10, 8: 12, 10: 15}  # 720p, read from Flow's cost label Oct 5 2026


def die(msg): sys.exit(f'flowgen: {msg}')


def harness():
    cands = [
        os.path.expanduser('~/.local/bin/browser-harness.exe'),
        os.path.expanduser('~/.local/bin/browser-harness'),
        os.path.join(os.environ.get('APPDATA', ''), 'uv', 'tools', 'browser-use', 'Scripts', 'browser-harness.exe'),
        os.path.join(os.environ.get('LOCALAPPDATA', ''), 'uv', 'tools', 'browser-use', 'Scripts', 'browser-harness.exe'),
    ]
    exe = shutil.which('browser-harness') or next((p for p in cands if p and os.path.exists(p)), None)
    return exe or die('browser-harness not found: run uv tool install --python 3.12 browser-use')


def lock_path(): return FG.guard_lock_path()  # outside any checkout: every worktree drives the same Flow Chrome (Nov 5 2026: each had its own lock)


def lock(timeout_s):
    L = lock_path(); os.makedirs(os.path.dirname(L), exist_ok=True); t0 = time.time()
    try:
        pass
    except Exception: pass
    while True:
        try: os.mkdir(L); open(os.path.join(L, 'pid'), 'w').write(f'{os.getpid()} {time.time():.0f}'); FG.guard_beat('job'); return
        except FileExistsError:
            try: age = time.time() - os.path.getmtime(L)
            except OSError: continue
            if age > 1800 or not _alive(L): shutil.rmtree(L, ignore_errors=True); continue  # a crashed or killed job's lock (a killed job's lock stalled the next one, Oct 7 2026)
            if time.time() - t0 > timeout_s: die('another Flow job held the lock too long')
            time.sleep(1)


def unlock(): FG.guard_beat('idle'); shutil.rmtree(lock_path(), ignore_errors=True); schedule_close()


def schedule_close():
    """Owner, Nov 15 2026: when the Flow work is done, close the Flow window. Every job's unlock starts a detached
    `flowchrome.py close-idle <s>`: after config flow.close_when_idle_s (default 60; 0 = keep it open) it closes the
    background Flow browser unless a job has taken the lock again (a job script's next clip, another ad). Background mode
    only (flow.browser "background"): the owner's own Chrome is never closed. Not in test / dry runs."""
    if not background() or os.environ.get('ADSTUDIO_DRY_EXTERNAL') == '1' or os.environ.get('ADSTUDIO_FLOW_KEEP_OPEN') == '1': return
    try: s = float((json.load(open(os.path.join(ROOT, 'config.json'), encoding='utf-8')).get('flow') or {}).get('close_when_idle_s', 60))
    except Exception: s = 60
    if s <= 0: return
    kw = {'start_new_session': True} if os.name != 'nt' else {'creationflags': 0x00000008 | 0x00000200 | 0x08000000}  # detached + no console window
    try: subprocess.Popen([sys.executable, os.path.join(HERE, 'flowchrome.py'), 'close-idle', str(int(s))], stdin=subprocess.DEVNULL,
                          stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, close_fds=True, **kw)
    except OSError: pass


def guard_check(uploads=False):
    """Before a job takes the lock: the Flow guard says no (a pause, a rolling cap; for a job that uploads, the "Rights to use this
    image" hold) = this job stops here, nothing submitted. The batch runner waits it out; a job with a kie route moves there on the
    next write (adkit/flowqueue.py)."""
    b = FG.guard_blocked(uploads=uploads)
    if b: die(b['why'] + ' (nothing submitted; python tools/flowguard.py status)')


def flag_alert(notify=None):
    """One phone alert for the second flag in 24 h (the long pause), once per pause. Never raises."""
    try:
        p = FG.guard_pause_state()
        if not p or p.get('cls') != 'flag' or FG.guard_counts()['flags_day'] < 2: return
        mark = os.path.join(FG.guard_home(), 'alerted.json')
        try:
            if json.load(open(mark, encoding='utf-8')) == p['until']: return
        except (OSError, ValueError): pass
        json.dump(p['until'], open(mark, 'w', encoding='utf-8'))
        if notify is None:
            notify = lambda m: print(m, file=sys.stderr)
        notify(f"Flow flagged unusual activity twice in 24 h: Flow paused until {time.strftime('%H:%M', time.localtime(float(p['until'])))}, jobs with a kie route move there")
    except Exception as e: print(f'flowgen: flag alert skipped ({type(e).__name__})', file=sys.stderr)


def _sha(text): return hashlib.sha1(' '.join((text or '').split()).encode('utf-8')).hexdigest()


def note_refused(out, prompt_file, why):
    """Flow refused this prompt on policy: remember it, so the job line never sends the same words again."""
    try:
        with open(out + '.flow_refused', 'w', encoding='utf-8') as f: json.dump({'prompt': _sha(open(prompt_file, encoding='utf-8').read()), 'why': str(why)[:300]}, f)
    except OSError: pass


def refused_before(out, prompt_file):
    """Flow's refusal when this exact prompt was refused for this output, else None (a rewritten prompt clears the mark)."""
    m = out + '.flow_refused'
    try:
        with open(m, encoding='utf-8') as f: d = json.load(f)
        if d.get('prompt') == _sha(open(prompt_file, encoding='utf-8').read()): return d.get('why') or 'refused'
    except (OSError, ValueError): return None
    try: os.remove(m)
    except OSError: pass
    return None


def after_failure(out, prompt_file, why):
    """A generation Flow itself failed (the driver has logged it): a refused prompt is remembered, the phone hears of a second flag,
    and the clip's .task goes (a failed tile charges nothing and brings no file: there is nothing to recover). Returns the class."""
    cls = FG.guard_classify(why)
    if cls == 'refused' and prompt_file: note_refused(out, prompt_file, why)
    if cls == 'flag': flag_alert()
    if cls in ('refused', 'flag', 'limit') and os.path.exists(out + '.task'): os.remove(out + '.task')
    return cls


def _alive(lock_dir):
    """Is the process that took the lock still running? (No pid file yet = just created: treat as alive.)"""
    try: pid = int(open(os.path.join(lock_dir, 'pid')).read().split()[0])
    except (OSError, ValueError, IndexError): return time.time() - os.path.getmtime(lock_dir) < 30
    if os.name == 'nt':
        out = subprocess.run(['tasklist', '/FI', f'PID eq {pid}', '/NH'], capture_output=True, text=True).stdout
        return str(pid) in out
    try: os.kill(pid, 0); return True
    except OSError: return False


def staged(path, tmp):
    """Copy to <stem>_<hash8><ext>: Flow lists assets by file name, so the hash tells a redone frame from the old one."""
    h = hashlib.sha1(open(path, 'rb').read()).hexdigest()[:8]
    stem, ext = os.path.splitext(os.path.basename(path))
    dst = os.path.join(tmp, f'{stem}_{h}{ext}'); shutil.copy(path, dst); return dst


class pinned:
    """Windows: keep Chrome's Flow window on top WITHOUT focus while a job runs. A minimized or fully covered Chrome
    window reports the page hidden and stops painting, and then simulated clicks wait forever (Oct 5 2026). Restored
    afterwards: topmost off, minimized again if it was. Other systems: nothing to do."""
    def __enter__(self):
        self.h = None
        if os.name != 'nt': return self
        import ctypes; from ctypes import wintypes
        u = ctypes.windll.user32; found = []
        @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
        def cb(h, _):
            n = u.GetWindowTextLengthW(h)
            if n:
                b = ctypes.create_unicode_buffer(n + 1); u.GetWindowTextW(h, b, n + 1)
                if 'Google Chrome' in b.value and ('Google Flow' in b.value or '🐴' in b.value): found.append(h)
            return True
        u.EnumWindows(cb, 0)
        u.SetWindowPos.argtypes = [wintypes.HWND, wintypes.HWND, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_uint]  # 64-bit: HWND_TOPMOST (-1) must go in as a pointer
        u.SetWindowPos.restype = wintypes.BOOL
        if not found: return self
        self.wt = wintypes
        self.u, self.h = u, found[0]
        class WP(ctypes.Structure):
            _fields_ = [('length', ctypes.c_uint), ('flags', ctypes.c_uint), ('showCmd', ctypes.c_uint), ('ptMin', wintypes.POINT),
                        ('ptMax', wintypes.POINT), ('rc', wintypes.RECT)]
        wp = WP(); wp.length = ctypes.sizeof(WP); u.GetWindowPlacement(self.h, ctypes.byref(wp))
        r = wintypes.RECT(); u.GetWindowRect(self.h, ctypes.byref(r))
        # minimized shows as IsIconic, showCmd 2, or a window parked far off-screen (seen Oct 5: -16000,-16000, 157x25)
        self.was_min = bool(u.IsIconic(self.h)) or wp.showCmd == 2 or r.right < 0 or r.bottom < 0
        if self.was_min: u.ShowWindow(self.h, 9 if (r.right - r.left) < 300 else 4); time.sleep(0.8)  # SW_RESTORE | SW_SHOWNOACTIVATE
        u.SetWindowPos(self.h, wintypes.HWND(-1), 0, 0, 0, 0, 0x0001 | 0x0002 | 0x0010)  # HWND_TOPMOST, NOSIZE|NOMOVE|NOACTIVATE
        return self
    def __exit__(self, *exc):
        if self.h:
            self.u.SetWindowPos(self.h, self.wt.HWND(-2), 0, 0, 0, 0, 0x0001 | 0x0002 | 0x0010)  # HWND_NOTOPMOST
            if self.was_min: self.u.ShowWindow(self.h, 7)  # SW_SHOWMINNOACTIVE


def background():
    """True when jobs run in the separate off-screen Flow Chrome (tools/flowchrome.py): config flow.browser =
    "background", or FLOW_BROWSER=background / main to override for one run."""
    v = os.environ.get('FLOW_BROWSER')
    if not v:
        try: v = json.load(open(os.path.join(ROOT, 'config.json'), encoding='utf-8')).get('flow', {}).get('browser', 'main')
        except Exception: v = 'main'
    return v == 'background'


def driver_code():
    """The code browser-harness runs: tools/flow_map.py + tools/flowguard.py (less its command line) + tools/flow_bh.py."""
    guard = open(os.path.join(HERE, 'flowguard.py'), encoding='utf-8').read().split('def _guard_main')[0]
    return '\n'.join((open(os.path.join(HERE, 'flow_map.py'), encoding='utf-8').read(), guard, open(os.path.join(HERE, 'flow_bh.py'), encoding='utf-8').read()))


def front_tab():
    """Flow as the active tab, so pinned() finds its window by title. The off-screen Chrome needs no pin, and the job opens its own tab (one browser-harness start less per job)."""
    if not background(): run_bh('fx_flow_tab(); cdp("Target.activateTarget", targetId=current_tab()["targetId"]); print("FLOWJOB {}")', 120)


def run_bh_raw(script, timeout_s, name='flowbg'):
    """(returncode, stdout, stderr) of the driver (driver_code() + script); returncode None = timed
    out (stdout then holds what it printed until then)."""
    code = driver_code() + '\n' + script
    try: human = ((json.load(open(os.path.join(ROOT, 'config.json'), encoding='utf-8')).get('flow') or {}).get('human') or {})
    except Exception: human = {}
    env = {**os.environ, 'PYTHONUTF8': '1', 'BH_UPDATE_CHECK': '0', 'ADSTUDIO_FLOW_GUARD': json.dumps(FG.guard_settings()), 'ADSTUDIO_FLOW_HUMAN': json.dumps(human), 'ADSTUDIO_FLOW_HOME': FG.guard_home(), 'ADSTUDIO_FLOW_AD': os.path.basename(os.getcwd())}
    if background():  # the separate off-screen Chrome: its own daemon, private port, no "Allow" prompt, never on screen
        sys.path.insert(0, HERE); import flowchrome; flowchrome.start()
        env.update(BU_CDP_URL=flowchrome.CDP, BU_NAME=name)
    elif name != 'flowbg': env['BU_NAME'] = name  # a second client (tools/flowwatch.py's look at the tab) never shares the job's
    dec = lambda b: b if isinstance(b, str) else (b or b'').decode('utf-8', 'replace')
    try: r = subprocess.run([harness()], input=code.encode('utf-8'), capture_output=True, timeout=timeout_s, env=env)
    except subprocess.TimeoutExpired as e: return None, dec(e.stdout), dec(e.stderr)
    return r.returncode, dec(r.stdout), dec(r.stderr)


def bh_error(out, err):
    tail = (err.strip().splitlines() or out.strip().splitlines() or ['no output'])[-1]
    if 'Allow remote debugging' in err + out: tail = 'Chrome is asking "Allow remote debugging?": click Allow in Chrome, then run the job again'
    if background() and re.search(r'(?i)sign.?in|accounts\.google', err + out): tail += ' (background Flow Chrome: is it signed in?  python tools/flowchrome.py status / signin)'
    return tail[:400]


def note_batch_stop(summary, rc, out, err):
    """A batch's driver stop (fx_batch's "stopped", or the driver dying) goes in the guard ledger once, as run_bh does for a single
    job, so tools/flowwatch.py and the "Rights to use this image" hold see it at the first failure. Flow's own failures (a flag, a
    limit, a refused prompt, a failed tile) are logged by the driver where they happen."""
    why = summary.get('stopped') or (f'browser-harness timed out (batch)' if rc is None else bh_error(out, err) if rc else None)
    if why and 'did not start (' not in why and 'Flow guard' not in why and 'generation failed' not in why and FG.guard_classify(why) in ('failed', 'consent'): FG.guard_note_error(why)


def own_verdict(summary, n):
    """True when the batch summary's reason for take n is Flow's verdict on that take itself ("Flow failed it", "did not start"), not
    the batch's stop or a take collected late: only then may after_failure mark its prompt refused or drop its .task (Fable, Nov 27 2026)."""
    return str((summary.get('failed') or {}).get(str(n)) or '').startswith(('Flow failed it', 'did not start'))


def task_submitted(o):
    """True when o's .task records a submit click (fx_batch writes "submitting", then "before"): that take is paid and generating, so a
    stop reason never makes it safe to drop the .task (Fable, Nov 27 2026). An unreadable .task counts as submitted (keep it)."""
    try: t = json.load(open(o + '.task', encoding='utf-8'))
    except FileNotFoundError: return False
    except Exception: return True
    return isinstance(t, dict) and ('before' in t or t.get('state') == 'submitting' or 'url' in t)


def held_by_consent(jobs, has_upload):
    """The jobs that upload while the "Rights to use this image" hold is on: printed and dropped (their own job lines say so too)."""
    c = FG.guard_settings()['enabled'] and FG.guard_consent_state()
    if not c: return jobs
    for j in jobs:
        if has_upload(j): print(f"held {j['out']} (Flow asks to agree to 'Rights to use this image' before uploads: the owner's call; python tools/flowguard.py status)")
    return [j for j in jobs if not has_upload(j)]


def run_bh(script, timeout_s):
    rc, out, err = run_bh_raw(script, timeout_s)
    if rc is None: FG.guard_note_error(f'browser-harness timed out after {timeout_s}s'); die(f'browser-harness timed out after {timeout_s}s')
    line = next((l for l in reversed(out.splitlines()) if l.startswith('FLOWJOB ')), None)
    if rc or not line:
        why = bh_error(out, err)
        if 'generation failed' not in why and 'Flow guard' not in why: FG.guard_note_error(why)  # those two are logged where they happen
        die(why)
    return json.loads(line[8:])


def key_id(k):
    """One spelling per tile key: an image's flow-content URL (keys written before Oct 17 2026) -> its media id, which is
    how fx_media keys image tiles now. Video keys stay as they are, less a size suffix: the same clip is ".../asb/<token>" as
    its thumbnail and ".../asb/<token>=mm,22,15" as a <video> (Oct 31 2026: that difference made a recover "ambiguous")."""
    m = re.match(r'https://flow-content\.google/image/([0-9a-f-]{36})$', k or '')
    if m: return m.group(1)
    a = re.match(r'(https://flow\.google\.com/asb/[^=?]+)=', k or '')
    return a.group(1) if a else k


def known_keys():
    """Flow tile keys of the outputs this ad already has (each <file>.flow.json records its tile since Oct 17 2026). Run
    from the project folder, like the job scripts."""
    keys = set()
    for f in [g for d in ('clips', 'frames') for sub in ('', '_rejected') for g in glob.glob(os.path.join(d, sub, '*.flow.json'))]:
        try: k = json.load(open(f, encoding='utf-8')).get('key')
        except (OSError, ValueError, AttributeError): k = None
        if k: keys.add(key_id(k))
    return keys


def pick_recover(media, before, known, want):
    """The tile of a pending job: of every tile in the ad's Flow project ({key: kind}), the one of the wanted kind that was
    not there at the submit and is no other output of this ad. (key, None), or (None, why nothing can be picked)."""
    before = {key_id(k) for k in before}; known = {key_id(k) for k in known}
    new = sorted(k for k, kind in media.items() if kind == want and key_id(k) not in before and key_id(k) not in known)
    if want == 'video' and new:  # Flow re-links some clips after a page reload (Oct 31 2026): a "new" key is only ours if there IS one more clip
        was = sum(1 for k in before if k.startswith('https://flow.google.com/asb/') or k.startswith('https://flow-content.google/video/'))
        if sum(1 for kind in media.values() if kind == 'video') <= was:
            return None, 'no more clips in the Flow project than at the submit: the "new" link is an old clip Flow re-linked (this job made nothing, or it failed)'
    if len(new) == 1: return new[0], None
    if not new: return None, 'nothing new in the Flow project since the submit yet (still generating, or Flow failed it)'
    return None, f'{len(new)} new {want}s in the Flow project since the submit: cannot tell which is this clip (ambiguous)'


def stem_of(p):
    """A path without extension and without the _ref suffix ad.py's refjpg adds: frames/s1_ref.jpg -> frames/s1."""
    s = os.path.splitext(os.path.normcase(os.path.abspath(p)))[0]
    return s[:-4] if s.endswith('_ref') else s


def batch_plan(jobs):
    """(batch, left, skip): the stills that can generate side by side; those that wait for another still of the file (one of
    their images is that still, or its _ref.jpg copy) and so go one by one on their own job lines; those already there."""
    outs = {stem_of(j['out']) for j in jobs}
    batch, left, skip = [], [], []
    for j in jobs:
        if os.path.exists(j['out']): skip.append(j)
        elif any(stem_of(p) in outs for p in j.get('images') or []): left.append(j)
        else: batch.append(j)
    return batch, left, skip


def images(jobfile, dry=False):
    """flowgen.py images <jobs.json>: see the module docstring. Prints one `ok <out>` line per still made here."""
    spec = json.load(open(jobfile, encoding='utf-8'))
    jobs, left, skip = batch_plan(spec.get('jobs') or [])
    for j in skip: print(f"skip {j['out']} (already there)")
    for j in left: print(f"wait {j['out']} (needs another still of this batch: its own job line makes it after the batch)")
    if not dry:
        held = [j for j in jobs if refused_before(j['out'], j['prompt_file'])]
        for j in held: print(f"held {j['out']} (Flow refused this exact prompt: its job line says so until the prompt changes)")
        jobs = [j for j in jobs if j not in held]
        jobs = held_by_consent(jobs, lambda j: bool(j.get('images')))
    K = int(spec.get('parallel', 4))
    if dry or len(jobs) < 2 or K < 2:
        if dry: print(json.dumps({'parallel': K, 'batch': [j['out'] for j in jobs], 'one_by_one': [j['out'] for j in left], 'already_there': [j['out'] for j in skip], 'flow_credits': 0}, indent=1))
        elif jobs: print(f"batch: {len(jobs)} still{'s' * (len(jobs) != 1)} to make: the job lines make {'it' if len(jobs) == 1 else 'them'} one by one")
        return
    for j in jobs:
        for p in j.get('images') or []:
            if not os.path.exists(p): die(f'missing input {p}')
    timeout = int(spec.get('timeout', 600))
    proj_file = os.path.join('jobs', 'flow_project.json')
    proj = json.load(open(proj_file)) if os.path.exists(proj_file) else {}
    guard_check(uploads=any(j.get('images') for j in jobs)); lock(timeout + 120 * len(jobs))
    jobs = held_by_consent(jobs, lambda j: bool(j.get('images')))  # again under the lock: a hold set while this batch queued on it
    if not jobs: unlock(); return
    tmp = tempfile.mkdtemp(prefix='flowgen_')
    try:
        res_default = json.load(open(os.path.join(ROOT, 'config.json'), encoding='utf-8'))['defaults'].get('image_res', '1k')
        drv = []
        for n, j in enumerate(jobs):
            prompt = open(j['prompt_file'], encoding='utf-8').read().strip()
            res_ = (j.get('resolution') or res_default).upper()
            drv.append({'out': j['out'], 'prompt': prompt, 'model': j.get('model') or MODELS['image'], 'aspect': j.get('aspect', '9:16'),
                        'refs': [os.path.abspath(staged(p, tmp)) for p in j.get('images') or []],
                        'prefer': ['2K', '1K'] if res_.startswith(('2', '4')) else ['1K', '2K'],
                        'dl_dir': os.path.join(tmp, f'dl{n}'), 'task_file': os.path.abspath(j['out'] + '.task')})
        b = {'project_url': proj.get('url'), 'project_name': 'Flow Kit - ' + os.path.basename(os.getcwd()), 'parallel': K, 'timeout': timeout, 'jobs': drv}
        print(f"batch: {len(jobs)} stills on Google Flow, up to {K} generating at once (0 credits)", flush=True)
        front_tab()
        with (nullcontext() if background() else pinned()):
            rc, out, err = run_bh_raw(f'print("FLOWJOB " + json.dumps(fx_batch(json.loads({json.dumps(json.dumps(b))}))))', timeout + 150 * len(jobs))
        done = {}
        for l in out.splitlines():  # every still downloaded before anything went wrong is kept
            if l.startswith('FLOWDONE '):
                try: d = json.loads(l[9:]); done[int(d['i'])] = d
                except (ValueError, KeyError, TypeError): pass
        line = next((l for l in reversed(out.splitlines()) if l.startswith('FLOWJOB ')), None)
        summary = json.loads(line[8:]) if line else {}
        note_batch_stop(summary, rc, out, err)
        url = summary.get('project_url') or next((d.get('project_url') for d in done.values() if d.get('project_url')), None)
        if url and url != proj.get('url'):
            os.makedirs('jobs', exist_ok=True); json.dump({'url': url}, open(proj_file, 'w'))
        for n, j in enumerate(drv):
            o = j['out']; d = done.get(n)
            if d and d.get('file') and os.path.exists(d['file']):
                os.makedirs(os.path.dirname(os.path.abspath(o)), exist_ok=True)
                if o.lower().endswith('.png') and not d['file'].lower().endswith('.png'):
                    from PIL import Image
                    Image.open(d['file']).convert('RGB').save(o)
                else: shutil.move(d['file'], o)
                open(o + '.flow.json', 'w').write(json.dumps({'kind': 'image', 'key': d.get('key'), 'option': d.get('option'), 'cost_label': '0 credits', 'secs': d.get('secs'),
                                                              'batch': len(jobs), 'flow_credits_spent': 0, 'balance_after': None, 'project': url}))
                JL.append({'t': time.strftime('%Y-%m-%dT%H:%M:%S'), 'step': 'flow_image', 'file': o, 'flow_credits': 0, 'flow_credits_quoted': 0, 'basis': 'quote', 'batch': len(jobs), **JL.flow_fields()})
                if os.path.exists(o + '.task'): os.remove(o + '.task')
                LANDED.append(o)
                print(f"ok {o}  ({d.get('option')}, {d.get('secs')}s in Flow, batch of {len(jobs)}, 0 credits)", flush=True)
            else:
                if os.path.exists(o + '.task'): os.remove(o + '.task')  # a still costs 0 credits: its own job line simply makes it again
                why = (summary.get('failed') or {}).get(str(n)) or summary.get('stopped') or ('the driver stopped: ' + bh_error(out, err) if rc else 'not submitted')
                if own_verdict(summary, n): after_failure(o, jobs[n]['prompt_file'], why)  # never a refusal mark from another still's stop
                print(f"left {o} ({why}): its own job line makes it", flush=True)
        if summary.get('stopped') and FG.guard_classify(summary['stopped']) == 'flag': flag_alert()  # once per pause
        print(f"batch: {len(done)} of {len(jobs)} made in {summary.get('secs', '?')}s" + (f"; stopped: {summary['stopped']}" if summary.get('stopped') else ''), flush=True)
    finally:
        unlock(); shutil.rmtree(tmp, ignore_errors=True)


def reroll_held(out):
    """tools/rerolls.py backstop (Nov 21 2026) for a take in a Flow batch: the stop rule or a re-run with no reason. The text, or None.
    A spend guard fails closed."""
    try:
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import rerolls
        return rerolls.backstop(os.getcwd(), out)
    except ModuleNotFoundError:
        return None
    except Exception as e: return f'REROLL REFUSED: the re-roll check could not run ({str(e)[:100]})'


def videos(jobfile, dry=False):
    """flowgen.py videos <jobs.json>: several Omni 1.1 Flash takes side by side in the ad's Flow project (owner, Nov 4 2026:
    "try doing multiple clips at once, start with 2, if that goes well up the number"; config flow.parallel_video).
    jobs.json: {"parallel": 2, "timeout": s per clip, "jobs": [{"out", "prompt_file", "image" (start frame), "duration",
    "aspect", "resolution"}]}. A clip that is there, or has a .task (submitted earlier: recover it), is skipped. Each landed
    clip is logged like a single job (spend.jsonl, <out>.flow.json); a clip Flow refused (refunded) or that never started
    drops its .task (its own job line makes it); one submitted and not brought back keeps its .task (never paid twice)."""
    spec = json.load(open(jobfile, encoding='utf-8')); K = FG.guard_ramp_k(int(spec.get('parallel', 2))); jobs = []  # the climb: docs/FLOW.md "Flow guard"
    for j in spec.get('jobs') or []:
        if os.path.exists(j['out']): print(f"skip {j['out']} (already there)")
        elif os.path.exists(j['out'] + '.task'): print(f"held {j['out']} (a submitted job is pending: its own job line recovers it)")
        elif not dry and refused_before(j['out'], j['prompt_file']): print(f"held {j['out']} (Flow refused this exact prompt: its job line says so until the prompt changes)")
        else:
            held = None if dry else reroll_held(j['out'])  # once per clip (round 4 review: it was called twice)
            if held: print(f"held {j['out']} ({held}; its own job line refuses it too)")
            else: jobs.append(j)
    if not dry: jobs = held_by_consent(jobs, lambda j: True)  # every take uploads its start frame
    if dry or len(jobs) < 2 or K < 2:
        if dry: print(json.dumps({'parallel': K, 'batch': [j['out'] for j in jobs]}, indent=1))
        elif jobs: print(f"batch: {len(jobs)} clip{'s' * (len(jobs) != 1)} to make: the job lines make {'it' if len(jobs) == 1 else 'them'} one by one")
        return
    for j in jobs:
        if not os.path.exists(j['image']): die(f"missing input {j['image']}")
    timeout = int(spec.get('timeout', 1500)); proj_file = os.path.join('jobs', 'flow_project.json')
    proj = json.load(open(proj_file)) if os.path.exists(proj_file) else {}
    guard_check(uploads=True); lock(timeout + 240 * len(jobs))
    c = FG.guard_blocked(uploads=True)  # again under the lock (one read): a hold set while this batch queued on it
    if c: unlock(); die(c['why'] + ' (nothing submitted; python tools/flowguard.py status)')
    tmp = tempfile.mkdtemp(prefix='flowgen_')
    try:
        pick_omni()
        drv, secs = [], []
        for n, j in enumerate(jobs):
            sc = int(float(j.get('duration', 8))); sc = sc if sc in OMNI_CREDITS else min((x for x in OMNI_CREDITS if x >= sc), default=10); secs.append(sc)
            drv.append({'out': j['out'], 'kind': 'video', 'model': MODELS['omni'], 'prompt': open(j['prompt_file'], encoding='utf-8').read().strip(),
                        'aspect': j.get('aspect', '9:16'), 'duration': sc, 'resolution': j.get('resolution', '720p'),
                        'start': os.path.abspath(staged(j['image'], tmp)), 'dl_dir': os.path.join(tmp, f'dl{n}'), 'task_file': os.path.abspath(j['out'] + '.task')})
        b = {'project_url': proj.get('url'), 'project_name': 'Flow Kit - ' + os.path.basename(os.getcwd()), 'parallel': K, 'timeout': timeout, 'jobs': drv, 'credits': True}
        print(f"batch: {len(jobs)} Omni takes on Google Flow, up to {K} generating at once (~{sum(OMNI_CREDITS[x] for x in secs)} Flow credits)", flush=True)
        front_tab()
        with (nullcontext() if background() else pinned()):
            rc, out, err = run_bh_raw(f'print("FLOWJOB " + json.dumps(fx_batch(json.loads({json.dumps(json.dumps(b))}))))', timeout + 240 * len(jobs))
        done = {}
        for l in out.splitlines():
            if l.startswith('FLOWDONE '):
                try: d = json.loads(l[9:]); done[int(d['i'])] = d
                except (ValueError, KeyError, TypeError): pass
        line = next((l for l in reversed(out.splitlines()) if l.startswith('FLOWJOB ')), None)
        summary = json.loads(line[8:]) if line else {}
        note_batch_stop(summary, rc, out, err)
        url = summary.get('project_url') or next((d.get('project_url') for d in done.values() if d.get('project_url')), None)
        if url and url != proj.get('url'): os.makedirs('jobs', exist_ok=True); json.dump({'url': url}, open(proj_file, 'w'))
        c0, c1 = summary.get('credits_before') or {}, summary.get('credits_after') or {}
        for n, j in enumerate(drv):
            o = j['out']; d = done.get(n)
            if d and d.get('file') and os.path.exists(d['file']):
                os.makedirs(os.path.dirname(os.path.abspath(o)), exist_ok=True); shutil.move(d['file'], o)
                open(o + '.flow.json', 'w').write(json.dumps({'kind': 'omni', 'key': d.get('key'), 'option': d.get('option'), 'secs': d.get('secs'), 'batch': len(jobs),
                                                              'flow_credits_spent': OMNI_CREDITS[secs[n]], 'project': url}))
                JL.append({'t': time.strftime('%Y-%m-%dT%H:%M:%S'), 'step': 'flow_omni', 'file': o, 'flow_credits': OMNI_CREDITS[secs[n]],
                           'flow_credits_quoted': OMNI_CREDITS[secs[n]], 'basis': 'quote', 'batch': len(jobs), **JL.flow_fields()})
                if os.path.exists(o + '.task'): os.remove(o + '.task')
                LANDED.append(o); print(f"ok {o}  ({d.get('option')}, {d.get('secs')}s in Flow, batch of {len(jobs)})", flush=True)
            else:
                why = (summary.get('failed') or {}).get(str(n)) or summary.get('stopped') or ('the driver stopped: ' + bh_error(out, err) if rc else 'not submitted')
                own = own_verdict(summary, n)  # Flow's verdict on this take itself
                paid = os.path.exists(o + '.task') and task_submitted(o)
                if own: after_failure(o, jobs[n]['prompt_file'], why)  # a batch stop (flag, cap, hold, a refusal elsewhere) never judges another take
                safe = own or not os.path.exists(o + '.task') or not paid  # a submitted (paid) take keeps its .task: recover it, never pay twice
                if safe and os.path.exists(o + '.task'): os.remove(o + '.task')  # refused (refunded) or never sent: its own job line makes it
                print(f"left {o} ({why}): {'its own job line makes it' if safe else 'submitted, its .task stays: recover it, never resubmit'}", flush=True)
        if summary.get('stopped') and FG.guard_classify(summary['stopped']) == 'flag': flag_alert()  # once per pause
        a0, a1 = c0.get('ai'), c1.get('ai'); f0, f1 = c0.get('flow'), c1.get('flow')
        if all(isinstance(x, int) for x in (a0, a1, f0, f1)):
            open('spend.jsonl', 'a').write(json.dumps({'t': time.strftime('%Y-%m-%dT%H:%M:%S'), 'step': 'flow_batch_balance', 'flow_credits_measured': (f0 - f1) + (a0 - a1),
                                                       'clips': len(done), 'note': 'measured total of this batch (the per-clip rows are quotes)'}) + '\n')
            record_credits(c1, jobfile)
        print(f"batch: {len(done)} of {len(jobs)} made in {summary.get('secs', '?')}s" + (f"; stopped: {summary['stopped']}" if summary.get('stopped') else ''), flush=True)
        if isinstance(summary.get('secs'), (int, float)) and done and FG.guard_classify(summary.get('stopped') or (bh_error(out, err) if rc else '')) != 'consent':  # a consent stop cut the batch short: it says nothing about the load
            _, line = FG.guard_ramp_note(K, len(jobs), len(done), summary['secs'], ramp_issue(summary, rc, out, err))
            if line:
                print('batch: ' + line, flush=True)
                if 'settled' in line:
                    try:
                        print(line, file=sys.stderr)
                    except Exception: pass
    finally:
        unlock(); shutil.rmtree(tmp, ignore_errors=True)


def ramp_issue(summary, rc, out, err):
    """What went wrong in a clip batch, as far as the climb cares, or None. A refused prompt is about its words, not about the load."""
    if rc:
        e = bh_error(out, err)
        return None if FG.guard_classify(e) in ('refused', 'consent') else e
    if summary.get('stopped') and FG.guard_classify(summary['stopped']) not in ('refused', 'consent'): return summary['stopped']
    return next((w for w in (summary.get('failed') or {}).values() if FG.guard_classify(w) not in ('refused', 'consent')), None)


LANDED = []  # outputs made by this run: uploaded once to the cloud store after the Flow lock is released (C1)


def store_landed():
    """C1 (round 3a, Oct 18 2026): each Flow output goes up to the cloud store once, straight after the job and outside the Flow
    lock (the next Flow job never waits on the upload); a clip's local copy then becomes its small proxy (config
    store.flow_upload / flow_proxy). Flow itself stays here: it needs the owner's signed-in Chrome. Any failure keeps the full
    file on the laptop, and renders upload it as before."""
    if not LANDED: return
    try:
        import cloudstore
        if not cloudstore.on('flow'): return
        for o in dict.fromkeys(LANDED):
            if os.path.exists(o): cloudstore.after_download(o, 'flow')
    except Exception as e: print(f'flowgen: cloud store skipped ({type(e).__name__}: {str(e)[:160]}): the files stay on the laptop', file=sys.stderr)
    finally: LANDED.clear()


CREDITS_FILE = os.path.join(ROOT, 'batches', 'studio', 'money', 'flow_credits.json')  # the newest reading; history: flow_credits.jsonl


def record_credits(c, why):
    """Keep the newest reading of Flow's two balances ({flow, ai, resets}: tools/flow_bh.py parse_credits) for LadStudio's
    Google Flow row (tools/credits.py) and append it to the history. Nothing is kept when the panel showed neither."""
    if not isinstance(c, dict) or (c.get('flow') is None and c.get('ai') is None): return
    row = {'t': time.strftime('%Y-%m-%dT%H:%M:%S'), 'flow': c.get('flow'), 'ai': c.get('ai'), 'resets': c.get('resets'), 'why': why}
    try:
        os.makedirs(os.path.dirname(CREDITS_FILE), exist_ok=True)
        json.dump(row, open(CREDITS_FILE, 'w', encoding='utf-8'))
        open(CREDITS_FILE[:-5] + '.jsonl', 'a', encoding='utf-8').write(json.dumps(row) + '\n')
    except OSError: pass


def omni_scan(force=False):
    """Free, the Flow lock held: read the menu at most once per flow.omni_scan_every_min, and the cost labels of an Omni model we have not read.
    The first sighting of a newer model reaches the phone once. Never stops a job."""
    try:
        s = FG.guard_omni_state(); prefs, table = FG.guard_omni_prefs()
        with open(os.path.join(ROOT, 'config.json'), encoding='utf-8') as f: every = (json.load(f).get('flow') or {}).get('omni_scan_every_min', 60)
        if not force and time.time() - float(s.get('checked') or 0) < every * 60: return s
        known = () if force else tuple((s.get('seen') or {}))
        r = run_bh(f'fx_flow_tab(); cdp("Target.activateTarget", targetId=current_tab()["targetId"]); print("FLOWJOB " + json.dumps(fx_omni_scan({list(known)!r})))', 120)
        s['menu'] = r.get('menu') or s.get('menu'); s['checked'] = time.time(); seen = s.setdefault('seen', {})
        for m, v in (r.get('seen') or {}).items(): seen[m] = {**v, 't': time.time()}
        told = s.setdefault('told', [])
        new = [m for m in (s.get('menu') or []) if 'Omni' in m and m != prefs[-1] and m not in told and m in seen]
        for m in new:
            why = FG.guard_omni_why_not(m, s, table) if m in prefs else 'it is not in config flow.omni_models yet'
            c = seen[m].get('credits') or {}; costs = ' / '.join(str(c.get(k, '?')) for k in table)
            line = f"{m} is in your Flow menu: {'/'.join(table)} s = {costs} credits ({prefs[-1]}: {' / '.join(str(v) for v in table.values())}). " + (f'Clips stay on {prefs[-1]}: {why}. To use it anyway: python tools/flowguard.py omni use {m}' if why else 'New ads use it from now on.')
            told.append(m); print('flow: ' + line, flush=True)
            try:
                print(line, file=sys.stderr)
            except Exception: pass
        FG.guard_omni_save(s)
        return s
    except Exception as e:
        print(f'flow: the model menu was not read ({type(e).__name__}: {str(e)[:160]}); clips stay on {MODELS["omni"]}', file=sys.stderr, flush=True)
        s = FG.guard_omni_state(); s['checked'] = time.time()  # not again for every clip of this batch
        try: FG.guard_omni_save(s)
        except OSError: pass
        return s


def pick_omni(scan=True):
    """Set this run's Omni model and its credit table. One model per ad: jobs/flow_omni_model.txt holds what its first take ran on."""
    pf = os.path.join('jobs', 'flow_omni_model.txt'); pin = None
    try:
        with open(pf, encoding='utf-8') as f: pin = f.read().strip() or None
    except OSError: pass
    s = omni_scan() if scan else FG.guard_omni_state()
    MODELS['omni'] = FG.guard_omni_model(pin=pin)
    seen_cr = {int(k): int(v) for k, v in (((s.get('seen') or {}).get(MODELS['omni']) or {}).get('credits') or {}).items()}
    if '1.2' in MODELS['omni'] and len(seen_cr) > 4: OMNI_CREDITS.clear()  # Omni 1.2 on Flow: its own 3-15 s table replaces 1.1's 4/6/8/10 (Nov 18 2026)
    OMNI_CREDITS.update({k: v for k, v in seen_cr.items() if k in OMNI_CREDITS or '1.2' in MODELS['omni']})
    if scan and not pin and os.path.isdir('jobs'):
        try:
            with open(pf, 'w', encoding='utf-8') as f: f.write(MODELS['omni'])
        except OSError: pass
    return MODELS['omni']


def _caller_holds_lock():
    """True when the caller (e.g. ultra_switch step 7) already holds flow.lock with its PID."""
    want = os.environ.get('ADSTUDIO_FLOW_LOCK_HELD_BY', '').strip()
    if not want or not want.isdigit(): return False
    try:
        pid = open(os.path.join(lock_path(), 'pid'), encoding='utf-8').read().split()[0]
        return pid == want
    except (OSError, IndexError):
        return False


def credits_cmd():
    """flowgen.py credits: Flow's balances now, read from the account panel in the Flow tab (one Flow job at a time: waits
    up to 2 min for a running job): the plan's Google Flow credits (and when they reset) and the backup AI credits that
    Flow spends once those run out (owner, Oct 31 2026). Prints them and keeps the reading (record_credits)."""
    held = _caller_holds_lock()
    if not held: lock(120)
    try:
        run_bh('fx_flow_tab(); cdp("Target.activateTarget", targetId=current_tab()["targetId"]); print("FLOWJOB {}")', 120)
        c = run_bh('print("FLOWJOB " + json.dumps(fx_credits()))', 120)
    finally:
        if not held: unlock()
    if c.get('flow') is None and c.get('ai') is None: die('flow: could not read the balances from the account panel')
    record_credits(c, 'check')
    print(f"Google Flow credits: {c.get('flow')}" + (f" (reset {c['resets']})" if c.get('resets') else ''))
    print(f"AI credits (backup, used when the Flow credits run out): {c.get('ai')}")


def main():
    try: return _main()
    finally: store_landed()


def _main():
    args = sys.argv[1:]
    if args[:1] == ['credits']: return credits_cmd()
    if args[:1] == ['omni-scan']:
        lock(120)
        try: s = omni_scan(force=True)
        finally: unlock()
        print(json.dumps({'menu': s.get('menu'), 'seen': s.get('seen'), 'clips_run_on': FG.guard_omni_model()}, indent=1)); return
    if len(args) < 2: print(__doc__); sys.exit(2)
    if args[0] == 'images': return images(args[1], '--dry-run' in args)
    if args[0] == 'videos': return videos(args[1], '--dry-run' in args)
    kind, out = args[:2]
    if kind not in MODELS: die(f'unknown kind {kind} (image | omni)')
    a = {'image': []}; i = 2
    while i < len(args):
        k = args[i].lstrip('-').replace('-', '_')
        if k in ('dry_run', 'ingredients', 'recover'): a[k] = True; i += 1; continue
        if k == 'image': a['image'].append(args[i + 1])
        else: a[k] = args[i + 1]
        i += 2
    prompt = open(a['prompt_file'], encoding='utf-8').read().strip() if a.get('prompt_file') else '' if a.get('recover') else die('--prompt-file is required')
    if a.get('model') and kind == 'image': MODELS['image'] = a['model']
    video = kind == 'omni'; secs = int(float(a.get('duration', 8))) if video else None
    if video and secs not in OMNI_CREDITS: secs = min((b for b in OMNI_CREDITS if b >= secs), default=10)
    for p in a['image'] + ([a['end_image']] if a.get('end_image') else []):
        if not os.path.exists(p): die(f'missing input {p}')
    if a.get('dry_run') and video:
        pick_omni(scan=False); raw = int(float(a.get('duration', 8))); secs = raw if raw in OMNI_CREDITS else min((b for b in OMNI_CREDITS if b >= raw), default=max(OMNI_CREDITS))
    if a.get('dry_run'):
        print(json.dumps({'kind': kind, 'model': MODELS[kind], 'images': a['image'], 'secs': secs, 'flow_credits': OMNI_CREDITS.get(secs, 0) if video else 0, 'prompt': prompt[:120]}, indent=1)); return
    if video and not a.get('recover') and os.path.exists(out + '.task'):  # submitted before (a batch or an earlier run): never paid twice
        die(f'{out}.task: this clip was submitted before and did not come back: check the Flow project, then run with --recover (or delete the .task once you know Flow made nothing)')
    timeout = int(a.get('timeout', 1500))
    proj_file = os.path.join('jobs', 'flow_project.json')
    proj = json.load(open(proj_file)) if os.path.exists(proj_file) else {}
    if not a.get('recover'):  # a recover downloads a tile: it generates nothing, so the guard has no say
        was = refused_before(out, a['prompt_file'])
        if was: die(f'flow: Flow refused this exact prompt for {out}: change the prompt ({was[:160]})')
        guard_check(uploads=bool(a['image'] or a.get('end_image')))
    lock(timeout)
    c = None if a.get('recover') or not (a['image'] or a.get('end_image')) else FG.guard_blocked(uploads=True)  # a hold set while this job queued on the lock (one read)
    if c: unlock(); die(c['why'] + ' (nothing submitted; python tools/flowguard.py status)')
    tmp = tempfile.mkdtemp(prefix='flowgen_')
    try:
        if video and not a.get('recover'):
            pick_omni()
            raw = int(float(a.get('duration', 8)))  # the length is rounded again on the model's own table (Omni 1.2 on Flow: any whole second 3-15, Nov 18 2026)
            secs = raw if raw in OMNI_CREDITS else min((b for b in OMNI_CREDITS if b >= raw), default=max(OMNI_CREDITS))
        imgs = [os.path.abspath(staged(p, tmp)) for p in a['image']]
        job = {'kind': 'video' if video else 'image', 'model': MODELS[kind], 'prompt': prompt, 'aspect': a.get('aspect', '9:16'),
               'project_url': proj.get('url'), 'project_name': 'Flow Kit - ' + os.path.basename(os.getcwd()),
               'dl_dir': os.path.join(tmp, 'dl'), 'task_file': os.path.abspath(out + '.task'), 'timeout': timeout - 120, 'recover': bool(a.get('recover'))}
        if a.get('recover') and not proj.get('url'): die('no Flow project recorded for this ad (jobs/flow_project.json): nothing to recover')
        if video:
            job.update(duration=secs, resolution=a.get('resolution', '720p'))
            if a.get('ingredients'): job['refs'] = imgs
            else: job['start'] = imgs[0] if imgs else None; job['refs'] = imgs[1:]
            if a.get('end_image'): job['end'] = os.path.abspath(staged(a['end_image'], tmp))
        else:
            job['refs'] = imgs
            res_ = (a.get('resolution') or json.load(open(os.path.join(ROOT, 'config.json')))['defaults'].get('image_res', '1k')).upper()
            job['prefer'] = ('2K', '1K') if res_.startswith(('2', '4')) else ('1K', '2K')  # user, Oct 5 2026: 1K is enough, no upscale
        front_tab()
        try:
            with (nullcontext() if background() else pinned()):
                if job['recover'] and os.environ.get('ADSTUDIO_RECOVER_STRICT') == '1' and not os.path.exists(out + '.task'): die(f'recover: {out}.task is gone, so the clip landed meanwhile: nothing downloaded')  # LadStudio's Recover now: never "the newest tile" over a clip that just landed
                try: task = json.load(open(out + '.task', encoding='utf-8')) if job['recover'] and os.path.exists(out + '.task') else {}
                except (OSError, ValueError): task = {}
                if isinstance(task, dict) and isinstance(task.get('before'), list):  # this job's own tile, never "the newest one" (F1, Oct 17 2026)
                    lst = run_bh(f'print("FLOWJOB " + json.dumps(fx_job(json.loads({json.dumps(json.dumps({**job, "recover_list": True}))}))))', 600)
                    key, why = pick_recover(lst.get('media') or {}, set(task['before']), known_keys(), 'video' if video else 'image')
                    if not key: die(f'recover: {why}: nothing downloaded, {out}.task stays')
                    job['recover_key'] = key
                res = run_bh(f'print("FLOWJOB " + json.dumps(fx_job(json.loads({json.dumps(json.dumps(job))}))))', timeout)
        except SystemExit as e:
            # stills cost 0 Flow credits: let the job script retry them. A paid clip keeps out.task (no blind retry);
            # rerun it with --recover to download the finished clip instead of paying again.
            if not video and os.path.exists(out + '.task'): os.remove(out + '.task')
            if 'generation failed' in str(e) and not a.get('recover'): after_failure(out, a['prompt_file'], str(e))
            raise
        if res.get('project_url') and res['project_url'] != proj.get('url'):
            os.makedirs('jobs', exist_ok=True); json.dump({'url': res['project_url']}, open(proj_file, 'w'))
        src = res['file']; os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
        if out.lower().endswith('.png') and not src.lower().endswith('.png'):
            from PIL import Image
            Image.open(src).convert('RGB').save(out)
        else: shutil.move(src, out)
        b0, b1 = res.get('balance_before'), res.get('balance_after')
        c0, c1 = res.get('credits_before') or {}, res.get('credits_after') or {}
        a0, a1 = c0.get('ai'), c1.get('ai')  # the owner's backup AI credits pay once the plan's Flow credits run out (Oct 31 2026)
        ai_spent = (a0 - a1) if isinstance(a0, int) and isinstance(a1, int) else None
        spent = (b0 - b1) if isinstance(b0, int) and isinstance(b1, int) else (0 if not video else None)  # stills: 0 credits, balance not read
        if spent is not None and ai_spent: spent += ai_spent  # flow_credits = what the job cost in all (every money view prices it), ai_credits = the backup's part
        open(out + '.flow.json', 'w').write(json.dumps({'kind': kind, 'key': res.get('key'), 'option': res.get('option'), 'cost_label': res.get('cost'), 'secs': res.get('secs'), 'timings': res.get('timings'),
                                                       'flow_credits_spent': spent, 'ai_credits_spent': ai_spent, 'balance_after': b1, 'ai_credits_after': a1,
                                                       'flow_credits_reset': c1.get('resets'), 'project': res.get('project_url')}))
        JL.append({'t': time.strftime('%Y-%m-%dT%H:%M:%S'), 'step': f'flow_{kind}', 'file': out, 'flow_credits': spent,
                   **({'ai_credits': ai_spent} if ai_spent else {}),
                   'flow_credits_quoted': OMNI_CREDITS.get(secs, 0) if video and not a.get('recover') else 0, 'basis': 'balance' if spent is not None else 'quote',
                   **JL.flow_fields('recovered' if a.get('recover') else 'new')})
        if os.path.exists(out + '.task'): os.remove(out + '.task')
        LANDED.append(out)
        if video: record_credits(c1 or c0, out)
        if a.get('recover'): print(f"ok {out} (recovered)  from the Flow project, nothing generated"); return  # the job script logs it as recovered: no new charge
        print(f"ok {out}  ({res.get('option')}, {res.get('secs')}s in Flow" + (f", Flow credits {b0} -> {b1}" + (f", AI credits {a0} -> {a1}" if isinstance(a0, int) else '') + ')' if video else ', 0 credits)'))
    finally:
        unlock(); shutil.rmtree(tmp, ignore_errors=True)


if __name__ == '__main__':
    main()
