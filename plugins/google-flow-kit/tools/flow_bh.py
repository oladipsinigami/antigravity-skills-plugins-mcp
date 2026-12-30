"""Google Flow (flow.google.com) driver. Runs INSIDE browser-harness: tools/flowgen.py prepends this file to a short
script and pipes it to `browser-harness`, which controls the user's real, signed-in Chrome.

Controls are found by their accessibility names (stable) rather than CSS classes (minified, they change).
Layout, learned Oct 5 2026 from the UI and Google's help (support.google.com/flow/answer/16353334):
  prompt box   "What do you want to create?" = the ProseMirror editor (textbox "Editable text"). The search bar at the
               top is also a textbox: typing without focusing the editor first lands the prompt THERE (it did once).
  settings     button "Settings trigger" (the model chip, e.g. "Nano Banana Pro [] x1"): radios Image | Video,
               Frames | Ingredients, aspect 16:9 4:3 1:1 3:4 9:16, x1-x4, 4s-10s, 720p | 360p, and the
               "Select model family" menu (Nano Banana Pro / 2 / 2 Lite; Omni 1.1 Flash, Veo 3.1 Lite/Fast/Quality).
  media        "+" = "Add ingredients to the prompt box" -> asset picker (options = project assets, "Upload media",
               "Add to prompt"). In Frames mode the prompt box shows "Start" / "End" slots that open the same picker.
  generate     "Start generation" (the arrow). Cost of the current setting: a "<n> credits" label.
  Flow agent   (Nov 27 2026) projects can open with the "Flow agent" on: an agent side panel (its own "Agent settings", a
               "right_panel_close" button) or a bottom bar "Describe your goal" with a "Flow agent" toggle (aria-pressed).
               While it is on there is no "Settings trigger" and the prompt goes to a chat agent with its own defaults
               (Nano Banana 2.1, 16:9, 2 outputs), so the driver turns it off (fx_agent_off) after every page load, and
               refuses to click generate while it is on (fx_classic_or_die). The toggle sticks to the account.
  download     right-click a tile -> Download -> "1K Original size" | "2K Upscaled" | "4K Upscaled" (4K = Ultra only).
Chrome freezes background tabs, so every step brings the Flow tab to the front first."""
import glob, json, math, os, random, re, time

FX_TILE = "Tile displaying a user's"

# ------------------------------------------------------------------ human-like input (Dec 26 2026)
# Google's terms frown on automated use and Flow's "unusual activity" check looks at how the page is used. These helpers
# keep the same clicks, but make the pointer, keyboard and timing look like a person: curved mouse paths with a hover
# and a held press, short phrase-sized prompt inserts with rests at punctuation, and small random pauses. Nothing here
# hides the browser or solves a challenge; settings live in config flow.human and are passed as ADSTUDIO_FLOW_HUMAN.
_FX_HUMAN_DEFAULTS = {
    'enabled': True,
    'mouse_steps': [12, 24],          # max movement events for a long move (short moves use fewer)
    'move_delay_s': [0.006, 0.016],   # per movement event
    'hover_s': [0.12, 0.30],          # pointer rests on the control before pressing
    'click_hold_s': [0.045, 0.11],    # mouse button held down
    'post_click_s': [0.08, 0.22],     # extra settle after a click
    'key_hold_s': [0.03, 0.08],
    'type_chunk_s': [0.045, 0.14],    # pause between phrase chunks while a prompt is entered
    'type_punct_s': [0.12, 0.30],     # longer pause after . , ; : ? !
    'page_settle_s': [0.7, 1.8],      # a loaded page is read for a moment before the first click
    'prompt_focus_s': [0.15, 0.45],   # after focusing the prompt box, before typing
    'start_xy': [640, 420]
}
_FX_H = {'cfg': None, 'rng': None, 'x': None, 'y': None}

def fx_hcfg():
    if _FX_H['cfg'] is None:
        raw = {}
        try: raw = json.loads(os.environ.get('ADSTUDIO_FLOW_HUMAN') or '{}')
        except (TypeError, ValueError): raw = {}
        _FX_H['cfg'] = {**_FX_HUMAN_DEFAULTS, **(raw if isinstance(raw, dict) else {})}
    return _FX_H['cfg']

def fx_hon(): return bool(fx_hcfg().get('enabled', True))

def fx_hr():
    if _FX_H['rng'] is None: _FX_H['rng'] = random.Random()
    return _FX_H['rng']

def fx_hnum(v, default=0.0):
    if isinstance(v, (list, tuple)) and len(v) >= 2:
        lo, hi = float(v[0]), float(v[1])
        if hi < lo: lo, hi = hi, lo
        return lo + fx_hr().random() * (hi - lo)
    if v is None: return float(default)
    return float(v)

def fx_hpause(key): time.sleep(max(0.0, fx_hnum(fx_hcfg().get(key), 0.0)))

def fx_mouse_move(x, y, steps=None):
    """Move the pointer along a gently curved path in small events instead of teleporting to the target."""
    if not fx_hon():
        cdp("Input.dispatchMouseEvent", type="mouseMoved", x=x, y=y); return
    H = _FX_H; C = fx_hcfg()
    if H['x'] is None:
        sx, sy = C.get('start_xy') or [640, 420]
        H['x'] = float(sx) + fx_hnum([-90, 90], 0); H['y'] = float(sy) + fx_hnum([-70, 70], 0)
    x0, y0 = float(H['x']), float(H['y']); dx, dy = x - x0, y - y0
    dist = math.hypot(dx, dy)
    if dist < 0.5:
        cdp("Input.dispatchMouseEvent", type="mouseMoved", x=x, y=y); H['x'], H['y'] = x, y; return
    mx = max(4, int(fx_hnum(C.get('mouse_steps'), 18)))
    n = max(4, min(mx, int(dist / 18) + 4)) if steps is None else max(1, int(steps))
    bend = fx_hnum([-0.16, 0.16], 0) * dist
    ux, uy = -dy / dist, dx / dist
    c1 = (x0 + dx * 0.33 + ux * bend, y0 + dy * 0.33 + uy * bend)
    c2 = (x0 + dx * 0.68 - ux * bend * 0.4, y0 + dy * 0.68 - uy * bend * 0.4)
    for i in range(1, n + 1):
        t = i / n; u = 1 - t
        bx = u**3 * x0 + 3 * u * u * t * c1[0] + 3 * u * t * t * c2[0] + t**3 * x
        by = u**3 * y0 + 3 * u * u * t * c1[1] + 3 * u * t * t * c2[1] + t**3 * y
        cdp("Input.dispatchMouseEvent", type="mouseMoved", x=round(bx, 1), y=round(by, 1))
        fx_hpause('move_delay_s')
    H['x'], H['y'] = float(x), float(y)

def fx_click_point(x, y, button="left", hold=None):
    """Hover, hold the button briefly, release. The fallback (human off) is the old instant click."""
    if not fx_hon():
        if button == "left": click_at_xy(x, y)
        else:
            cdp("Input.dispatchMouseEvent", type="mousePressed", x=x, y=y, button=button, clickCount=1)
            cdp("Input.dispatchMouseEvent", type="mouseReleased", x=x, y=y, button=button, clickCount=1)
        return
    C = fx_hcfg(); fx_mouse_move(x, y); fx_hpause('hover_s')
    hold = fx_hnum(C.get('click_hold_s'), 0.07) if hold is None else float(hold)
    cdp("Input.dispatchMouseEvent", type="mousePressed", x=x, y=y, button=button, clickCount=1)
    time.sleep(max(0.005, hold))
    cdp("Input.dispatchMouseEvent", type="mouseReleased", x=x, y=y, button=button, clickCount=1)

def fx_type_text(text):
    """Enter text the way a person drops in a prompt: short phrase-sized inserts (not one atomic paste), with a small
    pause between them and a longer one at punctuation. With human off it is the old one-shot insertText."""
    if not text: return
    if not fx_hon(): type_text(text); return
    toks = re.findall(r'\s+|\S+', text); i = 0
    while i < len(toks):
        chunk = ''; words = 0
        while i < len(toks) and words < 3 and len(chunk) < 30:
            chunk += toks[i]
            if not toks[i].isspace(): words += 1
            i += 1
        cdp("Input.insertText", text=chunk)
        if re.search(r'[.!?;:,…]$', chunk.rstrip()): fx_hpause('type_punct_s')
        else: fx_hpause('type_chunk_s')

# A busy Flow page (decoding a fresh result) or a dropped pipe can make one CDP call time out (5 s); retry it instead of
# failing a job that is already paid for. Patched into the helpers module so click_at_xy/js/etc. retry too.
import browser_harness.helpers as _H
if not getattr(_H, "_fx_retry", False):
    _H_cdp = _H.cdp
    def _cdp_retry(*a, **k):
        for i in range(4):
            try: return _H_cdp(*a, **k)
            except Exception as e:
                if i == 3 or not re.search(r"timed out|IPC|network name|Connection|reset", f"{type(e).__name__} {e}"): raise
                time.sleep(2 * (i + 1))
    _H.cdp = _cdp_retry; _H._fx_retry = True
    cdp = _cdp_retry

def fx_window():
    return cdp("Browser.getWindowForTarget", targetId=current_tab()["targetId"])

def fx_front():
    """Make Flow the visible tab of a visible window. A minimized (or fully covered) Chrome reports the page hidden,
    and then CDP mouse input waits forever for a frame (the Oct 5 2026 hangs). tools/flowgen.py restores and pins the
    window (Windows API) before a job; here we only activate the tab and give Chrome a moment to notice."""
    tid = current_tab()["targetId"]
    cdp("Target.activateTarget", targetId=tid)
    for i in range(12):
        if js("document.visibilityState") == "visible": return
        if i == 4:  # still hidden: un-minimize through Chrome too (never minimize: that undoes the pin)
            w = fx_window()
            if w["bounds"].get("windowState") == "minimized":
                cdp("Browser.setWindowBounds", windowId=w["windowId"], bounds={"windowState": "normal"})
            cdp("Target.activateTarget", targetId=tid)
        time.sleep(0.4)
    raise RuntimeError("flow: Chrome's window is hidden (covered or on another desktop): leave part of the Flow window visible while jobs run")

def fx_ax(): return cdp("Accessibility.getFullAXTree")["nodes"]

def fx_name(n): return (n.get("name") or {}).get("value") or ""

def fx_role(n): return (n.get("role") or {}).get("value") or ""

def fx_find(name, sub=False, role=None):
    return [n for n in fx_ax() if (name in fx_name(n) if sub else fx_name(n) == name)
            and (role is None or fx_role(n) == role) and n.get("backendDOMNodeId")]

def fx_center(n):
    q = cdp("DOM.getBoxModel", backendNodeId=n["backendDOMNodeId"])["model"]["content"]
    return sum(q[0::2]) / 4, sum(q[1::2]) / 4

def fx_click_node(n, pause=1.0, button="left"):
    q = cdp("DOM.getBoxModel", backendNodeId=n["backendDOMNodeId"])["model"]["content"]
    xs, ys = q[0::2], q[1::2]
    x, y = sum(xs) / 4, sum(ys) / 4
    vp = js("[window.innerWidth, window.innerHeight]") or [1280, 900]
    if x < 4 or x > vp[0] - 4 or y < 4 or y > vp[1] - 4:
        try:
            cdp("DOM.scrollIntoViewIfNeeded", backendNodeId=n["backendDOMNodeId"])
            time.sleep(0.25)
            q = cdp("DOM.getBoxModel", backendNodeId=n["backendDOMNodeId"])["model"]["content"]
            xs, ys = q[0::2], q[1::2]
            x, y = sum(xs) / 4, sum(ys) / 4
        except Exception:
            pass
    if fx_hon():  # aim like a person: somewhere inside the control, never the exact same centre pixel every time
        x += fx_hnum([-min(4.0, max(0.0, (max(xs) - min(xs)) * 0.14)), min(4.0, max(0.0, (max(xs) - min(xs)) * 0.14))], 0)
        y += fx_hnum([-min(3.0, max(0.0, (max(ys) - min(ys)) * 0.14)), min(3.0, max(0.0, (max(ys) - min(ys)) * 0.14))], 0)
    fx_click_point(x, y, button)
    if fx_hon(): time.sleep(max(0.0, pause) * fx_hnum([0.9, 1.12], 1.0) + fx_hnum(fx_hcfg().get('post_click_s'), 0))
    else: time.sleep(pause)

def fx_click(name, sub=False, role=None, pause=0.35, required=True):
    f = fx_find(name, sub, role)
    if not f:
        if required: raise RuntimeError(f"flow: no control named {name!r} on the page")
        return False
    fx_click_node(f[0], pause); return True

def fx_checked(name, role="radio"):
    """True if the radio/option named `name` is the selected one (AX "checked" state)."""
    for n in fx_find(name, role=role):
        for p in n.get("properties") or []:
            if p.get("name") in ("checked", "selected"): return str((p.get("value") or {}).get("value")).lower() == "true"
    return False

def fx_model_now():
    return js("[...document.querySelectorAll('button')].filter(b=>(b.getAttribute('aria-label')||'')=='Select model family').map(b=>b.innerText)[0]||''") or ""

def fx_model_label(s):
    """A model name as text to compare: first line, no leading emoji, no "Leaving 22 Dec" tag (Dec 9 2026: "🍌 Nano Banana Pro Leaving 22 Dec")."""
    s = re.sub(r"^[^\w]+", "", (s or "").split("\n")[0]).strip()
    return re.sub(r"\s+Leaving\b.*$", "", s).strip()

def fx_pick_model(model):
    """Select still model `model` in the open settings panel: only the menu item whose label is exactly it (emoji and a "Leaving ..." tag
    ignored, on both sides); none = raise, never a near name (Dec 9 2026: "Nano Banana 2" is inside "Nano Banana 2 Lite" and "2.1").
    Returns the label now shown; raises if the button does not show it after the click."""
    want = fx_model_label(model)
    if fx_model_label(fx_model_now()) == want: return want
    fx_click("Select model family"); fx_wait(want, sub=True, role="menuitem", timeout=4)
    items = [n for n in fx_ax() if fx_role(n) == "menuitem" and n.get("backendDOMNodeId")]
    hit = [n for n in items if fx_model_label(fx_name(n)) == want]
    if len(hit) != 1:
        fx_key("Escape")
        raise RuntimeError(f"flow: model {model!r} is not one item of the menu {[fx_model_label(fx_name(n)) for n in items]}")
    fx_click_node(hit[0], pause=0.4)
    fx_open_settings()  # picking a model can close the panel
    now = fx_model_label(fx_model_now())
    if now != want: raise RuntimeError(f"flow: could not select the model {model!r} (the button reads {now!r})")
    return want

def fx_image_free_check(model):
    """Stills must be free (Nano Banana on Ultra: 0 credits, Dec 9 2026). Raise before any prompt if the panel prices this one above 0,
    so a sticky 2k / quality setting can never spend unquoted credits booked as 0."""
    paid = [fx_name(n) for n in fx_ax() if re.fullmatch(r"\d+ credits?", fx_name(n)) and fx_name(n) != "0 credits"]
    if paid: raise RuntimeError(f"flow: {model} with these settings costs {paid[0]}, stills are quoted at 0: nothing submitted")

def fx_pick_1k(model):
    """The house still size is 1k. Nano Banana 3's panel has 1k / 2k (Dec 9 2026): pick 1k and check it took; a model that has the
    radio gets the same; Nano Banana 3 without it raises."""
    if not fx_find("1k", role="radio"):
        if fx_model_label(model) == "Nano Banana 3": raise RuntimeError("flow: no '1k' size on Nano Banana 3's panel")
        return
    fx_pick_radio("1k")
    for _ in range(10):
        if fx_checked("1k"): return
        time.sleep(0.3)
    raise RuntimeError("flow: could not set the still size to 1k")

def fx_wait(name, sub=False, role=None, timeout=8.0):
    t0 = time.time()
    while time.time() - t0 < timeout:
        f = fx_find(name, sub, role)
        if f: return f
        time.sleep(0.25)
    return []

def fx_hover(n, pause=1.0):
    x, y = fx_center(n)
    if fx_hon(): fx_mouse_move(x, y); time.sleep(pause)
    else: cdp("Input.dispatchMouseEvent", type="mouseMoved", x=x, y=y); time.sleep(pause)

def fx_key(key):
    vk = {"Escape": 27, "Enter": 13, "Delete": 46}.get(key, 0)
    cdp("Input.dispatchKeyEvent", type="keyDown", key=key, code=key, windowsVirtualKeyCode=vk)
    if fx_hon(): fx_hpause('key_hold_s')
    cdp("Input.dispatchKeyEvent", type="keyUp", key=key, code=key, windowsVirtualKeyCode=vk)

def fx_text(): return js("document.body.innerText") or ""

# ------------------------------------------------------------------ project
def fx_flow_tab():
    """Attach to a Flow tab of our own (reuse an open flow.google.com tab, else open one). Never navigates the tab the
    daemon happened to be on: that can be the user's own page."""
    cur = current_tab()
    if "flow.google.com" in (cur.get("url") or ""): return cur["targetId"]
    tabs = [t for t in list_tabs() if "flow.google.com" in (t.get("url") or "")]
    if tabs: switch_tab(tabs[0]["targetId"]); return tabs[0]["targetId"]
    return new_tab("https://flow.google.com/")

FX_MUTE = "(()=>{if(!window.__adsMute){const p=HTMLMediaElement.prototype.play;HTMLMediaElement.prototype.play=function(){this.muted=true;this.volume=0;return p.apply(this,arguments)};window.__adsMute=1}document.querySelectorAll('video,audio').forEach(m=>{m.muted=true;m.volume=0})})()"

def fx_mute():
    """Never any sound from Flow's tiles (owner, Nov 18 2026: hover previews played out loud from the headless browser; the
    browser also starts with --mute-audio, tools/flowchrome.py). Called after every page load of a project."""
    try: js(FX_MUTE)
    except Exception: pass

def fx_pressed(n):
    for p in n.get("properties") or []:
        if p.get("name") == "pressed": return str((p.get("value") or {}).get("value")).lower()
    return None

def fx_agent_state():
    """One look at the composer: 'classic' (the "Settings trigger" chip is there), 'agent' (the Flow agent is on: its side
    panel or its bottom bar), or None (the page has neither yet)."""
    nodes = fx_ax(); named = lambda nm: [n for n in nodes if fx_name(n).lower() == nm.lower() and fx_role(n) == "button" and n.get("backendDOMNodeId")]
    if any(fx_pressed(n) == "true" for n in named("Flow agent")) or named("Agent settings"): return "agent"
    if named("Settings trigger"): return "classic"
    return None  # an unpressed toggle without the chip is a page still loading: wait for it

_PANEL_CLOSE_JS = "(()=>{const b=[...document.querySelectorAll('button')].find(b=>(b.innerText||'').trim().startsWith('right_panel_close')&&b.getBoundingClientRect().width>0);if(!b)return false;b.click();return true})()"

def fx_agent_wait(timeout):
    """fx_agent_state() polled until the page says 'classic' or 'agent' (None after `timeout`: still loading or redrawing)."""
    t0 = time.time()
    while True:
        st = fx_agent_state()
        if st or time.time() - t0 >= timeout: return st
        time.sleep(0.5)

def fx_agent_off(timeout=20, need_classic=True):
    """Flow, Nov 27 2026: a project can open with the Flow agent on (no "Settings trigger"; the prompt would go to a chat
    agent). Close its side panel by its own icon, then switch the "Flow agent" toggle off, and check the classic composer is
    back. Clicks nothing when the composer is already classic; never touches the agent's settings. Returns True when it
    changed something. need_classic=False (a recover: downloading a tile needs no composer) only closes the side panel and
    never raises for the agent. The toggle is clicked only on a fresh "pressed" read, so a slow redraw never turns the agent
    back on. A "Rights to use this image" dialog left open by an earlier upload (a reused tab) hides the page's controls: it is
    cancelled first, and one that stays open fails with the consent message (the owner's call), never "did not load"."""
    if fx_rights_dialog() and not fx_cancel_rights():
        raise RuntimeError(RIGHTS_OPEN)
    st = fx_agent_wait(timeout)
    if st is None:
        if not need_classic: return False
        raise RuntimeError("flow: the project page did not load")
    changed = False
    for _ in range(2):
        if st == "classic": return changed
        if js(_PANEL_CLOSE_JS):  # the side panel (found and clicked in one call, visible buttons only): back to the bottom bar
            changed = True
            _t0 = time.time()
            while time.time() - _t0 < 5:
                if any(fx_name(n).lower() == "flow agent" and fx_role(n) == "button" and n.get("backendDOMNodeId") for n in fx_ax()): break
                time.sleep(0.25)
        if not need_classic: return changed
        tog = [n for n in fx_ax() if fx_name(n).lower() == "flow agent" and fx_role(n) == "button" and n.get("backendDOMNodeId") and fx_pressed(n) == "true"]
        if tog: changed = True; fx_click_node(tog[0], pause=0.6)
        st = fx_agent_wait(10)  # until the page settles: the chip drawn, or the toggle still pressed
    if st == "classic": return changed
    raise RuntimeError("flow: the Flow agent is on and could not be turned off (no 'Settings trigger')" if st == "agent"
                       else "flow: the composer did not come back after the Flow agent was turned off (no 'Settings trigger')")

def fx_classic_or_die():
    """Right before a generate click: never submit to the Flow agent (its own model, aspect and output count, maybe credits).
    A missing chip (a redraw, a popover) is read once more before it fails, with its own message."""
    st = fx_agent_state()
    if st is None: time.sleep(1); st = fx_agent_state()
    if st == "agent": raise RuntimeError("flow: the Flow agent is on: nothing submitted")
    if st != "classic": raise RuntimeError("flow: no 'Settings trigger' on the page at the submit: nothing submitted")

def fx_open_project(url=None, name=None, need_classic=True):
    """Open the given Flow project, or make a new one (named `name`). Returns its URL. The Flow agent is turned off
    (need_classic=False, a recover: only its side panel is closed, see fx_agent_off)."""
    fx_flow_tab(); fx_front(); fx_mute()
    if url:
        changed = False
        if not (page_info().get("url") or "").startswith(url): goto_url(url); wait_for_load(); changed = True
        fx_front(); fx_agent_off(need_classic=need_classic)
        fx_mute()
        if changed: fx_hpause('page_settle_s')
        return url
    goto_url("https://flow.google.com/"); wait_for_load(); fx_front()
    # Dec 2026: Flow's redesigned homepage opens on the "Quick flows" tab (plus a "Welcome" tour with a "Skip" button)
    # and puts "New project" inside the "Projects" tab. Wait for either, switch tabs if needed, then click "New project".
    t0 = time.time()
    while time.time() - t0 < 20:
        if fx_find("New project", sub=True) or fx_find("Projects", role="tab"): break
        time.sleep(0.25)
    if not fx_find("New project", sub=True):
        if fx_find("Skip", role="button"): fx_click("Skip", role="button", pause=0.4, required=False)
        if fx_find("Projects", role="tab"):
            fx_click("Projects", role="tab", pause=0.8)
            if not fx_wait("New project", sub=True, timeout=6) and fx_find("Projects", role="tab"):
                fx_click("Projects", role="tab", pause=1.0)
                fx_wait("New project", sub=True, timeout=10)
        else:
            fx_wait("New project", sub=True, timeout=12)
    fx_click("New project", sub=True, role="button")
    t0 = time.time()
    while "/project/" not in (page_info().get("url") or "") and time.time() - t0 < 20: time.sleep(0.5)
    if "/project/" in (page_info().get("url") or ""): fx_agent_off(); fx_hpause('page_settle_s')
    u = page_info()["url"]
    if "/project/" not in u: raise RuntimeError(f"flow: could not create a project (at {u})")
    if name:  # the project title is the first text input on the project page
        try:
            js("(()=>{const i=document.querySelector('input');i.focus();i.select();})()"); fx_type_text(name); fx_key("Enter"); time.sleep(1)
        except Exception: pass
    return u

# ------------------------------------------------------------------ composer
def fx_clear_search():  # a leftover search filters the grid and steals focus from the prompt box
    if fx_find("Clear search input"): fx_click("Clear search input", pause=1)

def fx_reset_composer():
    fx_close_account_panel(); fx_key("Escape"); time.sleep(0.4); fx_clear_search()
    if fx_find("Clear prompt"): fx_click("Clear prompt", pause=0.8)  # drops the text, ingredients and frames of the last job

def fx_prompt_text(): return (js("(document.querySelector('.ProseMirror')||{}).innerText||''") or "").strip()

def fx_set_prompt(text):
    """Type into the prompt box and verify it arrived there (not in the search bar)."""
    fx_clear_search()
    for _ in range(3):
        if fx_hon():  # a person clicks into the prompt box first
            box = js("(()=>{const e=document.querySelector('.ProseMirror');if(!e)return null;const r=e.getBoundingClientRect();return [r.x+r.width/2,r.y+r.height/2];})()")
            if box:
                fx_click_point(box[0] + fx_hnum([-24, 24], 0), box[1] + fx_hnum([-5, 5], 0))
                time.sleep(max(0.05, fx_hnum(fx_hcfg().get('post_click_s'), .1)))
        js("(()=>{const e=document.querySelector('.ProseMirror');e.focus();const r=document.createRange();r.selectNodeContents(e);const s=getSelection();s.removeAllRanges();s.addRange(r);})()")
        if not js("!!(document.activeElement && document.activeElement.classList.contains('ProseMirror'))"): time.sleep(0.5); continue
        fx_key("Delete"); fx_hpause('prompt_focus_s'); fx_type_text(text); time.sleep(0.25)
        if fx_prompt_text().split() == text.split(): return True
    raise RuntimeError(f"flow: the prompt did not land in the prompt box (it holds {fx_prompt_text()[:60]!r})")

def fx_open_settings():
    """Open the settings panel (the model chip) and wait until its Image/Video radios exist."""
    for i in range(6):  # the first click after a popover closes is often swallowed: short waits, several tries
        if fx_find("Image", role="radio"): return
        if i: fx_key("Escape"); time.sleep(0.25)
        fx_click("Settings trigger", pause=0.1)
        if fx_wait("Image", role="radio", timeout=1.2): return
    raise RuntimeError("flow: the settings panel did not open")

def fx_pick_radio(name, sub=False):
    if not fx_checked(name): fx_click(name, sub=sub, role="radio", pause=0.3)

def fx_close_panel():
    """Escape until no settings popover (menu or panel) is left over the grid, so the collect can click tiles. Never raises."""
    try:
        for _ in range(3):
            if not [n for n in fx_ax() if fx_role(n) in ("menuitemradio", "menuitem") or (fx_role(n) == "radio" and fx_name(n) == "Image")]: return
            fx_key("Escape"); time.sleep(0.3)
    except Exception: pass

def fx_aspect_button():
    return [n for n in fx_ax() if fx_role(n) == "button" and fx_name(n).startswith("Aspect ratio") and n.get("backendDOMNodeId")]

def fx_aspect_one(wait=0.0):
    """The one "Aspect ratio: ..." button, waiting up to `wait` s for it (the panel may still be switching from Video); raises on none
    or on more than one (never guess which one is the settings panel's)."""
    t0 = time.time()
    while True:
        b = fx_aspect_button()
        if len(b) == 1 or time.time() - t0 >= wait: break
        time.sleep(0.3)
    if len(b) != 1: raise RuntimeError(f"flow: expected one 'Aspect ratio' button in the settings panel, found {len(b)}")
    return b[0]

def fx_pick_aspect(aspect, kind="Image"):
    """The aspect ratio in the open settings panel (Dec 9 2026). Video keeps radios named "9:16"; Image moved to a menu: one button
    "Aspect ratio: 9:16" opens menuitemradios named "9:16 Stories", "1:1 Profile", ... The control is chosen by kind, never "whatever
    exists" (a panel switching from Video still shows Video's radios). Image picks the item whose name is the ratio or starts with it
    plus a space, and both paths check the result; never a near miss."""
    def radio_pick():
        if not fx_wait(aspect, role="radio", timeout=3): raise RuntimeError(f"flow: no aspect ratio radio {aspect!r} in {kind} mode")
        fx_pick_radio(aspect)
        for _ in range(10):  # a slow redraw is not a failed pick: up to ~3 s
            if fx_checked(aspect): return
            time.sleep(0.3)
        raise RuntimeError(f"flow: could not set the aspect ratio {aspect!r}")
    if kind == "Video": return radio_pick()
    if fx_name(fx_aspect_one(wait=4)) == f"Aspect ratio: {aspect}": return  # no menu button: fail closed (never a radio guess for a still)
    want = lambda n: fx_role(n) == "menuitemradio" and (fx_name(n) == aspect or fx_name(n).startswith(aspect + " ")) and n.get("backendDOMNodeId")
    menu = lambda: [n for n in fx_ax() if fx_role(n) == "menuitemradio"]
    for i in range(4):  # the first click after a popover closes is often swallowed (as in fx_open_settings)
        if i: fx_open_settings()
        fx_click_node(fx_aspect_one(wait=2), pause=0.5)
        for _ in range(4):
            if menu(): break
            time.sleep(0.3)
        if menu(): break
    else: raise RuntimeError("flow: the aspect ratio menu did not open")
    item = [n for n in menu() if want(n)]
    if not item: fx_key("Escape"); raise RuntimeError(f"flow: the aspect ratio menu has no {aspect!r}")
    fx_click_node(item[0], pause=0.5)
    for _ in range(3):  # the menu must be gone before the next click (a count radio under an open popover is swallowed)
        if not menu(): break
        fx_key("Escape"); time.sleep(0.3)
    if menu(): raise RuntimeError("flow: the aspect ratio menu did not close")
    fx_open_settings()  # picking can close the menu, and with it the panel
    now = ""
    for _ in range(8):  # a slow redraw of the label is not a failed pick
        now = fx_name(fx_aspect_one(wait=2))
        if now == f"Aspect ratio: {aspect}": return
        time.sleep(0.3)
    raise RuntimeError(f"flow: could not set the aspect ratio {aspect!r} (the button reads {now!r})")

def fx_set_length(secs):
    """Omni 1.2's Length slider (an unnamed range input next to the ".duration-slider-value" label, steps 0-12 = 3-15 s):
    focus it, Home, then one ArrowRight per second over 3; checks the label reads "<secs> sec"."""
    sl = [n for n in fx_ax() if fx_role(n) == "slider" and fx_name(n) == "Length" and n.get("backendDOMNodeId")]
    if not sl: raise RuntimeError("flow: no length radios and no Length slider in the settings panel")
    want = max(3, min(15, int(secs))); fx_click_node(sl[0], pause=0.3)
    def key(k, c):
        cdp("Input.dispatchKeyEvent", type="keyDown", key=k, code=k, windowsVirtualKeyCode=c); cdp("Input.dispatchKeyEvent", type="keyUp", key=k, code=k, windowsVirtualKeyCode=c)
    key("Home", 36); time.sleep(0.3)
    for _ in range(want - 3): key("ArrowRight", 39); time.sleep(0.12)
    time.sleep(0.4); got = (js("(document.querySelector('.duration-slider-value')||{}).innerText") or "").strip()
    if got != f"{want} sec": raise RuntimeError(f"flow: the Length slider reads {got!r}, not '{want} sec'")

def fx_settings(kind, model, aspect="9:16", count="x1", mode=None, duration=None, resolution=None):
    """kind 'Image' | 'Video'; mode 'Frames' | 'Ingredients' (video); model = menu text, e.g. 'Nano Banana Pro', 'Omni 1.1 Flash'.
    Only clicks what is not already selected (most jobs in a batch share the settings)."""
    fx_open_settings()
    fx_pick_radio(kind)
    if mode: fx_wait(mode, role="radio", timeout=3); fx_pick_radio(mode)
    if kind == "Image": picked = fx_pick_model(model)  # stills: exact label (Dec 9 2026); Video keeps its own pick below, unchanged
    elif model not in fx_model_now():
        fx_click("Select model family")
        fx_wait(model, sub=True, role="menuitem", timeout=4)
        fx_click(model, sub=True, role="menuitem", pause=0.4)
        fx_open_settings()  # picking a model can close the panel
    fx_pick_aspect(aspect, kind)
    if kind == "Image": fx_pick_1k(model)
    fx_pick_radio(count)
    if duration and fx_find(f"{int(duration)}s", role="radio"): fx_pick_radio(f"{int(duration)}s")
    elif duration: fx_set_length(int(duration))  # Omni 1.2 on Flow (Nov 18 2026): a "Length" slider, 3-15 s, instead of 4/6/8/10 s radios
    if resolution: fx_pick_radio(resolution, sub=True)
    if kind == "Image":
        if fx_model_label(fx_model_now()) != picked: raise RuntimeError(f"flow: could not select the model {model!r}")
        fx_image_free_check(model)
    elif model not in fx_model_now(): raise RuntimeError(f"flow: could not select the model {model!r}")
    cost = [fx_name(n) for n in fx_ax() if re.fullmatch(r"\d+ credits?", fx_name(n))]
    fx_key("Escape"); time.sleep(0.2)
    chip = [fx_name(n) for n in fx_find("Settings trigger")]
    return {"cost": cost[0] if cost else None, "chip": chip}

def fx_omni_scan(known=()):
    """The model menu, and for each Omni model not in `known` the credit label at each length. Reads and picks settings only: never a prompt, never
    a generate click (docs/OMNI.md). The next job sets its own model and length."""
    fx_open_settings(); fx_pick_radio("Video"); fx_wait("Frames", role="radio", timeout=3); fx_pick_radio("x1")  # the label is per generation: x2 would read double
    fx_click("Select model family"); time.sleep(1.0)
    menu = [fx_name(n).split("\n")[0].strip() for n in fx_ax() if fx_role(n) == "menuitem"]
    fx_key("Escape"); time.sleep(0.4); seen = {}
    for model in [m for m in menu if "Omni" in m and m not in known]:
        fx_open_settings()
        if model not in fx_model_now():
            fx_click("Select model family"); fx_wait(model, sub=True, role="menuitem", timeout=4)
            fx_click(model, sub=True, role="menuitem", pause=0.6); fx_open_settings()
        fx_pick_radio("720p", sub=True); time.sleep(0.3)  # the table in the config is the 720p one
        credits = {}
        for r in [fx_name(n) for n in fx_ax() if fx_role(n) == "radio" and re.fullmatch(r"\d+s", fx_name(n))]:
            fx_pick_radio(r); time.sleep(0.4)
            c = [fx_name(n) for n in fx_ax() if re.fullmatch(r"\d+ credits?", fx_name(n))]
            if c: credits[r[:-1]] = int(c[0].split()[0])
        seen[model] = {"credits": credits}
        fx_key("Escape"); time.sleep(0.3)
    fx_key("Escape")
    return {"menu": menu, "seen": seen}

# ------------------------------------------------------------------ media
# owner, Nov 11 2026: "when downloading clips from flow, always upscale them to 1080p": video downloads prefer Flow's 1080p option
def fx_options(): return [n for n in fx_ax() if fx_role(n) == "option"]

def fx_rights_dialog():
    """Flow, Nov 27 2026: an upload can open a "Rights to use this image" dialog (Cancel | I agree): the uploader confirms the
    rights to the file and Google's Prohibited Use Policy. Accepting it is the owner's decision, so the driver never clicks
    "I agree"; it only sees the dialog and stops."""
    return any(fx_role(n) in ("dialog", "heading", "alertdialog") and fx_name(n).startswith("Rights to use") for n in fx_ax())

RIGHTS_OPEN = ("flow: Flow's 'Rights to use this image' dialog is open and could not be cancelled: the owner's call, "
               "nothing submitted; see docs/FLOW.md 'Rights to use this image'")

def fx_cancel_rights():
    """Click "Cancel" inside the "Rights to use this image" dialog only (never another Cancel on the page, never the agree button),
    then read the page again. True when the dialog is gone."""
    nodes = fx_ax(); by = {n.get("nodeId"): n for n in nodes}; up = {}
    for n in nodes:
        for c in n.get("childIds") or []: up[c] = n.get("nodeId")
    def box(n):  # the dialog a node sits in (itself included), or None
        for _ in range(80):
            if n is None: return None
            if fx_role(n) in ("dialog", "alertdialog"): return n.get("nodeId")
            n = by.get(n.get("parentId") or up.get(n.get("nodeId")))
        return None
    rights = {box(n) for n in nodes if fx_role(n) in ("dialog", "heading", "alertdialog") and fx_name(n).startswith("Rights to use")} - {None}
    btn = [n for n in nodes if fx_role(n) == "button" and fx_name(n) == "Cancel" and n.get("backendDOMNodeId") and box(n) in rights]
    if btn: fx_click_node(btn[0], pause=0.6)
    return not fx_rights_dialog()

def fx_pick_asset(path, opener):
    """Open the asset picker with `opener` (a control name: "Add ingredients to the prompt box", "Start", "End"),
    upload `path` unless an asset with its exact file name is already in the project, then select it.
    Returns the picker still open only for ingredients (the caller clicks "Add to prompt")."""
    base = os.path.basename(path)
    for _ in range(3):
        fx_key("Escape"); time.sleep(0.2)
        fx_click(opener, role="button", pause=0.1)
        if fx_wait("Upload media", sub=True, timeout=5): break
    else: raise RuntimeError(f"flow: the asset picker did not open from {opener!r}")
    have = [n for n in fx_options() if fx_name(n).startswith(base)]
    if not have:
        if guard_consent_state():  # tools/flowguard.py: the upload hold began while this job was queued or running (nothing uploaded)
            fx_key("Escape"); raise RuntimeError("Flow guard: uploads are held: Flow asks to agree to 'Rights to use this image' (the owner's call); nothing uploaded")
        cdp("Page.enable"); cdp("Page.setInterceptFileChooserDialog", enabled=True); drain_events()
        fx_click("Upload media", sub=True, pause=0.2)
        ev = []
        for _ in range(15):
            ev = [e for e in drain_events() if e.get("method") == "Page.fileChooserOpened"]
            if ev: break
            time.sleep(0.2)
        if not ev: raise RuntimeError("flow: the upload dialog did not open")
        cdp("DOM.setFileInputFiles", files=[path], backendNodeId=ev[0]["params"]["backendNodeId"])
        t0 = time.time()
        while time.time() - t0 < 120:
            if fx_rights_dialog():  # Nov 27 2026: an agreement only the owner gives; cancelled here, never accepted by the driver
                gone = fx_cancel_rights()
                cdp("Page.setInterceptFileChooserDialog", enabled=False)
                raise RuntimeError(f"flow: Flow asks to agree to 'Rights to use this image' before an upload: the owner's call, "
                                   f"{'cancelled, not agreed' if gone else 'the dialog could not be cancelled and is still open'} ({base}); "
                                   f"see docs/FLOW.md 'Rights to use this image'")
            have = [n for n in fx_options() if fx_name(n).startswith(base)]
            if have and not any(fx_name(n).startswith("Uploading") for n in fx_options()): break
            time.sleep(0.7)
        else: raise RuntimeError(f"flow: upload of {base} did not finish")
        cdp("Page.setInterceptFileChooserDialog", enabled=False)
    fx_click_node(have[0], pause=0.6)
    if opener in ("Start", "End"):  # the frame picker ("Select a frame image") only previews: confirm with "Add to prompt"
        for _ in range(20):
            if fx_click("Add to prompt", role="button", pause=0.8, required=False): break
            time.sleep(0.3)
        for _ in range(16):
            if not fx_find(opener, role="button"): return  # the empty slot button is replaced by the image
            time.sleep(0.25)
        raise RuntimeError(f"flow: the {opener.lower()} frame did not attach ({base})")

def fx_add_ingredient(path):
    """Picking an asset in the "+" picker adds it to the prompt as an ingredient chip (some layouts show an
    "Add to prompt" button first). Verified by the chip count going up."""
    n0 = len(fx_find("Ingredient image", role="image"))
    fx_pick_asset(path, "Add ingredients to the prompt box")
    for i in range(24):  # the chip can take a few seconds to draw (slower in the off-screen background Chrome)
        if len(fx_find("Ingredient image", role="image")) > n0: break
        if i == 8: fx_click("Add to prompt", role="button", pause=0.5, required=False)
        time.sleep(0.25)
    if len(fx_find("Ingredient image", role="image")) <= n0: raise RuntimeError(f"flow: {os.path.basename(path)} was not added to the prompt")
    fx_key("Escape"); time.sleep(0.2)

# ------------------------------------------------------------------ generate + collect
# One key per tile (Oct 31 2026): a clip is ".../asb/<token>" as its thumbnail <img> and ".../asb/<token>=mm,22,15" as a <video>,
# and a tile flips between the two while the grid redraws: with the suffix in the key an old clip looked new and a waiting job
# downloaded it as its own result (a take came back as an earlier take's clip). The suffix is dropped everywhere.
# One key per image tile too (Nov 9 2026): a tile just added (an uploaded reference, a fresh result) is drawn for a moment
# as a plain flow-content.google/image/<uuid> <img> with no data-media-id, then gets its media id (the same uuid). Keyed
# both ways, it counted twice in the tiles before a submit, so the result never made the count go up: fx_generate filed
# every finished still as "Flow re-linked an old tile" and waited out its timeout (ledgerline-hotseat s1/s3; recover worked).
# A flow-content image URL is keyed by its uuid, the same as the media id (tools/flowgen.py key_id does the same on recover).
_K = r"""var __flowKey=s=>{s=(s||'').split('?')[0];const m=s.match(/^https:\/\/flow-content\.google\/image\/([0-9a-f-]{36})$/);return m?m[1]:s.replace(/^(https:\/\/flow\.google\.com\/asb\/[^=?]+)=.*$/,'$1')};"""
def _kid(k):
    k = (k or '').split('?')[0]
    m = re.match(r'https://flow-content\.google/image/([0-9a-f-]{36})$', k)
    if m: return m.group(1)
    m = re.match(r'(https://flow\.google\.com/asb/[^=?]+)=', k)
    return m.group(1) if m else k

def fx_media():
    """Every result tile currently on the page: {key, kind, src}. key = the image tile's data-media-id (a stable id, the same
    after a reload), else the image/video src (unique per output)."""
    return js(_K + """[...document.querySelectorAll('img,video')].filter(e=>{const s=e.currentSrc||e.src||'';return e.hasAttribute('data-media-id')||s.includes('flow-content')||e.tagName=='VIDEO'||/video/i.test(e.alt||'')})
      .map(e=>({key:e.getAttribute('data-media-id')||__flowKey(e.currentSrc||e.src||e.poster||''), kind:(e.tagName=='VIDEO'||/video/i.test(e.alt||''))?'video':'image', alt:e.alt||'', w:e.naturalWidth||e.videoWidth||0}))""") or []
    # Oct 7 2026: Flow now shows a finished clip as an <img alt="Generated video thumbnail">, not a <video>: without the alt test the job waited 25 min for a clip that was done in 1
    # Oct 17 2026: a tile drawn after a page load is served from flow.google.com/asb/... (not flow-content): image tiles are
    # now keyed by their data-media-id (the uuid in a flow-content URL). Video tiles have no media id: their keys are unchanged.
    # Oct 31 2026: a finished clip's thumbnail <img alt="Generated video thumbnail"> is served from /asb/ too, with no media id, so the
    # filter above dropped it and every Omni job waited out its timeout (2250 s) for a clip done in a few minutes: alt "video" counts.

_SCROLL_JS = """(d=>{let n=0;[...document.querySelectorAll('*')].forEach(e=>{const st=getComputedStyle(e);if(e.scrollHeight>e.clientHeight+50&&/(auto|scroll)/.test(st.overflowY)){e.scrollTop=d===null?0:e.scrollTop+d;n++}});if(d===null)window.scrollTo(0,0);else window.scrollBy(0,d);return n})(%s)"""

def fx_all_media(max_steps=40):
    """Every result tile in the project as {key: kind}, not just the tiles drawn on screen: Flow's grid only renders the
    visible tiles, so a tile scrolled out of view looked "new" when it came back and was downloaded as the fresh result
    (halden, Oct 13 2026: 6 of 8 clips were old tiles). Scrolls the grid to the bottom and back to the top."""
    seen = {}; last = -1; same = 0
    for _ in range(max_steps):
        for m in fx_media():
            if m["key"]: seen.setdefault(m["key"], m["kind"])
        if len(seen) == last: same += 1
        else: same = 0
        if same >= 3: break
        last = len(seen); js(_SCROLL_JS % "700"); time.sleep(0.6)
    js(_SCROLL_JS % "null"); time.sleep(0.6)
    return seen

def fx_all_keys(max_steps=40):
    """Every result key in the project (fx_all_media)."""
    return set(fx_all_media(max_steps))

def _lines(txt):
    """The page's text lines with their counts (collections.Counter)."""
    from collections import Counter
    return Counter(txt.splitlines())

def _new_lines(txt, before):
    """Lines that appear more often now than in `before` (a _lines count): a second identical "Failed ... Unable to
    generate" message under a new tile is new, though a set difference would call it old."""
    now = _lines(txt)
    return [l for l in now if now[l] > before.get(l, 0)]

def fx_generate(task_file=None, timeout=600, want="image"):
    """Click generate, then wait for a new tile of kind `want`. Writes task_file the moment the job is submitted (the
    job script then never retries it: no double spend). Returns the new tile key.
    Every browser read happens BEFORE the click, and a "submitting" marker (no tile list: ad.flow_task_safe says no, so it
    stops for a person) is on disk before it: a driver that dies or hangs between the click and the full .task can never
    pass for "failed before submit" and be generated (and charged) again by an automatic retry (F1 review R1)."""
    allb = fx_all_media(); before = {_kid(k) for k in allb}
    n0 = sum(1 for v in allb.values() if v == want)  # tiles of this kind at the submit: the result is one MORE, never an old tile under a new link
    txt0 = _lines(fx_text())  # counted: a refusal worded like one already on the page is still new (Nov 4 2026: 4 refused Omni takes each waited out 2250 s)
    p0 = norm(fx_prompt_text())[:40]  # this job's own tile: its label / text holds the prompt (a failed tile has no media id)
    sub = {"t": time.time(), "url": page_info()["url"], "kind": want}
    fx_classic_or_die()  # nothing clicked, no marker: the prompt never goes to the Flow agent (Nov 27 2026); before the find, so no stale node
    btn = fx_find("Start generation")
    if not btn: raise RuntimeError("flow: no control named 'Start generation' on the page")  # nothing clicked, no marker: safe to run again
    guard_gate()  # the Flow guard (tools/flowguard.py): a pause or a rolling cap stops here, nothing clicked, no marker
    if task_file:
        os.makedirs(os.path.dirname(os.path.abspath(task_file)), exist_ok=True)
        open(task_file, "w").write(json.dumps({**sub, "state": "submitting"}))
    fx_click_node(btn[0], 0.5)
    guard_note_submit(want, out=os.path.basename(task_file or "")[:-5] or None)
    def note():  # the tiles before the submit: tools/flowgen.py --recover tells this job's own tile by them (Oct 17 2026)
        if task_file: open(task_file, "w").write(json.dumps({**sub, "before": sorted(before)}))
    note()
    t0 = time.time(); started = False
    while time.time() - t0 < timeout:
        guard_beat("generate", os.path.basename(task_file or "")[:-5] or None, throttle=10)
        fx_front()
        new = [m for m in fx_media() if m["key"] and m["key"] not in before and m["kind"] == want]
        if new and started:  # only after the job visibly started: a tile that is merely scrolled back into view is never the result
            time.sleep(0.8)
            if sum(1 for v in fx_all_media().values() if v == want) > n0: return new[0]["key"]
            before |= {m["key"] for m in new}; note(); continue  # as many tiles as at the submit: Flow re-linked an old clip (Oct 31 2026), not ours
        if new and not started: before |= {m["key"] for m in new}; note()  # an old tile scrolled into view: never this job's result
        if not started:
            started = bool(re.search(r"\b\d{1,3}%", fx_text())) or not fx_prompt_text()  # a progress tile, or the prompt box was taken
            if not started and time.time() - t0 > 45:
                if task_file and os.path.exists(task_file): os.remove(task_file)  # nothing was submitted: safe to run again
                raise RuntimeError("flow: the generation did not start (no progress after 45 s; nothing was charged)")
        # "unusual activity" (Nov 9 2026): Flow prints the flag on its own line under a bare "Failed"; matched alone, the guard got
        # "Failed", never saw the flag, never paused, and the job script retried each still 3 times through the flag (15 refused).
        bad = [l for l in _new_lines(fx_text(), txt0) if re.search(r"(?i)fail|couldn.t|went wrong|violat|policy|try again|not able|unable|unusual activity", l)]
        if bad:
            guard_note_failure(" | ".join(bad)[:300], out=os.path.basename(task_file or "")[:-5] or None)
            raise RuntimeError("flow: generation failed: " + " | ".join(bad)[:300])
        if started and p0:  # the tile of this prompt says Failed, even when its message adds no new line (an older failed tile scrolled out: L_GUS1, Nov 4 2026)
            mine = next((g for g in fx_grid()[:4] if p0 in norm(g.get("label")) or p0 in norm(g.get("txt"))), None)
            if mine and mine["state"] == "failed":
                why = norm(mine.get("txt")).replace(norm(mine.get("label")), "")[:300]
                guard_note_failure(why, out=os.path.basename(task_file or "")[:-5] or None)
                raise RuntimeError("flow: generation failed: " + why)
        time.sleep(1.0)
    raise RuntimeError(f"flow: no result after {timeout}s (it may still finish in Flow: check the project before running again)")

def fx_tile_node(key):
    """Centre of the tile whose key (fx_media: media id, else src) is `key`, scrolled into view."""
    key = _kid(key)
    find = _K + f"""(()=>{{const els=[...document.querySelectorAll('img,video')];const e=els.find(x=>x.getAttribute('data-media-id')=={json.dumps(key)}||__flowKey(x.currentSrc||x.src||x.poster||'')=={json.dumps(key)});
      if(!e)return null;e.scrollIntoView({{block:'center'}});const r=e.getBoundingClientRect();return [r.x+r.width/2,r.y+r.height/2];}})()"""
    idx = js(find)
    if not idx:  # not drawn: scroll the grid until it is
        js(_SCROLL_JS % "null"); time.sleep(0.6)
        for _ in range(40):
            idx = js(find)
            if idx: time.sleep(0.5); break
            js(_SCROLL_JS % "700"); time.sleep(0.6)
    if not idx: raise RuntimeError("flow: the new tile is not on the page")
    return idx

def fx_download(key, dl_dir, prefer=("2K", "1K"), timeout=240):
    """Right-click the tile -> Download -> the first available option in `prefer`; the file lands in dl_dir."""
    os.makedirs(dl_dir, exist_ok=True)
    before = set(glob.glob(os.path.join(dl_dir, "*")))
    cdp("Browser.setDownloadBehavior", behavior="allow", downloadPath=dl_dir, eventsEnabled=True)
    try:
        x, y = fx_tile_node(key); time.sleep(0.3)
        cdp("Input.dispatchMouseEvent", type="mouseMoved", x=x, y=y)
        cdp("Input.dispatchMouseEvent", type="mousePressed", x=x, y=y, button="right", clickCount=1)
        cdp("Input.dispatchMouseEvent", type="mouseReleased", x=x, y=y, button="right", clickCount=1)
        d = fx_wait("Download", role="menuitem", timeout=4)
        if not d: raise RuntimeError("flow: no Download item in the tile menu")
        # The Download submenu can open slowly (Nov 18 2026, Mac headless Flow: a 0.2 s hover + 3 s poll missed it on stills
        # and a paid Omni take; a 1.5 s hover opened it). Hover, poll; then hover again longer, then click the item, before giving up.
        items = []
        for how, pause in (("hover", 0.2), ("hover", 1.5), ("click", 1.0)):
            if how == "hover": fx_hover(d[0], pause)
            else: fx_click_node(d[0], pause=pause)
            for _ in range(12):
                items = [n for n in fx_ax() if fx_role(n) == "menuitem" and n.get("backendDOMNodeId")]
                if any(fx_name(n).startswith(p) for p in prefer for n in items): break
                time.sleep(0.25)
            else: continue
            break
        names = [fx_name(n) for n in items]
        pick = next((n for p in prefer for n in items if fx_name(n).startswith(p)), None)
        if not pick: raise RuntimeError(f"flow: none of {prefer} in the download menu ({names})")
        chosen = fx_name(pick); fx_click_node(pick, pause=0.3)
        t0 = time.time()
        while time.time() - t0 < timeout:
            fs = [f for f in set(glob.glob(os.path.join(dl_dir, "*"))) - before if not f.endswith((".crdownload", ".tmp"))]
            if fs and os.path.getsize(fs[0]) > 0: time.sleep(0.5); return {"file": fs[0], "option": chosen, "menu": names}
            time.sleep(0.7)
        raise RuntimeError(f"flow: the download ({chosen}) did not arrive in {timeout}s")
    finally:
        try: cdp("Browser.setDownloadBehavior", behavior="default")
        except Exception: pass
        fx_key("Escape")

def fx_close_account_panel():
    """The Google account panel (holds "Sign out of all accounts") ignores Escape and blocks right-clicks: close it
    with its own Close button and make sure it is gone."""
    for _ in range(3):
        if "Google Flow credits" not in fx_text(): return
        if not fx_click("Close account panel", role="button", pause=0.5, required=False): fx_key("Escape"); time.sleep(0.4)
    if "Google Flow credits" in fx_text(): raise RuntimeError("flow: the Google account panel did not close")

def parse_credits(text):
    """The account panel's balances (Oct 31 2026): {"flow": the plan's "N Google Flow credits" (daily / monthly), "ai": "N AI
    credits" (the owner's backup: "Used when you're out of Google Flow credits"), "resets": when the Flow credits reset
    ("17 Nov at 14:43")}; None where the panel does not show it."""
    num = lambda m: int(m.group(1).replace(",", "")) if m else None
    r = re.search(r"Resets ([^\n]+)", text or "")
    return {"flow": num(re.search(r"([\d,]+) Google Flow credits", text or "")), "ai": num(re.search(r"([\d,]+) AI credits", text or "")),
            "resets": r.group(1).strip() if r else None}

def fx_credits():
    """Both balances from the account panel (the profile picture at top right; parse_credits); the panel is closed again after."""
    try:
        fx_close_account_panel()
        fx_click("Account details", pause=0.2)
        for _ in range(12):
            if "Google Flow credits" in fx_text(): break
            time.sleep(0.25)
        time.sleep(0.3)  # the AI credits row draws a moment after the Flow credits
        return parse_credits(fx_text())
    except Exception: return parse_credits("")
    finally: fx_close_account_panel()

def fx_balance():
    """The plan's Flow credits alone (fx_credits()["flow"])."""
    return fx_credits()["flow"]

# ------------------------------------------------------------------ one job
def fx_job(j):
    """j: kind ('image' | 'video'), prompt, model, aspect, refs (ingredient files), start, end (frame files),
    duration, resolution, project_url, project_name, dl_dir, task_file, timeout, prefer (download options), recover.
    Returns {file, option, project_url, cost, balance_before, balance_after, timings, secs}. The window state is
    restored by tools/flowgen.py (pinned)."""
    fx_flow_tab()
    return _fx_job(j)

def _fx_job(j):
    T = [("start", time.time())]
    def mark(step): T.append((step, time.time())); guard_beat(step, os.path.basename(j.get("task_file") or "")[:-5] or None)
    fx_front()
    url = fx_open_project(j.get("project_url"), j.get("project_name"), need_classic=not (j.get("recover") or j.get("recover_list")))  # a recover only downloads a tile
    fx_front(); fx_reset_composer(); mark("project")
    video = j["kind"] == "video"
    if j.get("recover_list"):  # tools/flowgen.py picks the pending clip's own tile from this list (pick_recover): nothing downloaded here
        return {"media": fx_all_media(), "project_url": url}
    c0 = fx_credits() if video else {}; bal0 = c0.get("flow")  # stills cost 0 credits: skip the account panel (2 opens per job)
    if j.get("recover"):  # recover_key: the tile flowgen picked by the .task's tile list; else the newest tile (an older .task, by hand only)
        key = j.get("recover_key") or next((m["key"] for m in fx_media() if m["kind"] == ("video" if video else "image") and m["key"]), None)
        if not key: raise RuntimeError("flow: nothing to recover in this project")
        got = fx_download(key, j["dl_dir"], tuple(j.get("prefer") or (("1080p", "720p", "Original") if video else ("2K", "1K"))))
        return {**got, "key": key, "project_url": url, "cost": None, "chip": None, "balance_before": bal0, "balance_after": bal0,
                "credits_before": c0, "credits_after": c0}
    mode = ("Frames" if (j.get("start") or not j.get("refs")) else "Ingredients") if video else None
    st = fx_settings("Video" if video else "Image", j["model"], j.get("aspect", "9:16"), "x1", mode, j.get("duration") if video else None, j.get("resolution") if video else None)
    mark("settings")
    if video and mode == "Frames":
        if j.get("start"): fx_pick_asset(j["start"], "Start")
        if j.get("end"): fx_pick_asset(j["end"], "End")
    for r in j.get("refs") or []: fx_add_ingredient(r)
    mark("uploads")
    fx_set_prompt(j["prompt"]); mark("prompt")
    key = fx_generate(j.get("task_file"), int(j.get("timeout", 600)), "video" if video else "image"); mark("generate")
    got = fx_download(key, j["dl_dir"], tuple(j.get("prefer") or (("1080p", "720p", "Original") if video else ("2K", "1K")))); mark("download")
    fx_reset_composer()
    c1 = fx_credits() if video else {}; bal1 = c1.get("flow"); mark("done")
    steps = {T[i][0]: round(T[i][1] - T[i - 1][1], 1) for i in range(1, len(T))}
    return {**got, "key": key, "project_url": url, "cost": st["cost"], "chip": st["chip"], "balance_before": bal0, "balance_after": bal1,
            "credits_before": c0, "credits_after": c1, "timings": steps, "secs": round(T[-1][1] - T[0][1], 1)}

# ------------------------------------------------------------------ several stills at once (tools/flowgen.py images, Oct 17 2026)
_GRID_JS = _K + r"""[...document.querySelectorAll('flow-grid-tile-container')].map(c=>{const m=c.querySelector('[data-media-id]');const e=c.querySelector('img,video');
  const src=e?__flowKey(e.currentSrc||e.src||e.poster||''):'';
  return {id:m?m.getAttribute('data-media-id'):(src||null), label:c.getAttribute('aria-label')||'', txt:(c.innerText||'').replace(/\s+/g,' ').trim().slice(0,400)}})"""

def fx_grid():
    """The drawn tiles of the project grid, top-first (= newest first): [{id, label, txt, state}] (flow_map.tile_state)."""
    return [{**t, "state": tile_state(t)} for t in (js(_GRID_JS) or [])]

def fx_grid_keys(max_steps=40):
    """Every tile key in the project (the grid draws only what is on screen: scroll it all, then back to the top)."""
    seen = set(); last = -1; same = 0
    for _ in range(max_steps):
        seen |= {t["id"] for t in fx_grid() if t["id"]}
        same = same + 1 if len(seen) == last else 0
        if same >= 3: break
        last = len(seen); js(_SCROLL_JS % "700"); time.sleep(0.6)
    js(_SCROLL_JS % "null"); time.sleep(0.6)
    return seen

def fx_chips(): return len(fx_find("Ingredient image", role="image"))

def fx_batch(b):
    """Several Nano Banana stills, or Omni takes (job "kind": "video", with "start", "duration", "resolution"; Nov 4 2026), in one
    Flow project, generating at the same time (at most b["parallel"] at once).
    b: project_url, project_name, parallel, timeout (s per still), credits (read both balances before and after: Omni takes), jobs
    [{out, prompt, model, aspect, refs, prefer, dl_dir, task_file}]. Every reference is uploaded first (an upload adds a tile to the grid too), then each prompt is typed and
    submitted; its tile must appear at the top of the grid before the next one goes (flow_map.assign). Each still is
    downloaded as soon as its tile is done and announced on a FLOWDONE line, so tools/flowgen.py keeps it even if this run
    dies later. Stops submitting at the first surprise; what is not done is reported, and its own job line makes it.
    A flag or a usage limit (tools/flowguard.py) stops the submits at once; what is already generating is still collected.
    Returns {project_url, failed: {index: why}, stopped, submitted, secs, credits_before, credits_after}."""
    t_start = time.time(); halt = [None]; c0 = {}
    fx_flow_tab(); fx_front()
    url = fx_open_project(b.get("project_url"), b.get("project_name")); fx_front(); fx_reset_composer()
    if b.get("credits"): c0 = fx_credits()
    jobs = b["jobs"]; K = max(1, int(b.get("parallel", 4))); T = int(b.get("timeout", 600)); failed = {}
    uploads = {os.path.basename(r) for j in jobs for r in j.get("refs") or []}
    if uploads: fx_settings("Image", jobs[0]["model"], jobs[0].get("aspect", "9:16"), "x1")  # a new project opens in Video / Frames mode: no "+" until Image is picked (Nov 4 2026)
    for r in sorted({r for j in jobs for r in j.get("refs") or []}): fx_add_ingredient(r)  # every upload now, none between submits
    uploads |= {os.path.basename(j["start"]) for j in jobs if j.get("start")}  # an Omni take's start frame: uploaded by its own submit, its tile is no result
    fx_reset_composer(); js(_SCROLL_JS % "null"); time.sleep(0.6)
    if fx_chips(): raise RuntimeError("flow batch: the prompt box kept its references after Clear prompt: the stills go one by one")
    busy = [t for t in fx_grid() if t["state"] != "done" and t["label"] not in uploads]
    if busy: raise RuntimeError(f"flow batch: {len(busy)} tile(s) of this project are still generating or failed: the stills go one by one")
    before = fx_grid_keys(); txt0 = _lines(fx_text())
    subs = []; at = {}; inflight = []; stop = None; odd = [0]
    def prompts(skip=None): return [jobs[i]["prompt"] for i in subs if i != skip]
    def bad_text():  # an error message new on the page (not text of our own prompts)
        bad = [l for l in _new_lines(fx_text(), txt0) if FAIL.search(l) and not any(norm(l) in norm(j["prompt"]) for j in jobs)]
        return " | ".join(bad)[:300] if bad else None
    def collect():
        """One look at the grid: download every finished tile of ours, note failed and overdue ones."""
        guard_beat("batch", f"{len(subs)} of {len(jobs)} submitted", throttle=10)
        fx_front(); js(_SCROLL_JS % "null"); time.sleep(0.3)
        m, why = assign(fx_grid(), prompts(), before, uploads)
        if m is None:  # e.g. a tile mid-redraw: look again; a lasting mismatch stops the batch
            odd[0] += 1
            if odd[0] >= 8: raise RuntimeError(f"flow batch: cannot tell the tiles apart ({why})")
            return
        odd[0] = 0
        for k, t in sorted(m.items()):
            i = subs[k]
            if i not in inflight: continue
            if t["state"] == "done":
                time.sleep(0.8)
                got = fx_download(t["id"], jobs[i]["dl_dir"], tuple(jobs[i].get("prefer") or (("1080p", "720p", "Original") if jobs[i].get("kind") == "video" else ("1K", "2K"))))
                inflight.remove(i)
                print("FLOWDONE " + json.dumps({"i": i, **got, "key": t["id"], "secs": round(time.time() - at[i], 1), "project_url": url}), flush=True)
            elif t["state"] == "failed":
                inflight.remove(i); failed[i] = "Flow failed it: " + norm(t.get("txt"))[:160]
                cls, _ = guard_note_failure(failed[i], out=os.path.basename(jobs[i].get("task_file") or "")[:-5] or None)
                if cls in ("flag", "limit"): halt[0] = "Flow guard: " + failed[i]
            elif time.time() - at[i] > T:
                inflight.remove(i); failed[i] = f"no result after {T}s (it may still finish in Flow)"
    try:
        for i, j in enumerate(jobs):
            while len(inflight) >= K: collect(); time.sleep(1.2)
            if halt[0]: stop = halt[0]; break
            guard_beat("batch", f"{len(subs)} of {len(jobs)} submitted", throttle=10)
            fx_reset_composer()
            if fx_chips(): stop = "the prompt box kept the last still's references"; break
            if j.get("kind") == "video":  # an Omni take (tools/flowgen.py videos, Nov 4 2026): its settings and its start frame, then the prompt
                try: fx_settings("Video", j["model"], j.get("aspect", "9:16"), "x1", "Frames", j.get("duration"), j.get("resolution"))
                except RuntimeError as e: stop = str(e); fx_close_panel(); break  # a settings failure stops the submits; what is generating (paid) is still collected
                if j.get("start"):
                    try: fx_pick_asset(j["start"], "Start")
                    except RuntimeError as e: stop = str(e); break  # an upload hold or the rights dialog: stop the submits, still collect what is generating (paid)
            else:
                try: fx_settings("Image", j["model"], j.get("aspect", "9:16"), "x1")
                except RuntimeError as e: stop = str(e); fx_close_panel(); break
                for r in j.get("refs") or []: fx_add_ingredient(r)
                if fx_chips() != len(j.get("refs") or []): stop = f"still {i + 1}: {fx_chips()} references in the prompt box, wanted {len(j.get('refs') or [])}"; break
            fx_set_prompt(j["prompt"])
            try: fx_classic_or_die()  # never a submit to the Flow agent (Nov 27 2026); before the find, so no stale node
            except RuntimeError as e: stop = str(e).removeprefix("flow: "); break
            btn = fx_find("Start generation")
            if not btn: stop = "no control named 'Start generation' on the page"; break  # nothing clicked: its own job line makes it
            try: guard_gate()  # the Flow guard: a pause or a rolling cap stops the submits, what is generating is still collected
            except RuntimeError as e: stop = str(e); break
            tf = j.get("task_file"); sub = {"t": time.time(), "url": page_info()["url"], "kind": j.get("kind", "image"), "batch": len(subs)}
            if tf: open(tf, "w").write(json.dumps({**sub, "state": "submitting"}))
            fx_click_node(btn[0], 0.5)
            guard_note_submit(j.get("kind", "image"), out=j.get("out"))
            if tf: open(tf, "w").write(json.dumps({**sub, "before": sorted(before)}))
            subs.append(i); at[i] = time.time(); inflight.append(i)
            t0 = time.time(); m = None; why = None
            while time.time() - t0 < 45:  # its tile at the top of the grid, labelled with its prompt, before the next submit
                m, why = assign(fx_grid(), prompts(), before, uploads)
                if m is not None: break
                err = bad_text()
                if err:
                    why = err; cls, _ = guard_note_failure(err, out=j.get("out"))
                    if cls in ("flag", "limit"): halt[0] = "Flow guard: " + err
                    break
                time.sleep(0.7)
            if m is None:
                inflight.remove(i)
                if assign(fx_grid(), prompts(skip=i), before, uploads)[0] is not None:  # no tile of its own: it never started (Flow made nothing)
                    subs.remove(i); failed[i] = f"did not start ({why})"
                    if tf and os.path.exists(tf): os.remove(tf)
                else: failed[i] = f"its tile is not where expected ({why})"
                stop = f"still {i + 1}: {failed[i]}"; break
        t0 = time.time()
        while inflight and time.time() - t0 < T + 60:
            collect()
            if inflight: time.sleep(1.0)
    except RuntimeError as e:
        stop = str(e)
    for i in inflight: failed[i] = "not collected in time" + (f" ({stop})" if stop else "")  # submitted (paid): never a 'Flow guard' prefix, so flowgen keeps its .task
    try: fx_reset_composer()
    except Exception: pass
    return {"project_url": url, "failed": {str(k): v for k, v in failed.items()}, "stopped": stop or halt[0], "submitted": len(subs),
            "secs": round(time.time() - t_start, 1), "credits_before": c0, "credits_after": fx_credits() if b.get("credits") else {}}
