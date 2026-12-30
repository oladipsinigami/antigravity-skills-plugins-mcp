"""Which Flow tile is which job when several stills generate at once (tools/flowgen.py images, Oct 17 2026). Pure logic,
no browser: tools/flowgen.py prepends this file to the driver (tools/flow_bh.py) and tools/selftest.py tests it.

Learned on the page (Oct 17 2026, projects/_flowtest): a submit adds its tile at the TOP of the project grid at once,
labelled with the prompt while it generates (no media id yet); the grid stays in submit order (newest first) even when a
later job finishes first; a finished tile gets data-media-id and a short title. An uploaded reference also adds a tile at
the top, labelled with its file name. So the tiles new since the batch began form one block at the top of the grid, and
the k-th of them from the bottom is the k-th submit. Anything else on the page = ambiguous: nothing is assigned."""
import re


def norm(s): return ' '.join((s or '').split())


def label_fits(label, prompt):
    """A generating tile's label is our prompt (Flow may cut a long one short)."""
    l, p = norm(label).rstrip('.…').rstrip(), norm(prompt)
    return bool(l) and p.startswith(l) and len(l) >= min(len(p.rstrip('.')), 30)


def assign(grid, prompts, before, uploads=()):
    """grid: the drawn tiles top-first, [{'id': tile key or None, 'label': aria-label, 'state': 'done' | 'pending' |
    'failed' | 'loading'}]; prompts: the prompts this batch submitted, in submit order; before: the tile keys the project had
    when the batch began; uploads: file names of reference uploads (their tiles are skipped).
    Returns ({submit index: tile}, None), or (None, why the tiles cannot be told apart)."""
    new, boundary = [], False
    for t in grid:
        if t.get('id') and t['id'] in before: boundary = True; continue
        if t.get('label') in uploads: continue  # an uploaded reference, not a result
        if boundary: return None, f"a new tile ({norm(t.get('label'))[:40]!r}) sits below older ones: not this batch's order"
        new.append(t)
    n = len(prompts)
    if len(new) != n: return None, f'{len(new)} new tiles on the page for {n} submits'
    out = {}
    for i, t in enumerate(new):
        k = n - 1 - i  # newest first
        if t.get('state') != 'done' and not label_fits(t.get('label'), prompts[k]):
            return None, f"tile {i + 1} from the top is labelled {norm(t.get('label'))[:40]!r}, not submit {k + 1}'s prompt"
        out[k] = t
    return out, None


FAIL = re.compile(r"(?i)fail|couldn.t|went wrong|violat|policy|try again|not able|unable|unusual activity")  # the flag line too (Nov 9 2026)


def tile_state(t):
    """'done' (a media id or src), 'failed' (an error on the tile), 'pending' (a progress %), else 'loading'. The tile's text
    holds the prompt too, so it is read with the label taken out (a prompt saying "unable" is no failure)."""
    if t.get('id'): return 'done'
    rest = norm(t.get('txt')).replace(norm(t.get('label')).rstrip('.…').rstrip(), ' ')
    if FAIL.search(rest): return 'failed'
    if re.search(r'\b\d{1,3}%', rest): return 'pending'
    return 'loading'
