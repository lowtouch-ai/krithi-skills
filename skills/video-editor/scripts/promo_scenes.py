"""Scenes for the promo style: animated graphics in the middle of the frame, between the title and the captions.

The agent picks a scene type for each beat of the script and fills in its words (promo.json, "scenes"); this module checks
the data, finds the moment each scene and each of its parts is spoken, and builds the HyperFrames page that animates it.
The look is fixed here and in brand.json, so scenes look the same whoever wrote them. The words are always the script's.

A scene:  {"type": "stages", "say": "words that start it", "data": {...}}
Parts (a stage, a trail line, an outcome row) may carry their own "say"; parts without one are spread over the scene.
A scene stays on screen until the next one starts. Types:
  pile      a box that fills with tickets while a count climbs (a backlog growing)
  timeline  dots on a line that light up in turn (REQ, PLAN, CODE ...)
  stages    rows with a status pill each; the active row is highlighted and its pill resolves (a process with approvals)
  grid      a grid of cells under a label that is struck out (days, weeks, effort saved)
  stat      one big number with a unit and a label, and an optional "before" figure struck out above it (0.5 day per sprint)
  boundary  a box with a label, a badge, an audit trail and chips (privacy, security, where it runs)
  outcomes  "give it X, get back Y" rows
  equation  a short statement: "X =" then up to three lines
  end       the closing card: name, line, button, web address
  custom    the fallback for a beat no template fits (checked HTML and CSS, preset reveals)
"""
import copy
import html
import re

import scenes as base
from scenes import _s, check_custom, prefix_ids, scope_css

SCENE_TYPES = ("pile", "timeline", "stages", "grid", "stat", "boundary", "outcomes", "equation", "end", "custom")
LIMITS = {"value": 7, "unit": 10, "label": 34, "text": 38, "sub": 40, "pill": 20, "name": 24, "chip": 20, "line": 36, "button": 24, "url": 60,
          "cards": 12, "nodes": 6, "stages": 5, "rows": 3, "cols": 10, "trail": 4, "chips": 3, "outcomes": 4, "lines": 3}
LONG_SCENE = 14.0  # a scene on screen longer than this reads as stuck
SPARSE_START = ("equation", "stat")  # scenes that show little until their first part (rows and trail lines have placeholders)
SPARSE_SECONDS = 2.0
LONG_THIN = 10.0   # the same for a small scene (timeline, equation, pile, grid)
THIN_SCENES = ("timeline", "equation", "pile", "grid", "stat")
PRE = 0.1          # scenes start this long before the words
STATES = ("done", "auto")
LINE_STYLES = ("accent", "pink", "plain")


def band(H, cfg, has_title):
    """(top, bottom) of the area scenes may use, in design pixels at 1080 x 1920 (scaled for other sizes by the caller)."""
    top = cfg["band_top_title"] if has_title else cfg["band_top"]
    return top * 1920.0, cfg["band_bottom"] * 1920.0


def _parts(sc):
    """The scene's parts as (list_name, index, part), so a spoken moment can be found for each."""
    d = sc.get("data") or {}
    t = sc.get("type")
    if t == "timeline":
        return [("nodes", i, p) for i, p in enumerate(d.get("nodes") or [])]
    if t == "stages":
        out = []
        for i, p in enumerate(d.get("stages") or []):
            out.append(("stage", i, p))
            if _s(p.get("done_say")):
                out.append(("done", i, p.setdefault("_done", {"say": p["done_say"]})))
        return out
    if t == "grid":
        return [("strike", 0, d.setdefault("_strike", {"say": d["strike_say"]}))] if _s(d.get("strike_say")) else []
    if t == "stat":
        out = []
        if _s(d.get("strike_say")):
            out.append(("strike", 0, d.setdefault("_strike", {"say": d["strike_say"]})))
        if _s(d.get("value_say")):
            out.append(("value", 0, d.setdefault("_value", {"say": d["value_say"]})))
        return out
    if t == "boundary":
        out = [("trail", i, p) for i, p in enumerate(d.get("trail") or [])]
        return out + ([("chips", 0, d.setdefault("_chips", {"say": d["chips_say"]}))] if _s(d.get("chips_say")) else [])
    if t == "outcomes":
        return [("rows", i, p) for i, p in enumerate(d.get("rows") or [])]
    if t == "equation":
        return [("lines", i, p) for i, p in enumerate(d.get("lines") or [])]
    if t == "end":
        return [("button", 0, d.setdefault("_button", {"say": d["button_say"]}))] if _s(d.get("button_say")) else []
    if t == "custom":
        return [("reveal", i, p) for i, p in enumerate(d.get("anim") or [])]
    return []


def est_height(sc):
    """Rough height of a scene in design pixels (1080 wide), to refuse one that would run into the captions or the title."""
    d = sc.get("data") or {}
    t = sc.get("type")
    n = lambda k: len(d.get(k) or [])
    if t == "pile":
        return 600
    if t == "timeline":
        return 170
    if t == "stages":
        return 50 + 146 * n("stages")
    if t == "grid":
        return 80 + 114 * int(d.get("rows", 2) or 2)
    if t == "stat":
        return 230 + (80 if _s(d.get("before")) else 0) + (70 if _s(d.get("label")) else 0)
    if t == "boundary":
        return 510 + 52 * n("trail") + (90 if d.get("chips") else 0)
    if t == "outcomes":
        return 100 + sum(118 + (34 if _s(r.get("sub")) else 0) for r in d.get("rows") or [])
    if t == "equation":
        return 140 + 120 * n("lines")
    if t == "end":
        return 640 + (50 if _s(d.get("kicker")) else 0)
    if t == "custom":
        return float(d.get("measured_height") or 0)
    return 0


def check_scene(sc, tag, max_height=864):
    """Errors for one scene. Data of the wrong type or shape (a list where a number belongs) is reported, never a traceback."""
    try:
        return _check_scene(sc, tag, max_height)
    except (TypeError, ValueError, AttributeError, KeyError) as e:
        return [f"{tag}: the scene's data has a wrong type or shape ({type(e).__name__}: {e}); see references/promo.md for each type's fields"]


def _check_scene(sc, tag, max_height=864):
    errs = []
    t = sc.get("type")
    d = sc.get("data") or {}
    if t not in SCENE_TYPES:
        return [f"{tag}: scene type must be one of {', '.join(SCENE_TYPES)}"]
    if not _s(sc.get("say")):
        errs.append(f"{tag}: 'say' (the words that start the scene) is required")

    def txt(v, key, what, req=True):
        v = _s(v)
        if req and not v:
            errs.append(f"{tag}: {what} is required")
        if len(v) > LIMITS[key]:
            errs.append(f"{tag}: {what} is longer than {LIMITS[key]} characters")

    def count(items, key, what, lo=1):
        if not lo <= len(items or []) <= LIMITS[key]:
            errs.append(f"{tag}: needs {lo} to {LIMITS[key]} {what}")

    if t == "pile":
        txt(d.get("label"), "label", "label")
        txt(d.get("count_label"), "label", "count_label", req=False)
        if not 1 <= int(d.get("cards", 8)) <= LIMITS["cards"]:
            errs.append(f"{tag}: cards is 1 to {LIMITS['cards']}")
        if "to" in d and int(d.get("to", 0)) < int(d.get("from", 0)):
            errs.append(f"{tag}: the count climbs, so 'to' must be at least 'from'")
    elif t == "timeline":
        count(d.get("nodes"), "nodes", "nodes", 2)
        nn = max(len(d.get("nodes") or []), 2)
        room = int((860.0 / (nn - 1) - 16) / 15.5)  # characters a label can take before it touches the next one
        for i, nd in enumerate(d.get("nodes") or [], 1):
            txt(nd.get("label"), "chip", f"node {i} label")
            if len(_s(nd.get("label"))) > room:
                errs.append(f"{tag}: node {i} label \"{_s(nd.get('label'))}\" is longer than {room} characters, the most that fits beside its neighbours with {nn} nodes; shorten it or use fewer nodes")
    elif t == "stages":
        count(d.get("stages"), "stages", "stages")
        for k in ("head_left", "head_right"):
            txt(d.get(k), "label", k, req=False)
        for i, s_ in enumerate(d.get("stages") or [], 1):
            txt(s_.get("title"), "text", f"stage {i} title")
            txt(s_.get("sub"), "sub", f"stage {i} sub", req=False)
            txt(s_.get("pill"), "pill", f"stage {i} pill", req=False)
            if s_.get("state", "done") not in STATES:
                errs.append(f"{tag} stage {i}: state must be done or auto")
    elif t == "grid":
        txt(d.get("label"), "label", "label")
        if not 1 <= int(d.get("rows", 2)) <= LIMITS["rows"] or not 1 <= int(d.get("cols", 5)) <= LIMITS["cols"]:
            errs.append(f"{tag}: rows is 1 to {LIMITS['rows']} and cols 1 to {LIMITS['cols']}")
        txt(d.get("cell_label"), "chip", "cell_label", req=False)
    elif t == "stat":
        txt(d.get("value"), "value", "value")
        txt(d.get("unit"), "unit", "unit", req=False)
        txt(d.get("label"), "sub", "label", req=False)
        txt(d.get("before"), "label", "before", req=False)
    elif t == "boundary":
        txt(d.get("label"), "label", "label")
        txt(d.get("badge"), "label", "badge", req=False)
        txt(d.get("trail_label"), "label", "trail_label", req=False)
        count(d.get("trail") or [], "trail", "trail lines", 0)
        for i, ln in enumerate(d.get("trail") or [], 1):
            txt(ln.get("text"), "text", f"trail line {i}")
        count(d.get("chips") or [], "chips", "chips", 0)
        for i, ch in enumerate(d.get("chips") or [], 1):
            txt(ch, "chip", f"chip {i}")
    elif t == "outcomes":
        txt(d.get("heading"), "line", "heading", req=False)
        count(d.get("rows"), "outcomes", "rows")
        for i, r in enumerate(d.get("rows") or [], 1):
            txt(r.get("kicker"), "chip", f"row {i} kicker", req=False)
            txt(r.get("from"), "text", f"row {i} 'from'")
            txt(r.get("to"), "text", f"row {i} 'to'")
            txt(r.get("sub"), "sub", f"row {i} sub", req=False)
    elif t == "equation":
        txt(d.get("left"), "line", "left", req=False)
        count(d.get("lines"), "lines", "lines")
        for i, ln in enumerate(d.get("lines") or [], 1):
            txt(ln.get("text"), "line", f"line {i}")
            if ln.get("style", "plain") not in LINE_STYLES:
                errs.append(f"{tag} line {i}: style must be one of {', '.join(LINE_STYLES)}")
    elif t == "end":
        txt(d.get("name"), "name", "name", req=False)  # left out, the brand's name is used
        txt(d.get("accent"), "name", "accent", req=False)
        txt(d.get("kicker"), "label", "kicker", req=False)
        if _s(d.get("accent")) and _s(d.get("accent")).lower() in _s(d.get("name")).lower():
            errs.append(f"{tag}: the name and the accent are written one after the other (\"lowtouch\" + \".ai\" shows lowtouch.ai); the accent \"{_s(d.get('accent'))}\" is already in the name")
        txt(d.get("line"), "line", "line", req=False)
        txt(d.get("button"), "button", "button", req=False)
        txt(d.get("url"), "url", "url", req=False)
    elif t == "custom":
        errs += check_custom(sc, tag)
    if not errs and t != "custom" and fit_cap(sc) < 0.9:
        errs.append(f"{tag}: the longest text is too long to fit across the frame (it needs about {CW / fit_cap(sc):.0f} of {CW} px); shorten the longest line, or use fewer items")
    if not errs and est_height(sc) > max_height:
        errs.append(f"{tag}: the scene is too tall for the space between the title and the captions (about {est_height(sc):.0f} of {max_height:.0f}); use fewer rows or lines")
    return errs


CW = 940           # the width a scene may take (design px at 1080 wide)
MAX_FIT = 1.6      # the most a scene is scaled up to fill the space
EM = {"semi": 0.61, "mono": 0.62}  # average character width as a share of the font size, for Poppins SemiBold and the mono font


def fit_cap(sc):
    """The most a scene can be scaled up before its text no longer fits across the frame.

    A scene is drawn at CW wide and then zoomed by `fit`, so the room for its text shrinks as it grows: the longest text and the
    number of items set a ceiling. Without it, a bigger scene would run its text into the next item or wrap onto a second line."""
    d = sc.get("data") or {}
    t = sc.get("type")
    L = lambda v: len(_s(v))
    need = 0.0
    if t == "outcomes":
        need = max([max(60 + L(r.get("from")) * 34 * EM["semi"] + (L(r.get("to")) + 2) * 30 * EM["semi"] + 20, 60 + L(r.get("sub")) * 24 * 0.52)
                    for r in d.get("rows") or []] or [0])
    elif t == "stages":
        need = max([60 + max(58 + L(r.get("title")) * 38 * EM["semi"], 58 + L(r.get("sub")) * 24 * 0.52) + L(r.get("pill")) * 24 * 0.52 + 84 + 30
                    for r in d.get("stages") or []] or [0])
    elif t == "timeline":
        nodes = d.get("nodes") or []
        longest = max([L(n.get("label")) for n in nodes] or [1])
        need = 80 + (max(len(nodes), 2) - 1) * (longest * 22 * 0.7 + 20)
    elif t == "boundary":
        need = max([L(x.get("text")) * 28 * 0.54 + 130 for x in d.get("trail") or []]
                   + [L(d.get("badge")) * 26 * 0.72 + 170, L(d.get("label")) * 22 * 0.7 + 120,
                      (sum(L(c) * 24 * 0.7 + 52 for c in d.get("chips") or []) + 60) if d.get("chips") else 0])
    elif t == "equation":
        need = max([L(x.get("text")) * (44 if x.get("style") == "pink" else 60) * 0.58 + 40 for x in d.get("lines") or []] + [L(d.get("left")) * 64 * 0.58 + 40])
    elif t == "stat":
        need = max(L(d.get("value")) * 200 * 0.6 + L(d.get("unit")) * 84 * 0.56 + (30 if L(d.get("unit")) else 0) + 40,
                   L(d.get("before")) * 28 * 0.72 + 40, L(d.get("label")) * 36 * 0.56 + 40)
    elif t == "end":
        need = max(L(d.get("name")) * 86 * 0.55 + L(d.get("accent")) * 86 * 0.55 + 20, L(d.get("line")) * 36 * 0.56 + 20,
                   L(d.get("kicker")) * 22 * 0.7 + 20, L(d.get("url")) * 24 * 0.52 + 20)
    elif t == "grid":
        cols = int(d.get("cols", 5) or 5)
        need = cols * (L(d.get("cell_label")) + 3) * 22 * 0.62 + (cols - 1) * 14 + 40 if L(d.get("cell_label")) else 0
    return CW / (need * 1.1) if need > 0 else MAX_FIT  # 10% to spare: a line that only just fits wraps in a slightly different font


def place(scenes, top, bottom, max_fit=MAX_FIT):
    """Scale a scene up to fill the space [top, bottom] (design px), as far as its text allows, and centre it.
    Returns copies with `fit` and `top`."""
    out = []
    room = bottom - top
    for sc in scenes:
        h = est_height(sc)
        if h <= 0:
            out.append({**sc, "fit": 1.0, "top": top})
            continue
        fit = max(1.0, min(max_fit, room / h, fit_cap(sc)))
        out.append({**sc, "fit": round(fit, 3), "top": round(top + (room - h * fit) / 2.0)})
    return out


def _plain(v):
    return re.sub(r"[^a-z0-9]+", "", _s(v).lower())


def repeats(a, b):
    """True when two texts say the same thing: equal, or one holds the other ("Flag" and "Flagged")."""
    x, y = _plain(a), _plain(b)
    return bool(x) and bool(y) and (x == y or x in y or y in x)


def content_warnings(sc, tag):
    """Warnings for content that adds nothing: a row whose two sides repeat each other, two rows that are the same, an end card whose line repeats its button."""
    out = []
    if sc.get("type") == "end":
        d = sc.get("data") or {}
        if repeats(d.get("line"), d.get("button")):
            out.append(f"{tag}: the line \"{_s(d.get('line'))}\" repeats the button \"{_s(d.get('button'))}\"; make the line the reason to click (the call to action) or leave it out")
        return out
    if sc.get("type") != "outcomes":
        return out
    rows = (sc.get("data") or {}).get("rows") or []
    if len(rows) == 1:
        out.append(f"{tag}: one row looks thin on its own; add a second row, or show it as a `stat` or an `equation`")
    for i, r in enumerate(rows, 1):
        if repeats(r.get("from"), r.get("to")):
            out.append(f"{tag} row {i}: \"{_s(r.get('from'))}\" and \"{_s(r.get('to'))}\" say the same thing; say what happens, or add a `sub` line, or drop the row")
    for i in range(len(rows)):
        for j in range(i + 1, len(rows)):
            if _plain(rows[i].get("from")) == _plain(rows[j].get("from")) and _plain(rows[i].get("to")) == _plain(rows[j].get("to")):
                out.append(f"{tag} rows {i + 1} and {j + 1} are the same apart from the kicker; give each its own text or merge them")
    return out


def fill_end_defaults(scenes, brand):
    """An end card with no name or web address shows the brand's own (brand.json: name, and shorts.end_card.url)."""
    name = _s(brand.get("name"))
    url = _s(((brand.get("shorts") or {}).get("end_card") or {}).get("url"))
    for sc in scenes:
        if sc.get("type") != "end":
            continue
        d = sc.setdefault("data", {})
        if not _s(d.get("name")) and name:
            head, dot, tail = name.rpartition(".")
            d["name"], d["accent"] = (head, "." + tail) if dot and head else (name, _s(d.get("accent")))
        if not _s(d.get("url")) and url:
            d["url"] = url


def resolve(promo, words, end, errors, warnings, find_phrase, max_height=864):
    """Check promo.json's scenes and give each scene and part the second it is spoken (voiceover seconds)."""
    out = base.resolve_scenes(promo, "promo", words, 0.0, end, errors, warnings, find_phrase,
                              check=lambda sc, tag: check_scene(sc, tag, max_height), parts=_parts, max_per_minute=12, chain_by_name=True)
    for k, sc in enumerate(out, 1):
        warnings.extend(content_warnings(sc, f"promo scene {k} ({sc['type']})"))
    kinds = {}
    for sc in out:
        kinds[sc["type"]] = kinds.get(sc["type"], 0) + 1
    for kind, n_ in kinds.items():
        if n_ >= 4 and kind not in ("custom",):
            warnings.append(f"{n_} of the {len(out)} scenes are '{kind}': the video will feel repetitive; use a different scene type for some beats (stat for a number, timeline or stages for steps, equation for a summary)")
    for k, sc in enumerate(out, 1):
        parts_at = sorted(p["at"] for _n, _i, p in _parts(sc) if "at" in p)
        if sc["type"] in SPARSE_START and parts_at and parts_at[0] - sc["at"] > SPARSE_SECONDS:
            warnings.append(f"promo scene {k} ({sc['type']}) starts at {sc['at']:.1f} s but its first part appears at {parts_at[0]:.1f} s: "
                            f"for {parts_at[0] - sc['at']:.1f} s it shows little. Start the scene at the words of its first part")
    for sc in out:  # a part with no `say` follows the part before it in its list, so a line never shows before the one above it
        prev = {}
        for name, _i, part in _parts(sc):
            if "at" in part:
                prev[name] = part["at"]
            elif name in prev and name not in ("chips", "button", "strike"):
                prev[name] = part["at"] = round(prev[name] + 0.9, 3)
    for sc in out:
        timed = sum(1 for _, _, p in _parts(sc) if "at" in p)
        thin = sc["type"] in THIN_SCENES  # a small scene looks stuck long before a full one does, even when its parts are timed
        if sc is not out[-1] and ((thin and sc["end"] - sc["at"] > LONG_THIN) or (not thin and sc["end"] - sc["at"] > LONG_SCENE and timed < 2)):
            warnings.append(f"scene '{sc['type']}' stays on screen {sc['end'] - sc['at']:.0f} s; add a scene or split the beat to keep it moving")
    return out


# ------------------------------------------------------------------ the page

def build_page(scenes, colors, fonts, W, band_h, duration, measure=False):
    """HTML for a transparent overlay W x band_h, one block per scene.

    scenes: [{type, data, start, end, fit, top (design px from the overlay's top), part_at}] in overlay seconds."""
    e = html.escape
    s = W / 1080.0
    px = lambda v: f"{v * s:.1f}px"
    body, js, css = [], [], []

    def tw(sel, frm, to, t, d=0.3, ease="power2.out", extra=""):
        return f'tl.fromTo("{sel}", {frm}, {{{to}, duration: {d}, ease: "{ease}"{extra}}}, {max(t, 0):.3f});'

    for n, sc in enumerate(scenes, 1):
        start, end = float(sc["start"]), float(sc["end"])
        dur = max(end - start, 0.5)
        sid = f"s{n}"
        fit = float(sc.get("fit", 1.0))
        top = float(sc.get("top", 0))
        t = sc["type"]
        d = sc.get("data") or {}
        pa = sc.get("part_at") or {}
        parts = _parts(sc)

        def when(name, i, default):
            v = pa.get(f"{name}{i}")
            return max(float(v), start + 0.2) if v is not None else default
        inner = ""
        if t == "pile":
            k = int(d.get("cards", 8))
            counted = "to" in d  # a count is shown only when the script gives numbers
            lo, hi = int(d.get("from", 0)), int(d.get("to", 0))
            cards = []
            for i in range(k):
                row, col = divmod(i, 2)
                x = 70 + col * 150 + (i * 37 % 30) - 15
                y = 410 - row * 62 - (i * 17 % 12)
                rot = ((i * 53) % 13) - 6
                cards.append(f'<div class="tk" id="{sid}c{i}" style="left:{px(x)}; top:{px(y)}; transform: rotate({rot}deg)"><i></i><i></i><u>#{1001 + i}</u></div>')
                a = start + 0.35 + i * min(0.4, max(dur - 1.4, 0.4) * 0.8 / k)
                js.append(tw(f"#{sid}c{i}", f"{{opacity: 0, y: {-300 * s:.0f}, rotation: {rot - 8}}}", f"opacity: 1, y: 0, rotation: {rot}", a, 0.45, "bounce.out"))
            if counted:
              js.append(f'(function(){{var o={{v:{lo}}}, el=document.getElementById("{sid}n"); tl.to(o, {{v:{hi}, duration:{max(dur - 1.2, 0.6):.2f}, ease:"none", onUpdate:function(){{el.textContent=Math.round(o.v);}}}}, {start + 0.35:.3f});}})();')
            cnt = f'<span>{e(_s(d.get("count_label")).upper())} <b id="{sid}n">{lo}</b></span>' if counted else ""
            inner = (f'<div class="box pile"><div class="bh"><span>{e(_s(d.get("label")).upper())}</span>{cnt}</div><div class="well">{"".join(cards)}</div></div>')
        elif t == "timeline":
            nodes = d.get("nodes") or []
            dots = []
            for i, nd in enumerate(nodes):
                pos = " first" if i == 0 else " last" if i == len(nodes) - 1 else ""  # the end labels line up with their dots, not centred on them, so they stay inside the frame
                dots.append(f'<div class="tn{pos}" style="left:{(i / max(len(nodes) - 1, 1)) * 100:.2f}%"><i id="{sid}d{i}"></i><span id="{sid}t{i}">{e(_s(nd.get("label")).upper())}</span></div>')
                a = when("nodes", i, start + 0.4 + i * max(dur - 1.0, 0.6) / len(nodes))
                js.append(tw(f"#{sid}d{i}", f'{{backgroundColor: "{colors["border"]}", scale: 1}}', f'backgroundColor: "{colors["accent"]}", scale: 1.35', a, 0.3, "back.out(2)"))
                js.append(tw(f"#{sid}t{i}", f'{{color: "{colors["dim"]}"}}', f'color: "{colors["text"]}"', a, 0.3))
            js.append(tw(f"#{sid}ln", "{scaleX: 0}", "scaleX: 1", start + 0.3, max(dur - 1.0, 0.6), "none"))
            inner = f'<div class="tl"><div class="ln0"></div><div class="ln1" id="{sid}ln"></div>{"".join(dots)}</div>'
        elif t == "stages":
            stg = d.get("stages") or []
            rows = []
            hl = []
            for i, sg in enumerate(stg):
                state = sg.get("state", "done")
                pill = f'<span class="pill {state}" id="{sid}p{i}"><em>&#10003; </em>{e(_s(sg.get("pill")))}</span>' if _s(sg.get("pill")) else ""
                rows.append(f'<div class="srow" id="{sid}r{i}"><div class="sl"><span class="sn">{e(_s(sg.get("n")) or f"{i + 1:02d}")}</span><b>{e(_s(sg.get("title")))}</b><small>{e(_s(sg.get("sub")))}</small></div>{pill}</div>')
                js.append(tw(f"#{sid}r{i}", f"{{opacity: 0, y: {16 * s:.0f}}}", "opacity: 1, y: 0", start + 0.25 + i * 0.12, 0.35))
                a = when("stage", i, start + 0.9 + i * max(dur - 1.6, 0.6) / len(stg))
                hl.append(a)
                nxt = when("stage", i + 1, end) if i + 1 < len(stg) else end
                js.append(tw(f"#{sid}r{i}", f'{{borderColor: "{colors["border"]}"}}', f'borderColor: "{colors["accent"]}", boxShadow: "0 0 0 {2 * s:.1f}px {colors["accent"]}"', a, 0.25))
                if i + 1 < len(stg):
                    js.append(tw(f"#{sid}r{i}", f'{{borderColor: "{colors["accent"]}"}}', f'borderColor: "{colors["border"]}", boxShadow: "0 0 0 0px {colors["border"]}"', max(nxt - 0.05, a + 0.3), 0.25, extra=", immediateRender: false"))
                if pill:
                    pa_ = when("done", i, nxt - 0.4 if i + 1 < len(stg) else a + 1.0)
                    fill = colors["accent"] if state == "done" else colors["accent2"]
                    ink = "#0A1030" if state == "done" else "#FFFFFF"
                    js.append(tw(f"#{sid}p{i}", f'{{backgroundColor: "rgba(0,0,0,0)", color: "{colors["dim"]}"}}', f'backgroundColor: "{fill}", color: "{ink}", borderColor: "{fill}"', pa_, 0.3))
                    js.append(tw(f"#{sid}p{i} em", "{opacity: 0}", "opacity: 1", pa_, 0.2))
            hr = f'<div class="shead"><span class="a2">{e(_s(d.get("head_left")).upper())}</span><span class="a1">{e(_s(d.get("head_right")).upper())}</span></div>' if _s(d.get("head_left")) or _s(d.get("head_right")) else ""
            inner = f'<div class="stg">{hr}{"".join(rows)}</div>'
        elif t == "grid":
            rows_n, cols_n = int(d.get("rows", 2)), int(d.get("cols", 5))
            cl = _s(d.get("cell_label")).upper()
            cells = []
            total = rows_n * cols_n
            for i in range(total):
                cells.append(f'<div class="gc" id="{sid}g{i}">{e(cl)} {i + 1}</div>' if cl else f'<div class="gc" id="{sid}g{i}"></div>')
                js.append(tw(f"#{sid}g{i}", f"{{opacity: 0, scale: 0.85}}", "opacity: 1, scale: 1", start + 0.5 + i * max(dur * 0.45, 0.6) / total, 0.25))
            sa = when("strike", 0, start + dur * 0.6)
            js.append(tw(f"#{sid}sk", "{scaleX: 0}", "scaleX: 1", sa, 0.45, "power2.inOut"))
            js.append(tw(f"#{sid}gr", "{opacity: 1}", "opacity: 0.3", sa + 0.15, 0.4))
            inner = (f'<div class="grd"><div class="gl"><span>{e(_s(d.get("label")).upper())}</span><u id="{sid}sk"></u></div>'
                     f'<div class="gg" id="{sid}gr" style="grid-template-columns: repeat({cols_n}, 1fr)">{"".join(cells)}</div></div>')
        elif t == "stat":
            before = _s(d.get("before"))
            value = _s(d.get("value"))
            sa = when("strike", 0, start + 1.3)
            va = when("value", 0, (sa + 0.45) if before else start + 0.5)
            bfr = (f'<div class="stb" id="{sid}sb"><span>{e(before.upper())}</span><u id="{sid}sk"></u></div>' if before else "")
            if before:
                js.append(tw(f"#{sid}sb", "{opacity: 0}", "opacity: 1", start + 0.2, 0.4))
                js.append(tw(f"#{sid}sk", "{scaleX: 0}", "scaleX: 1", sa, 0.45, "power2.inOut"))
                js.append(tw(f"#{sid}sb", "{opacity: 1}", "opacity: 0.55", sa + 0.2, 0.4, extra=", immediateRender: false"))
            js.append(tw(f"#{sid}sv", "{opacity: 0, scale: 0.7}", "opacity: 1, scale: 1", va, 0.5, "back.out(1.6)"))
            if re.fullmatch(r"\d+(\.\d+)?", value):  # a plain number counts up to its value
                dec = len(value.split(".")[1]) if "." in value else 0
                js.append(f'(function(){{var o={{v:0}}, el=document.getElementById("{sid}n"); tl.to(o, {{v:{value}, duration:1.0, ease:"power2.out", onUpdate:function(){{el.textContent=o.v.toFixed({dec});}}}}, {va:.3f});}})();')
            unit = f'<i>{e(_s(d.get("unit")))}</i>' if _s(d.get("unit")) else ""
            lab = f'<div class="stl" id="{sid}sl">{e(_s(d.get("label")))}</div>' if _s(d.get("label")) else ""
            if lab:
                js.append(tw(f"#{sid}sl", "{opacity: 0}", "opacity: 1", va + 0.5, 0.4))
            inner = f'<div class="stat">{bfr}<div class="stv" id="{sid}sv"><b id="{sid}n">{e(value)}</b>{unit}</div>{lab}</div>'
        elif t == "boundary":
            trail = d.get("trail") or []
            tl_rows = []
            for i, ln in enumerate(trail):
                tl_rows.append(f'<div class="tr" id="{sid}a{i}"><i class="gh" id="{sid}g{i}"></i><p class="tc" id="{sid}tc{i}"><span>&#10003;</span><b>{e(_s(ln.get("text")))}</b></p></div>')
                at_t = when("trail", i, start + 1.2 + i * max(dur - 2.2, 0.6) / max(len(trail), 1))
                # a faint bar marks where each line will appear, so the box does not sit empty until its words are spoken
                js.append(tw(f"#{sid}g{i}", "{opacity: 0}", "opacity: 0.6", min(start + 0.6 + i * 0.12, at_t), 0.35))
                js.append(tw(f"#{sid}g{i}", "{opacity: 0.6}", "opacity: 0", at_t, 0.25, extra=", immediateRender: false"))
                js.append(tw(f"#{sid}tc{i}", f"{{opacity: 0, x: {-12 * s:.0f}}}", "opacity: 1, x: 0", at_t, 0.3))
            chips = "".join(f'<span class="chip" id="{sid}h{i}">{e(_s(c).upper())}</span>' for i, c in enumerate(d.get("chips") or []))
            ca = when("chips", 0, start + max(dur - 1.2, 1.0))
            for i in range(len(d.get("chips") or [])):
                js.append(tw(f"#{sid}h{i}", f"{{opacity: 0, scale: 0.8}}", "opacity: 1, scale: 1", ca + i * 0.15, 0.3, "back.out(1.8)"))
            js.append(tw(f"#{sid}bx", f'{{opacity: 0, scale: 0.96}}', "opacity: 1, scale: 1", start + 0.2, 0.4))
            js.append(tw(f"#{sid}bd", "{opacity: 0, scale: 0.8}", "opacity: 1, scale: 1", start + 0.7, 0.35, "back.out(1.8)"))
            badge = f'<div class="badge" id="{sid}bd">{e(_s(d.get("badge")).upper())}</div>' if _s(d.get("badge")) else ""
            tlab = f'<div class="tlab">{e(_s(d.get("trail_label")).upper())}</div>' if _s(d.get("trail_label")) and trail else ""
            inner = (f'<div class="bnd"><div class="bbox" id="{sid}bx"><span class="bcap">{e(_s(d.get("label")).upper())}</span><i class="lock"></i>'
                     f'<div class="bcore">{badge}</div><div class="trl">{tlab}{"".join(tl_rows)}</div></div>'
                     f'<div class="chips">{chips}</div></div>')
        elif t == "outcomes":
            rows = []
            for i, r in enumerate(d.get("rows") or []):
                kick = f'<small>{e(_s(r.get("kicker")).upper())}</small>' if _s(r.get("kicker")) else ""
                sub = f'<em>{e(_s(r.get("sub")))}</em>' if _s(r.get("sub")) else ""
                rows.append(f'<div class="orow" id="{sid}o{i}"><div class="oc" id="{sid}oc{i}">{kick}<div class="ol"><b>{e(_s(r.get("from")))}</b><span>&rarr; {e(_s(r.get("to")))}</span></div>{sub}</div></div>')
                at_r = when("rows", i, start + 0.7 + i * max(dur - 1.6, 0.6) / max(len(d.get('rows') or [1]), 1))
                # every row is on screen from the start as a faint outline, so the scene never looks empty; its words appear when they are spoken
                js.append(tw(f"#{sid}o{i}", "{opacity: 0}", "opacity: 0.35", min(start + 0.3 + i * 0.12, at_r), 0.35))
                js.append(tw(f"#{sid}o{i}", "{opacity: 0.35}", "opacity: 1", at_r, 0.35, extra=", immediateRender: false"))
                js.append(tw(f"#{sid}oc{i}", f"{{opacity: 0, x: {-16 * s:.0f}}}", "opacity: 1, x: 0", at_r, 0.35))
            hd = f'<div class="ohd" id="{sid}oh">{e(_s(d.get("heading")))}</div>' if _s(d.get("heading")) else ""
            if hd:
                js.append(tw(f"#{sid}oh", "{opacity: 0}", "opacity: 1", start + 0.2, 0.4))
            inner = f'<div class="out">{hd}{"".join(rows)}</div>'
        elif t == "equation":
            ls = []
            for i, ln in enumerate(d.get("lines") or []):
                ls.append(f'<div class="el {ln.get("style", "plain")}" id="{sid}e{i}">{e(_s(ln.get("text")))}</div>')
                js.append(tw(f"#{sid}e{i}", f"{{opacity: 0, y: {20 * s:.0f}}}", "opacity: 1, y: 0", when("lines", i, start + (0.9 if _s(d.get("left")) else 0.3) + i * max(dur - 1.8, 0.6) / len(d.get("lines") or [1])), 0.4, "back.out(1.4)"))
            lf = f'<div class="lf" id="{sid}el0">{e(_s(d.get("left")))}</div>' if _s(d.get("left")) else ""
            if lf:
                js.append(tw(f"#{sid}el0", "{opacity: 0}", "opacity: 1", start + 0.2, 0.4))
            inner = f'<div class="eq">{lf}{"".join(ls)}</div>'
        elif t == "end":
            nm = f'{e(_s(d.get("name")))}<span>{e(_s(d.get("accent")))}</span>'
            btn = f'<div class="btn" id="{sid}bt">{e(_s(d.get("button")))}</div>' if _s(d.get("button")) else ""
            if btn:
                js.append(tw(f"#{sid}bt", "{opacity: 0, scale: 0.8}", "opacity: 1, scale: 1", when("button", 0, start + 0.9), 0.4, "back.out(1.8)"))
            js.append(tw(f"#{sid}nm", f"{{opacity: 0, y: {20 * s:.0f}}}", "opacity: 1, y: 0", start + 0.15, 0.4))
            kick = f'<div class="kick">{e(_s(d.get("kicker")).upper())}</div>' if _s(d.get("kicker")) else ""
            inner = (f'<div class="endc"><div class="wm" id="{sid}nm">{nm}</div>{kick}<div class="sub">{e(_s(d.get("line")))}</div>{btn}'
                     f'<div class="url">{e(_s(d.get("url")))}</div></div>')
        elif t == "custom":
            inner = f'<div class="cust">{prefix_ids(_s(d.get("html")), sid)}</div>'
            if _s(d.get("css")):
                css.append(scope_css(_s(d.get("css")), sid))
            fx = {"fade": ("{opacity: 0}", "{opacity: 1, duration: 0.4, ease: \"power2.out\"}"),
                  "rise": (f"{{opacity: 0, y: {26 * s:.0f}}}", "{opacity: 1, y: 0, duration: 0.4, ease: \"power3.out\"}"),
                  "pop": ("{opacity: 0, scale: 0.85}", "{opacity: 1, scale: 1, duration: 0.35, ease: \"back.out(1.7)\"}"),
                  "slide": (f"{{opacity: 0, x: {-34 * s:.0f}}}", "{opacity: 1, x: 0, duration: 0.4, ease: \"power2.out\"}"),
                  "wipe": ("{clipPath: \"inset(0 100% 0 0)\"}", "{clipPath: \"inset(0 0% 0 0)\", duration: 0.5, ease: \"power2.inOut\"}")}
            for i, a_ in enumerate(d.get("anim") or []):
                frm, to = fx[a_.get("effect", "fade")]
                js.append(f'tl.fromTo("#{sid}-{a_["el"]}", {frm}, {to}, {when("reveal", i, start + 0.45 + i * max(dur - 1.2, 0.6) / max(len(parts), 1)):.3f});')
        body.append(f'<div id="{sid}" class="clip scene{" custom" if t == "custom" else ""}" style="top:{px(top)}" data-start="{start:.3f}" data-duration="{dur:.3f}" data-track-index="0">'
                    f'<div class="zf" style="zoom:{fit:.3f}; width:{px(CW / fit)}">{inner}</div></div>')
        js.append(f'tl.fromTo("#{sid}", {{opacity: 0, y: {22 * s:.0f}}}, {{opacity: 1, y: 0, duration: 0.35, ease: "power3.out"}}, {start:.3f});')
        js.append(f'tl.fromTo("#{sid}", {{opacity: 1}}, {{opacity: 0, duration: 0.25, ease: "power2.in", immediateRender: false}}, {max(start + 0.4, end - 0.25):.3f});')
    faces = "\n".join(f'@font-face {{ font-family: "{fam}"; font-weight: {wt}; src: url("assets/fonts/{fn}"); }}' for fam, wt, fn in fonts)
    c = colors
    meas = base.MEASURE if measure else ""
    return f"""<!doctype html>
<html lang="en">
  <head>
    <meta charset="UTF-8" />
    <meta name="viewport" content="width={W}, height={band_h}" />
    <script src="assets/gsap.min.js"></script>
    <style>
      {faces}
      * {{ margin: 0; padding: 0; box-sizing: border-box; }}
      html, body {{ width: {W}px; height: {band_h}px; overflow: hidden; background: transparent; }}
      #root {{ position: relative; width: {W}px; height: {band_h}px; font-family: "Brand", sans-serif; color: {c["text"]};
               --accent: {c["accent"]}; --accent2: {c["accent2"]}; --text: {c["text"]}; --dim: {c["dim"]}; --card: {c["card"]}; --border: {c["border"]}; }}
      .scene {{ position: absolute; left: {px(70)}; width: {px(CW)}; }}
      .scene.custom {{ max-height: {px(864)}; overflow: hidden; }}
      .cust {{ position: relative; }}
      .a1 {{ color: {c["accent"]}; }} .a2 {{ color: {c["accent2"]}; }}
      .box {{ background: {c["card"]}; border: {px(2)} solid {c["border"]}; border-radius: {px(30)}; overflow: hidden; width: {px(560)}; margin: 0 auto; }}
      .bh {{ display: flex; justify-content: space-between; padding: {px(20)} {px(26)}; font-family: "Mono"; font-weight: 700; font-size: {px(24)}; letter-spacing: .12em; color: {c["dim"]}; border-bottom: {px(2)} solid {c["border"]}; }}
      .bh b {{ color: {c["text"]}; }}
      .well {{ position: relative; height: {px(520)}; }}
      .tk {{ position: absolute; width: {px(290)}; height: {px(120)}; border-radius: {px(14)}; background: #121C47; border: {px(2)} solid #5A66A8; padding: {px(18)}; }}
      .tk i {{ display: block; height: {px(8)}; width: 70%; background: #3C4880; border-radius: 4px; margin-bottom: {px(12)}; }}
      .tk i + i {{ width: 45%; }}
      .tk u {{ position: absolute; right: {px(16)}; bottom: {px(10)}; text-decoration: none; font-family: "Mono"; font-size: {px(18)}; color: {c["dim"]}; }}
      .tl {{ position: relative; height: {px(120)}; margin: {px(24)} {px(40)} 0; }}
      .ln0, .ln1 {{ position: absolute; left: 0; right: 0; top: {px(30)}; height: {px(4)}; background: {c["border"]}; transform-origin: left; }}
      .ln1 {{ background: {c["accent"]}; }}
      .tn {{ position: absolute; top: 0; width: 0; }}
      .tn i {{ position: absolute; left: {px(-14)}; top: {px(18)}; width: {px(28)}; height: {px(28)}; border-radius: 50%; background: {c["border"]}; }}
      .tn span {{ position: absolute; left: {px(-60)}; width: {px(120)}; top: {px(66)}; text-align: center; font-family: "Mono"; font-weight: 700; font-size: {px(22)}; white-space: nowrap; letter-spacing: .1em; color: {c["dim"]}; }}
      .tn.first span {{ left: {px(-14)}; width: auto; text-align: left; }}
      .tn.last span {{ left: auto; right: {px(-14)}; width: auto; text-align: right; }}
      .stg {{ display: flex; flex-direction: column; gap: {px(16)}; }}
      .shead {{ display: flex; justify-content: space-between; padding: 0 {px(30)}; font-family: "Mono"; font-weight: 700; font-size: {px(24)}; letter-spacing: .1em; }}
      .srow {{ display: flex; align-items: center; justify-content: space-between; height: {px(130)}; padding: 0 {px(30)}; background: {c["card"]}; border: {px(3)} solid {c["border"]}; border-radius: {px(22)}; }}
      .sl {{ display: grid; grid-template-columns: auto 1fr; column-gap: {px(18)}; align-items: baseline; min-width: 0; }}
      .sn {{ font-family: "Mono"; font-weight: 700; font-size: {px(24)}; color: {c["accent"]}; }}
      .sl b {{ font-weight: 600; font-size: {px(38)}; }}
      .sl small {{ grid-column: 2; font-size: {px(24)}; color: {c["dim"]}; margin-top: {px(6)}; white-space: nowrap; }}
      .pill {{ flex: none; font-size: {px(24)}; padding: {px(12)} {px(22)}; border-radius: 999px; border: {px(3)} solid {c["border"]}; color: {c["dim"]}; white-space: nowrap; margin-left: {px(16)}; }}
      .pill em {{ font-style: normal; opacity: 0; }}
      .grd {{ text-align: center; }}
      .gl {{ position: relative; display: inline-block; font-family: "Mono"; font-weight: 700; font-size: {px(30)}; letter-spacing: .12em; color: {c["text"]}; margin-bottom: {px(34)}; }}
      .gl u {{ position: absolute; left: -4%; width: 108%; top: 52%; height: {px(5)}; background: {c["accent2"]}; transform-origin: left; transform: scaleX(0); }}
      .gg {{ display: grid; gap: {px(14)}; }}
      .gc {{ height: {px(100)}; border-radius: {px(14)}; background: {c["card"]}; border: {px(2)} solid {c["border"]}; display: flex; align-items: center; justify-content: center; font-family: "Mono"; font-weight: 700; font-size: {px(22)}; color: {c["dim"]}; }}
      .bnd {{ text-align: center; padding-top: {px(40)}; }}
      .bbox {{ position: relative; border: {px(5)} solid {c["accent"]}; border-radius: {px(28)}; background: {c["card"]}; padding: {px(70)} {px(40)} {px(34)}; min-height: {px(380)}; }}
      .bcap {{ position: absolute; left: {px(20)}; top: {px(-24)}; background: {c["accent"]}; color: #0A1030; font-family: "Mono"; font-weight: 700; font-size: {px(22)}; letter-spacing: .08em; padding: {px(6)} {px(16)}; border-radius: {px(8)}; }}
      .lock {{ position: absolute; right: {px(26)}; top: {px(-26)}; width: {px(52)}; height: {px(52)}; border-radius: 50%; background: #0A1030; border: {px(4)} solid {c["accent"]}; }}
      .bcore {{ min-height: {px(120)}; display: flex; align-items: center; justify-content: center; }}
      .badge {{ display: inline-block; font-family: "Mono"; font-weight: 700; font-size: {px(26)}; letter-spacing: .1em; color: {c["accent2"]}; border: {px(3)} solid {c["accent2"]}; border-radius: 999px; padding: {px(8)} {px(24)}; }}
      .trl {{ text-align: left; margin-top: {px(20)}; }}
      .tlab {{ font-family: "Mono"; font-weight: 700; font-size: {px(20)}; letter-spacing: .12em; color: {c["accent"]}; margin-bottom: {px(10)}; }}
      .tr {{ position: relative; font-size: {px(28)}; line-height: {px(50)}; }}
      .tr .tc {{ display: flex; gap: {px(14)}; }}
      .tr .gh {{ position: absolute; left: {px(38)}; top: 50%; width: 38%; height: {px(10)}; margin-top: {px(-5)}; border-radius: {px(5)}; background: {c["border"]}; opacity: 0; }}
      .tr span {{ color: {c["accent"]}; }}
      .chips {{ display: flex; justify-content: space-between; margin-top: {px(34)}; padding: 0 {px(20)}; }}
      .chip {{ font-family: "Mono"; font-weight: 700; font-size: {px(24)}; letter-spacing: .06em; background: {c["accent"]}; color: #0A1030; border-radius: 999px; padding: {px(10)} {px(26)}; }}
      .out {{ display: flex; flex-direction: column; gap: {px(16)}; }}
      .ohd {{ text-align: center; font-weight: 600; font-size: {px(36)}; margin-bottom: {px(20)}; }}
      .orow {{ background: {c["card"]}; border: {px(2)} solid {c["border"]}; border-radius: {px(18)}; padding: {px(16)} {px(30)} {px(20)}; }}
      .orow small {{ display: block; font-family: "Mono"; font-weight: 700; font-size: {px(18)}; letter-spacing: .12em; color: {c["accent2"]}; margin-bottom: {px(6)}; }}
      .oc {{ display: block; }}
      .orow .ol {{ display: flex; justify-content: space-between; font-size: {px(34)}; font-weight: 600; }}
      .orow span {{ color: {c["accent"]}; font-size: {px(30)}; }}
      .orow em {{ display: block; font-style: normal; font-weight: 500; font-size: {px(24)}; color: {c["dim"]}; margin-top: {px(6)}; }}
      .eq {{ text-align: center; }}
      .lf {{ font-weight: 700; font-size: {px(64)}; margin-bottom: {px(18)}; }}
      .el {{ font-weight: 700; font-size: {px(60)}; line-height: 1.15; margin-top: {px(14)}; }}
      .el.accent {{ color: {c["accent"]}; }} .el.pink {{ color: {c["accent2"]}; font-size: {px(44)}; }} .el.plain {{ color: {c["text"]}; }}
      .stat {{ text-align: center; }}
      .stb {{ position: relative; display: inline-block; font-family: "Mono"; font-weight: 700; font-size: {px(28)}; letter-spacing: .12em; color: {c["text"]}; margin-bottom: {px(40)}; }}
      .stb u {{ position: absolute; left: -4%; width: 108%; top: 52%; height: {px(5)}; background: {c["accent2"]}; transform-origin: left; transform: scaleX(0); }}
      .stv {{ display: flex; align-items: baseline; justify-content: center; gap: {px(22)}; }}
      .stv b {{ font-weight: 700; font-size: {px(200)}; line-height: 1; color: {c["accent"]}; }}
      .stv i {{ font-style: normal; font-weight: 600; font-size: {px(84)}; color: {c["text"]}; }}
      .stl {{ font-weight: 600; font-size: {px(36)}; color: {c["dim"]}; margin-top: {px(14)}; }}
      .endc {{ text-align: center; }}
      .wm {{ font-weight: 600; font-size: {px(86)}; }} .wm span {{ color: {c["accent2"]}; }}
      .sub {{ font-weight: 600; font-size: {px(36)}; margin-top: {px(26)}; }}
      .kick {{ font-family: "Mono"; font-weight: 700; font-size: {px(22)}; letter-spacing: .14em; color: {c["dim"]}; margin-top: {px(12)}; }}
      .btn {{ display: inline-block; margin-top: {px(44)}; background: {c["accent"]}; color: #0A1030; font-weight: 700; font-size: {px(36)}; padding: {px(18)} {px(48)}; border-radius: 999px; }}
      .url {{ margin-top: {px(40)}; font-size: {px(24)}; color: {c["dim"]}; }}
      {chr(10).join('      ' + x for x in css).strip()}
    </style>
  </head>
  <body>
    <div id="root" data-composition-id="main" data-start="0" data-duration="{duration:.3f}" data-width="{W}" data-height="{band_h}">
      {"".join(body)}
    </div>
    {meas}
    <script>
      const tl = gsap.timeline({{ paused: true }});
      {chr(10).join("      " + j for j in js).strip()}
      window.__timelines["main"] = tl;
      tl.seek(0);
    </script>
  </body>
</html>
"""


# ------------------------------------------------------------------ rendering (HyperFrames)

def write_project(proj, scenes, brand, res, W, band_h, cfg, duration, measure=False):
    """Write the HyperFrames project (page, fonts, animation library) into `proj`."""
    import json
    import shutil
    import render_motion as rm
    if proj.exists():
        shutil.rmtree(proj)
    (proj / "assets" / "fonts").mkdir(parents=True)
    fonts = []
    for fam, wt, key in (("Brand", 600, "semibold"), ("Mono", 500, "mono_medium"), ("Mono", 700, "mono")):
        src = res(brand["fonts"].get(key) or brand["fonts"].get("bold") or brand["fonts"]["regular"])
        shutil.copy(src, proj / "assets" / "fonts" / src.name)
        fonts.append((fam, wt, src.name))
    shutil.copy(rm.gsap_file(), proj / "assets" / "gsap.min.js")
    col = lambda k: brand["colors"][k]
    colors = {"accent": col("secondary"), "accent2": col("primary"), "text": col("text"), "dim": cfg["scene_dim"],
              "card": cfg["scene_card"], "border": cfg["scene_border"]}
    (proj / "index.html").write_text(build_page(scenes, colors, fonts, W, band_h, duration, measure), encoding="utf-8")
    (proj / "hyperframes.json").write_text(json.dumps({"name": "promo-scenes"}), encoding="utf-8")
    (proj / "meta.json").write_text(json.dumps({"id": "promo-scenes", "name": "promo-scenes"}), encoding="utf-8")


def measure_heights(scenes, brand, res, work, cfg, W=1080, band_h=864):
    """Height (design px) of each scene as the headless Chrome lays it out; None when HyperFrames is not installed."""
    import re
    import subprocess
    from pathlib import Path
    import render_motion as rm
    chrome = rm.chrome_binary()
    if not rm.status()["ready"] or not chrome:
        return None
    proj = Path(work).resolve() / "measure"
    shifted = [{**sc, "start": 0.0, "end": 5.0, "part_at": {}, "fit": 1.0, "top": 0} for sc in scenes]
    write_project(proj, shifted, brand, res, W, band_h, cfg, 6.0, measure=True)
    r = subprocess.run([chrome, "--headless", "--disable-gpu", "--no-sandbox", "--allow-file-access-from-files", "--virtual-time-budget=5000",
                        "--dump-dom", (proj / "index.html").as_uri()], capture_output=True, text=True, timeout=120)
    heights = {m.group(1): int(m.group(2)) for m in re.finditer(r'<div id="(s\d+)"[^>]*?data-h="(\d+)"', r.stdout)}
    if len(heights) != len(shifted):
        return None
    return [heights[f"s{i + 1}"] * 1080.0 / W for i in range(len(shifted))]


def render_overlay(scenes, brand, res, W, band_h, work, cfg, nice=True):
    """Render the scenes (voiceover + lead seconds; see render_promo.py) to a transparent WebM the size of the scene band.
    Returns (path, offset_seconds, error); the caller delays the overlay by `offset`."""
    from pathlib import Path
    import render_motion as rm
    st = rm.status()
    if not st["ready"]:
        return None, 0.0, f"{st['detail']} ({st['fix']})"
    t0 = max(0.0, min(sc["start"] for sc in scenes) - 0.2)
    t1 = max(sc["end"] for sc in scenes) + 0.1
    shifted = [{**sc, "start": sc["start"] - t0, "end": sc["end"] - t0, "part_at": {k: v - t0 for k, v in (sc.get("part_at") or {}).items()}} for sc in scenes]
    work = Path(work).resolve()
    proj = work / "scenes"
    write_project(proj, shifted, brand, res, W, band_h, cfg, t1 - t0)
    out = work / "scenes.webm"
    err = rm.hf_render(proj, out, nice)
    return (None, 0.0, err) if err else (out, t0, None)
