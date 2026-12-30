"""Flow guard (owner, Nov 5 2026): how much the pipeline asks of Google Flow, and what it does when Flow pushes back. It
submits less, adds human-like irregular gaps (gap_jitter_s, a short break every break_every submits), and stops when told
to. No captcha solving, proxies, spare accounts or fingerprint spoofing (docs/FLOW.md "Flow guard" and "Human use").

Why: 931 Flow outputs from Oct 13 to Nov 4 2026 had two "We noticed some unusual activity" flags. Nothing reacted to them (on
Oct 23 the flagged stills went back within a minute) and nothing limited the rate beyond one job at a time. Neither flag came
at peak volume (12 jobs in the hour on Oct 23; 44 an hour passed clean), so per_hour and per_day are caps on exposure, not known
limits of Flow.

  python tools/flowguard.py status            the counts, the pause, the last flags
  python tools/flowguard.py resume            end a pause and the upload hold now (the owner's call)
  python tools/flowguard.py resume uploads    end only the upload hold ("Rights to use this image" answered); a flag pause stays
  python tools/flowguard.py log [N]           the newest N ledger lines
  python tools/flowguard.py ramp [reset [K]]  how many Omni clips go at once; reset starts the climb again (the owner's call)
  python tools/flowguard.py omni [use <menu name> | auto]  which Omni model Flow clips run on (docs/OMNI.md)

The state lives outside any checkout (FLOW_HOME: ~/AdStudio/flow, or ADSTUDIO_FLOW_HOME in tests), because every worktree drives
the same Flow Chrome: ledger.jsonl (one line per submit and per failure), pause.json, and the machine-wide job lock.
Settings: config flow.guard. Stdlib only: tools/flowgen.py also prepends this file to the driver that runs inside
browser-harness, where it reads its settings from the ADSTUDIO_FLOW_GUARD environment variable."""
import json, os, random, re, sys, time

GUARD_DEFAULTS = {'enabled': True, 'per_hour': 30, 'per_day': 100, 'min_gap_s': 8, 'gap_jitter_s': 0.0, 'break_every': 0, 'break_s': [18, 45],
                  'first_pause_min': 30, 'second_pause_h': 12, 'limit_pause_h': 2, 'consent_hold_h': 6,
                  'ramp_video': True, 'ramp_max': 8, 'ramp_min_gain': 0.1, 'ramp_seed': {}}


def guard_home():
    return os.environ.get('FLOW_KIT_HOME') or os.environ.get('ADSTUDIO_FLOW_HOME') or os.path.join(os.path.expanduser('~'), '.google-flow-kit', 'state')


def guard_lock_path(): return os.path.join(guard_home(), 'flow.lock')


def guard_settings(cfg=None):
    """config flow.guard over the defaults. cfg: the whole config; none given = the ADSTUDIO_FLOW_GUARD environment variable (the
    driver), else config.json next to this file."""
    g = None
    if cfg is not None: g = (cfg.get('flow') or {}).get('guard')
    else:
        try: g = json.loads(os.environ['ADSTUDIO_FLOW_GUARD'])
        except (KeyError, ValueError):
            try:
                with open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'config.json'), encoding='utf-8') as f:
                    g = (json.load(f).get('flow') or {}).get('guard')
            except (NameError, OSError, ValueError): g = None
    return {**GUARD_DEFAULTS, **(g if isinstance(g, dict) else {})}


# ------------------------------------------------------------------ what a failure means
_FLAG = re.compile(r'(?i)unusual activity|recaptcha|captcha|verify (that )?you(.re| are) (not a robot|human)')
_LIMIT = re.compile(r'(?i)daily limit|reached (your|the) .{0,30}limit|out of .{0,20}generations|too many requests|try again tomorrow')
_REFUSED = re.compile(r'(?i)reputational risk|misrepresent|might cause|violat|content polic|policy|prominent (people|person)|sensitive content|harmful|not allowed to generate')


def guard_classify(text):
    """'consent' (Flow's "Rights to use this image" agreement: the owner's call, checked first so a file name such as policy_card.png in
    the message never reads as a refused prompt), 'flag' (Flow's "unusual activity" check), 'limit' (a usage limit), 'refused'
    (this prompt, by policy), else 'failed'."""
    t = text or ''
    if CONSENT.search(t): return 'consent'
    if _FLAG.search(t): return 'flag'
    if _LIMIT.search(t): return 'limit'
    if _REFUSED.search(t): return 'refused'
    return 'failed'


# ------------------------------------------------------------------ the ledger
def _guard_append(row):
    os.makedirs(guard_home(), exist_ok=True)
    with open(os.path.join(guard_home(), 'ledger.jsonl'), 'a', encoding='utf-8') as f: f.write(json.dumps(row) + '\n')


def guard_rows(since=0.0):
    """Ledger rows newer than `since` (a torn last line is skipped)."""
    out = []
    try:
        with open(os.path.join(guard_home(), 'ledger.jsonl'), encoding='utf-8') as f:
            for ln in f:
                try: r = json.loads(ln)
                except ValueError: continue
                if isinstance(r, dict) and float(r.get('t') or 0) > since: out.append(r)
    except OSError: pass
    return out


def guard_pause_state(now=None):
    """The pause in force ({until, why, cls}) or None."""
    now = now or time.time()
    try:
        with open(os.path.join(guard_home(), 'pause.json'), encoding='utf-8') as f: p = json.load(f)
    except (OSError, ValueError): return None
    return p if isinstance(p, dict) and float(p.get('until') or 0) > now else None


def _guard_set_pause(until, why, cls):
    old = guard_pause_state()
    if old and float(old['until']) >= until: return old  # never shortens a pause already in force
    os.makedirs(guard_home(), exist_ok=True)
    p = {'until': until, 'why': why, 'cls': cls}; tmp = os.path.join(guard_home(), f'pause.{os.getpid()}.tmp')
    with open(tmp, 'w', encoding='utf-8') as f: json.dump(p, f)
    os.replace(tmp, os.path.join(guard_home(), 'pause.json'))
    return p


def guard_resume(uploads_only=False):
    for f in (('consent.json',) if uploads_only else ('pause.json', 'consent.json')):
        try: os.remove(os.path.join(guard_home(), f))
        except OSError: pass


# Nov 27 2026: Flow asks to agree to "Rights to use this image" before an upload. Only the owner answers it (the driver cancels it), so
# after one such failure every job that uploads (references, start / end frames) is held before it touches Flow, while stills
# without references still run. Held until `python tools/flowguard.py resume uploads` (the owner, after answering in the Flow browser;
# a flag pause stays), or for consent_hold_h, after which jobs try again (and hold again if Flow still asks). A failure during a hold
# never extends it (Fable, round on a7067829: the re-probe would otherwise slide forever).
CONSENT = re.compile(r"(?i)rights to use this image")


def guard_consent_state(now=None, cfg=None):
    """The upload hold in force ({t, until, why}) or None (always None while the guard is off)."""
    now = now or time.time()
    if not guard_settings(cfg)['enabled']: return None
    try:
        with open(os.path.join(guard_home(), 'consent.json'), encoding='utf-8') as f: c = json.load(f)
    except (OSError, ValueError): return None
    try: return c if isinstance(c, dict) and float(c.get('until') or 0) > now else None
    except (TypeError, ValueError): return None  # a hand-edited file never stops the batch loop


def guard_note_consent(text, now=None, cfg=None):
    """A job met the "Rights to use this image" agreement: hold every uploading job (never shortens a hold in force)."""
    now = now or time.time(); F = guard_settings(cfg)
    if not F['enabled']: return None
    old = guard_consent_state(now, cfg)
    if old: return old  # a hold in force is never extended
    until = now + float(F['consent_hold_h']) * 3600
    c = {'t': now, 'until': until, 'why': (text or '')[:200]}; os.makedirs(guard_home(), exist_ok=True)
    tmp = os.path.join(guard_home(), f'consent.{os.getpid()}.tmp')
    with open(tmp, 'w', encoding='utf-8') as f: json.dump(c, f)
    os.replace(tmp, os.path.join(guard_home(), 'consent.json'))
    return c


def guard_note_submit(kind, ad=None, out=None, now=None):
    """One generation sent to Flow (just after the click, by the driver)."""
    _guard_append({'t': now or time.time(), 'ev': 'submit', 'kind': kind, 'ad': ad or os.environ.get('ADSTUDIO_FLOW_AD'), 'out': out})


def guard_note_failure(text, ad=None, out=None, now=None, cfg=None):
    """A generation Flow failed: logged with its class. A flag pauses every Flow job on this PC (first_pause_min; second_pause_h
    for the second within 24 h) and a usage limit for limit_pause_h. Returns (class, the pause or None)."""
    now = now or time.time(); cls = guard_classify(text); pause = None; F = guard_settings(cfg)
    prior = sum(1 for r in guard_rows(now - 86400) if r.get('ev') == 'failure' and r.get('cls') == 'flag')
    _guard_append({'t': now, 'ev': 'failure', 'cls': cls, 'ad': ad or os.environ.get('ADSTUDIO_FLOW_AD'), 'out': out, 'text': (text or '')[:200]})
    if F['enabled'] and cls == 'flag':
        secs = F['second_pause_h'] * 3600 if prior else F['first_pause_min'] * 60
        pause = _guard_set_pause(now + secs, f"Flow said \"unusual activity\" ({'flag ' + str(prior + 1) + ' in 24 h' if prior else 'first flag in 24 h'})", 'flag')
    elif F['enabled'] and cls == 'limit':
        pause = _guard_set_pause(now + F['limit_pause_h'] * 3600, 'Flow reported a usage limit', 'limit')
    elif cls == 'consent':
        try: guard_note_consent(text, now, cfg)
        except OSError: pass
    return cls, pause


def guard_note_error(text, out=None, now=None):
    """The driver itself failed (no answer from Flow about the prompt): logged for tools/flowwatch.py, no pause."""
    _guard_append({'t': now or time.time(), 'ev': 'failure', 'cls': 'driver', 'ad': os.environ.get('ADSTUDIO_FLOW_AD') or os.path.basename(os.getcwd()), 'out': out, 'text': (text or '')[:200]})
    if CONSENT.search(text or ''):
        try: guard_note_consent(text, now)
        except OSError: pass


_GUARD_BEAT = {'step': None, 'step_t': 0.0, 'wrote': 0.0}


def guard_beat(step, out=None, throttle=0.0):
    """The heartbeat tools/flowwatch.py reads: what the job is doing now. Never raises: it must never fail a job."""
    try:
        now = time.time(); B = _GUARD_BEAT
        if step == B['step'] and now - B['wrote'] < throttle: return
        if step != B['step']: B['step'], B['step_t'] = step, now
        B['wrote'] = now; os.makedirs(guard_home(), exist_ok=True); tmp = os.path.join(guard_home(), f'status.{os.getpid()}.tmp')
        with open(tmp, 'w', encoding='utf-8') as f: json.dump({'t': now, 'step': step, 'step_t': B['step_t'], 'out': out, 'ad': os.environ.get('ADSTUDIO_FLOW_AD') or os.path.basename(os.getcwd())}, f)
        os.replace(tmp, os.path.join(guard_home(), 'status.json'))
    except Exception: pass


def guard_status():
    """The newest heartbeat, or None."""
    try:
        with open(os.path.join(guard_home(), 'status.json'), encoding='utf-8') as f: return json.load(f)
    except (OSError, ValueError): return None


def guard_counts(now=None):
    """Generations sent in the last hour and 24 h, and the newest one's time; flags in the last 24 h and 7 days."""
    now = now or time.time(); rows = guard_rows(now - 7 * 86400); sub = [float(r['t']) for r in rows if r.get('ev') == 'submit']
    flags = [float(r['t']) for r in rows if r.get('ev') == 'failure' and r.get('cls') == 'flag']
    return {'hour': sum(1 for t in sub if t > now - 3600), 'day': sum(1 for t in sub if t > now - 86400), 'last': max(sub, default=0.0),
            'flags_day': sum(1 for t in flags if t > now - 86400), 'flags_week': len(flags), 'oldest_hour': min((t for t in sub if t > now - 3600), default=None),
            'oldest_day': min((t for t in sub if t > now - 86400), default=None)}


def guard_blocked(n=1, now=None, cfg=None, uploads=False):
    """Why `n` more generations may not go to Flow now: {'why', 'until', 'cls': flag | limit | consent | hour | day}, or None.
    uploads=True: the jobs upload a file (reference, start / end frame), so the "Rights to use this image" hold applies too."""
    now = now or time.time(); F = guard_settings(cfg)
    if not F['enabled']: return None
    p = guard_pause_state(now)
    if p: return {'why': f"Flow guard: paused until {time.strftime('%H:%M', time.localtime(float(p['until'])))} ({p.get('why')})", 'until': float(p['until']), 'cls': p.get('cls') or 'flag'}
    c = guard_consent_state(now, cfg) if uploads else None
    if c: return {'why': f"Flow guard: jobs that upload a reference or frame are held until {time.strftime('%H:%M', time.localtime(float(c['until'])))}: Flow asks to agree to 'Rights to use this image', the owner's call (answer it in the Flow browser: python tools/flowchrome.py signin, then python tools/flowguard.py resume uploads)",
                  'until': float(c['until']), 'cls': 'consent', 't': c.get('t')}
    c = guard_counts(now)
    if c['day'] + n > F['per_day']:
        return {'why': f"Flow guard: {c['day']} generations in 24 h, the cap is {F['per_day']}", 'until': (c['oldest_day'] or now) + 86400, 'cls': 'day'}
    if c['hour'] + n > F['per_hour']:
        return {'why': f"Flow guard: {c['hour']} generations in the last hour, the cap is {F['per_hour']}", 'until': (c['oldest_hour'] or now) + 3600, 'cls': 'hour'}
    return None


def guard_room(now=None, cfg=None):
    """How many more generations the guard lets through right now (flowqueue routes the rest), and why not more. (None, '') = off."""
    now = now or time.time(); F = guard_settings(cfg)
    if not F['enabled']: return None, ''
    b = guard_blocked(1, now, cfg)
    if b: return 0, b['why']
    c = guard_counts(now); hour, day = F['per_hour'] - c['hour'], F['per_day'] - c['day']
    return (hour, f"over the Flow guard's {F['per_hour']} an hour") if hour <= day else (day, f"over the Flow guard's {F['per_day']} a day")


def _guard_span(v, default):
    """A number, or a [low, high] pair -> one random value in the span."""
    if isinstance(v, (list, tuple)) and len(v) >= 2:
        lo, hi = float(v[0]), float(v[1])
        if hi < lo: lo, hi = hi, lo
        return lo + random.random() * (hi - lo)
    return float(default if v is None else v)


def guard_gate(now=None, sleep=time.sleep):
    """Called by the driver just before each click on generate: raises RuntimeError with the reason when the guard says no
    (nothing was submitted), else waits out what is left of the gap since the last generation, plus a random human-like
    extra (gap_jitter_s). Every break_every submissions it also takes a short breather (break_s)."""
    F = guard_settings()
    b = guard_blocked(1, now)
    if b: raise RuntimeError(b['why'])
    c = guard_counts(now)
    gap = float(F.get('min_gap_s') or 0) - ((now or time.time()) - c['last'])
    if gap <= 0: gap = 0.0
    jitter = max(0.0, _guard_span(F.get('gap_jitter_s'), 0.0)) if F.get('gap_jitter_s') not in (None, 0) else 0.0
    if gap + jitter > 0: sleep(gap + jitter)
    be = int(F.get('break_every') or 0)
    if be and c['day'] and c['day'] % be == 0:
        bs = F.get('break_s') or [18, 45]
        sleep(max(0.0, _guard_span(bs, 0.0)))


# ------------------------------------------------------------------ how many Omni clips at once (owner, Nov 5 2026: "keep increasing the number
# until we encounter any new issues then we can settle on a lesser number")
def _ramp_path(): return os.path.join(guard_home(), 'ramp.json')


def guard_ramp_state(start=2, cfg=None):
    """{'k': clips at once next run, 'settled': bool, 'why', 'runs': {k: seconds per clip}}."""
    try:
        with open(_ramp_path(), encoding='utf-8') as f:
            s = json.load(f)
            if isinstance(s, dict) and int(s.get('k') or 0) >= 1: return s
    except (OSError, ValueError): pass
    return {'k': int(start), 'settled': False, 'why': '', 'runs': {str(k): float(v) for k, v in (guard_settings(cfg).get('ramp_seed') or {}).items()}}


def guard_ramp_k(start=2, cfg=None):
    """How many clips the next batch runs at once. A job file or config below 2 means one at a time, and the ramp stays out of it."""
    if int(start) < 2 or not guard_settings(cfg).get('ramp_video'): return int(start)
    return int(guard_ramp_state(start, cfg)['k'])


def guard_ramp_note(k, jobs, made, secs, issue=None, cfg=None):
    """One clip batch is done. A batch of fewer than k clips never reached k at once and says nothing. A new issue settles on k - 1 (2 at
    the least: 2 ran clean on Nov 5 2026). A clean run goes up by one, unless it was under ramp_min_gain faster per clip than the level below:
    submits go one at a time, so more at once stops helping, and then it settles on that lower level. Returns (state, the line to report)."""
    F = guard_settings(cfg); s = guard_ramp_state(k, cfg)
    if not F.get('ramp_video') or s.get('settled') or int(jobs) < int(k) or int(k) < 2: return s, None
    per = float(secs) / max(1, int(made)); s['runs'][str(k)] = round(per, 1); low = s['runs'].get(str(int(k) - 1)); msg = None
    if issue:
        s.update(k=max(2, int(k) - 1), settled=True, why=f'{k} at once hit an issue: {str(issue)[:160]}')
        msg = f"Flow clips settled at {s['k']} at once: {s['why']}"
    elif low and per > float(low) * (1 - float(F['ramp_min_gain'])):
        s.update(k=int(k) - 1, settled=True, why=f"{k} at once took {per:.0f} s a clip, {k - 1} took {float(low):.0f} s: no real gain")
        msg = f"Flow clips settled at {s['k']} at once: {s['why']}"
    elif int(k) >= int(F['ramp_max']):
        s.update(k=int(k), settled=True, why=f"reached ramp_max ({k})"); msg = f"Flow clips settled at {k} at once: {s['why']}"
    else:
        s['k'] = int(k) + 1; msg = f"{k} clips at once ran clean ({per:.0f} s a clip): the next batch tries {s['k']}"
    os.makedirs(guard_home(), exist_ok=True); tmp = _ramp_path() + f'.{os.getpid()}.tmp'
    with open(tmp, 'w', encoding='utf-8') as f: json.dump(s, f)
    os.replace(tmp, _ramp_path())
    return s, msg


# ------------------------------------------------------------------ which Omni model Flow clips run on (owner, Nov 6 2026: "integrate it into our
# pipeline and flow as well"; docs/OMNI.md). Google rolls a model out to Flow over days: the driver reads the menu, a newer model is used by itself only when
# it costs no more than the quote's table and has the lengths the pipeline asks for. Dearer or different: clips stay put and the owner is told once.
def _omni_path(): return os.path.join(guard_home(), 'omni_models.json')


def guard_omni_state():
    """{'menu': [names], 'seen': {name: {'credits': {'4': n}, 't'}}, 'use': a name the owner forced, 'checked': time, 'told': [names]}."""
    try:
        with open(_omni_path(), encoding='utf-8') as f:
            s = json.load(f)
            if isinstance(s, dict): return s
    except (OSError, ValueError): pass
    return {}


def guard_omni_save(s):
    os.makedirs(guard_home(), exist_ok=True); tmp = _omni_path() + f'.{os.getpid()}.tmp'
    with open(tmp, 'w', encoding='utf-8') as f: json.dump(s, f)
    os.replace(tmp, _omni_path())


def guard_omni_prefs(cfg=None):
    """(models, newest first, the last one being what the quote's credit table was read from; that table)."""
    if cfg is None:
        try:
            with open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'config.json'), encoding='utf-8') as f: cfg = json.load(f)
        except (OSError, ValueError): cfg = {}
    F = cfg.get('flow') or {}
    return list(F.get('omni_models') or ['Omni 1.1 Flash']), {str(k): v for k, v in ((F.get('credits') or {}).get('omni_flash_720p') or {'4': 7, '6': 10, '8': 12, '10': 15}).items()}


def guard_omni_why_not(model, s, table):
    """Why a newer model is not used by itself, or None when it may be."""
    c = ((s.get('seen') or {}).get(model) or {}).get('credits') or {}
    gone = [k + ' s' for k in table if k not in c]
    if gone: return f"Flow offers it without {', '.join(gone)} (or the driver could not read it)"
    up = [f"{k} s = {c[k]} credits against {table[k]}" for k in table if int(c[k]) > int(table[k])]
    return 'it costs more: ' + ', '.join(up) if up else None


def guard_omni_model(cfg=None, pin=None):
    """The menu name for the next clip. pin: what this ad's earlier takes ran on (one model per ad, while the menu still has it)."""
    prefs, table = guard_omni_prefs(cfg); s = guard_omni_state(); menu = s.get('menu') or []
    if pin and (pin in menu or not menu): return pin
    if s.get('use'): return s['use']
    for m in prefs[:-1]:
        if m in menu and not guard_omni_why_not(m, s, table): return m
    return prefs[-1]


def guard_line(now=None, cfg=None):
    """One line for LadStudio and doctor."""
    now = now or time.time(); F = guard_settings(cfg)
    if not F['enabled']: return 'Flow guard off'
    c = guard_counts(now); p = guard_pause_state(now)
    s = f"Flow guard: {c['hour']}/{F['per_hour']} this hour, {c['day']}/{F['per_day']} in 24 h, {c['flags_week']} flag{'s' * (c['flags_week'] != 1)} in 7 days"
    if F.get('ramp_video') and os.path.exists(_ramp_path()):
        r = guard_ramp_state(2, cfg); s += f", clips at once: {r['k']}" + (f" (settled: {r['why']})" if r.get('settled') else ' (still climbing)')
    k = guard_consent_state(now, cfg)
    if k: s += f"; uploads HELD until {time.strftime('%H:%M', time.localtime(float(k['until'])))}: Flow asks to agree to 'Rights to use this image' (the owner answers it, then: python tools/flowguard.py resume uploads)"
    return s + (f"; PAUSED until {time.strftime('%H:%M', time.localtime(float(p['until'])))}: {p.get('why')}" if p else '')


guard_summary = guard_line


def _guard_main(a):
    if a[:2] == ['resume', 'uploads']: guard_resume(uploads_only=True); print('Flow guard: upload hold cleared (a pause, if any, stays)'); return
    if a[:1] == ['resume']: guard_resume(); print('Flow guard: pause and upload hold cleared'); return
    if a[:1] == ['ramp']:
        if a[1:2] == ['reset']:
            try: os.remove(_ramp_path())
            except OSError: pass
            if len(a) > 2:
                os.makedirs(guard_home(), exist_ok=True)
                with open(_ramp_path(), 'w', encoding='utf-8') as f: json.dump({'k': int(a[2]), 'settled': False, 'why': '', 'runs': {}}, f)
        print(json.dumps(guard_ramp_state())); return
    if a[:1] == ['omni']:
        s = guard_omni_state()
        if a[1:2] == ['use'] and len(a) > 2: s['use'] = ' '.join(a[2:]); guard_omni_save(s)
        if a[1:2] == ['auto']: s.pop('use', None); guard_omni_save(s)
        print(json.dumps({'now': guard_omni_model(), 'menu': s.get('menu'), 'seen': s.get('seen'), 'forced': s.get('use')}, indent=1)); return
    if a[:1] == ['log']:
        for r in guard_rows()[-(int(a[1]) if len(a) > 1 else 20):]: print(json.dumps({**r, 't': time.strftime('%m-%d %H:%M:%S', time.localtime(float(r['t'])))}))
        return
    print(guard_line())


if __name__ == '__main__': _guard_main(sys.argv[1:])
