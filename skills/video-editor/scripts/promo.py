"""The "promo" style: a short motion-graphics video with no camera footage, told by a voiceover.

Modelled on the team's product promo (a 52 s story with a header, a big title, animated scenes in the middle and
word-by-word captions in the lower third, on a purple-to-navy gradient). This module holds what is the same on every
frame: the gradient background, the small header line, the title, and the captions. The scenes (step two) go in the
middle, between the title and the captions.

render_promo.py uses this module. The proportions are in brand.json (shorts.promo); the defaults below are measured from
the reference at 1080x1920 and scale with the output size.
"""
import re

DEFAULTS = {
    "bg_top": "#38124F",       # gradient: purple at the top, navy at the bottom
    "bg_bottom": "#091027",
    "bg_glow": "#4A1A6B",      # a soft glow at the top centre
    "bg_curve": 3.3,           # how late the purple gives way to navy (higher = purple lasts longer)
    "bg_reach": 0.78,          # the gradient reaches the bottom colour this far down (share of the height)
    "header_em": 0.0142,       # header type size (em, share of the frame height)
    "header_y": 0.077,         # header centre (share of the height)
    "header_color": "#A79BC8",
    "header_spacing": 0.06,    # letter spacing, em
    "title_y": 0.119,          # title centre
    "title_em": 0.045,         # the title's type size (em, share of the height); it shrinks only when the title would be wider than title_max
    "title_max": 0.84,         # the widest the title may be (share of the width)
    "caption_em": 0.039,       # caption type size
    "caption_y": 0.675,        # caption centre
    "caption_width": 0.88,     # the widest a caption line may be (share of the width)
    "caption_words": 5,        # most words in one caption
    "caption_pause": 0.45,     # a pause this long (seconds) starts a new caption
    "caption_dim": "#5B5F8C",  # words not yet spoken
    "band_top_title": 0.175,   # scenes use the space from here (with a title) or from band_top (without) down to band_bottom,
    "band_top": 0.115,         # which stops above the captions (shares of the height)
    "band_bottom": 0.625,
    "scene_card": "#0F1B42",   # scene colours: boxes, their borders, and quiet text
    "scene_border": "#2A3568",
    "scene_dim": "#9097C4",
    "lead": 0.3,               # seconds of picture before the voice starts
    "tail": 0.8,               # seconds of picture after the last word
    "length": {"soft_min": 20, "soft_max": 90, "hard_min": 10, "hard_max": 150},
}

PUNCT_END = re.compile(r"[.,;:!?]['\")\]]*$")


def settings(brand):
    return {**DEFAULTS, **(brand.get("shorts", {}).get("promo") or {})}


def _rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def make_background(W, H, cfg, work, run_ffmpeg):
    """The gradient as one PNG. Returns (path, error)."""
    (r0, g0, b0), (r1, g1, b1), (rg, gg, bg) = _rgb(cfg["bg_top"]), _rgb(cfg["bg_bottom"]), _rgb(cfg["bg_glow"])
    t = f"pow(min(Y/({cfg['bg_reach']}*H),1),{cfg['bg_curve']})"
    glow = f"exp(-(pow(X-0.5*W,2)+pow(Y-0.02*H,2))/pow(0.75*W,2))"
    comp = lambda a, b, g: f"({a}+({b}-{a})*{t})+({g}-({a}+({b}-{a})*{t}))*0.2*{glow}*(1-{t})"
    out = work / "background.png"
    src = (f"color=c=black:s={W}x{H}:r=1:d=1,format=gbrp,"
           f"geq=r='{comp(r0, r1, rg)}':g='{comp(g0, g1, gg)}':b='{comp(b0, b1, bg)}'")
    code, err = run_ffmpeg(["-f", "lavfi", "-i", src, "-vf", "noise=alls=3:allf=u,format=yuv420p", "-frames:v", "1", str(out)])  # a little grain hides the banding of an 8-bit gradient
    return (out, None) if code == 0 else (None, err[-400:])


def style_lines(infos, fonts, H, cfg, white, header_col, outline="&H00000000&"):
    """ASS style lines. infos: {"mono", "bold"} -> (family, bold); fonts: the same keys -> fontmetrics.Font."""
    mf, mb = infos["mono"]
    bf, bb = infos["bold"]
    hs = int(H * cfg["header_em"] / fonts["mono"].em(1))
    cs = int(H * cfg["caption_em"] / fonts["bold"].em(1))
    st = lambda name, f, size, bold, col, spacing=0.0: (
        f"Style: {name},{f},{size},{col},&H00FFFFFF&,{outline},&H00000000&,{-1 if bold else 0},0,0,0,100,100,{spacing:.1f},0,1,0,0,5,0,0,0,1")
    return [st("PromoHeader", mf, hs, mb, header_col, cfg["header_spacing"] * H * cfg["header_em"]),
            st("PromoTitle", bf, 60, bb, white),
            st("PromoCap", bf, cs, bb, white)], hs, cs


def header_events(ev, W, H, text, cfg, safe, a, b):
    if text:
        ev(2, a, b, "PromoHeader", f"{{\\pos({W // 2},{int(H * cfg['header_y'])})\\fad(350,0)}}{safe(text.upper())}")


def title_size(F, text, W, H, cfg):
    """The ASS size for the title: a fixed size (as in the reference), made smaller only when the title would be wider than `title_max`."""
    base = 100
    w = max(F.width(text, base), 1.0)
    size = min(int(H * cfg["title_em"] / F.em(1)), int(base * W * cfg["title_max"] / w))
    return max(size, 20)


def title_events(ev, W, H, title, accent, F, cfg, safe, white, hi, a, b):
    """The title in white with the accent words in the highlight colour, centred near the top for the whole video.
    The title is optional: it belongs to the content (a product introduction wants one, most videos do not)."""
    if not title:
        return
    size = title_size(F, title, W, H, cfg)
    i = title.find(accent) if accent else -1
    if i >= 0:
        text = safe(title[:i]) + "{\\1c%s}" % hi + safe(accent) + "{\\1c%s}" % white + safe(title[i + len(accent):])
    else:
        text = safe(title)
    ev(3, a, b, "PromoTitle", f"{{\\an5\\fs{size}\\1c{white}\\pos({W // 2},{int(H * cfg['title_y'])})\\fad(450,0)}}{text}")


NUM_TAIL = re.compile(r"^[,.]\d+[.,;:!?]*$")
NUM_HEAD = re.compile(r"^[$£€]?\d[\d,.]*$")


def join_numbers(words):
    """Speech recognition splits written numbers into pieces ("4" ",200", "20" "%"); put them back together so a caption never
    starts with ",200" or shows "20 %". The merged word keeps the first piece's start and the last piece's end."""
    out = []
    for w in words:
        t = w["word"]
        if out and (NUM_TAIL.match(t) or t in ("%", "%.", "%,")) and NUM_HEAD.match(re.sub(r"[.,;:!?]+$", "", out[-1]["word"]) or "x"):
            prev = out[-1]
            out[-1] = {**prev, "word": prev["word"] + t, "end": w["end"]}
        else:
            out.append(dict(w))
    return out


def phrase_groups(words, F, size, max_w, cfg):
    """Break the spoken words into captions: at punctuation, at a pause, at the word limit, or when a line would be too wide."""
    groups, cur = [], []

    def flush():
        if cur:
            groups.append(list(cur))
            cur.clear()

    for w in words:
        if cur:
            text = " ".join(x["word"] for x in cur + [w])
            if len(cur) >= cfg["caption_words"] or w["start"] - cur[-1]["end"] > cfg["caption_pause"] or F.width(text, size) > max_w:
                flush()
        cur.append(w)
        if PUNCT_END.search(w["word"]):
            flush()
    flush()
    return groups


def _core(word):
    return re.sub(r"[^\w'/]+", "", word.lower())


def caption_events(ev, F, W, H, groups, cfg, white, dim, hi, safe, size, highlights=None, lead=0.0, end=None):
    """Word-by-word captions: the caption stays on screen as a whole phrase, the words already spoken are white (key words
    in the highlight colour) and the words still to come are dim. One event per word, all at the same spot."""
    keys = {_core(k) for k in (highlights or []) if k.strip()}
    keys |= {_core(x) for k in (highlights or []) for x in k.split()}
    cy = int(H * cfg["caption_y"])
    for gi, grp in enumerate(groups):
        shown = [safe(x["word"]) for x in grp]
        nxt = groups[gi + 1][0]["start"] if gi + 1 < len(groups) else None
        hold = grp[-1]["end"] + 0.35
        if nxt is not None:
            hold = min(hold, nxt)
        if end is not None:
            hold = min(hold, end - lead)
        for k, x in enumerate(grp):
            a = x["start"] if k else min(grp[0]["start"], x["start"])
            b = grp[k + 1]["start"] if k + 1 < len(grp) else hold
            if b <= a:
                continue
            parts = []
            for j, s in enumerate(shown):
                if j <= k:
                    col = hi if _core(grp[j]["word"]) in keys else white
                else:
                    col = dim
                parts.append("{\\1c%s}%s" % (col, s))
            ev(4, a + lead, b + lead, "PromoCap", "{\\an5\\fs%d\\pos(%d,%d)}%s" % (size, W // 2, cy, " ".join(parts)))


def check(promo, words, audio_seconds, cfg):
    """Check promo.json against the voiceover. Returns (errors, warnings, normalised promo)."""
    errors, warnings = [], []
    title = str(promo.get("title", "")).strip()
    accent = str(promo.get("accent", "")).strip()
    header = str(promo.get("header", "")).strip()
    if len(title) > 28:
        errors.append("title: at most 28 characters (or leave it out)")
    if accent and accent not in title:
        errors.append(f'accent "{accent}" is not part of the title (or there is no title)')
    if len(header) > 48:
        errors.append("header: at most 48 characters")
    hl = [str(h).strip() for h in promo.get("highlights") or [] if str(h).strip()]
    spoken = {_core(w["word"]) for w in words}
    for h in hl:
        if not all(_core(p) in spoken for p in h.split()):
            warnings.append(f'highlight "{h}" is never spoken, so it will not show')
    if not words:
        errors.append("the transcript has no words; transcribe the voiceover first")
    L = cfg["length"]
    total = audio_seconds + cfg["lead"] + cfg["tail"]
    if total > L["hard_max"] or total < L["hard_min"]:
        errors.append(f"length {total:.0f} s is outside {L['hard_min']} to {L['hard_max']} s")
    elif total > L["soft_max"] or total < L["soft_min"]:
        warnings.append(f"length {total:.0f} s is outside the usual {L['soft_min']} to {L['soft_max']} s")
    return errors, warnings, {"title": title, "accent": accent, "header": header, "highlights": hl}
