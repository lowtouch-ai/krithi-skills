"""The HyperFrames page for the "snap" short-form template (grid background, speaker window, cards above).

Everything is designed in the reference's own 720x1280 coordinates and scaled to the output with one CSS transform, so the
numbers below can be compared with the reference frame by frame. Fonts: Inter (assets/snap/fonts) and JetBrains Mono.
"""
import html
import json

REF_W, REF_H = 720, 1280
BLUE = "#0095FE"
INK = "#101114"
GREY = "#6B7079"

# 24x24 line icons (stroke, no fill), the inside of an <svg viewBox="0 0 24 24">
ICONS = {
    "question": '<circle cx="12" cy="12" r="9"/><path d="M9.6 9.4a2.5 2.5 0 1 1 3.6 2.3c-.8.4-1.2 1-1.2 1.8"/><path d="M12 17h.01"/>',
    "flask": '<path d="M9 3h6M10 3v6l-5 9a2 2 0 0 0 1.8 3h10.4a2 2 0 0 0 1.8-3l-5-9V3"/><path d="M7.5 15h9"/>',
    "eye": '<path d="M2 12s4-7 10-7 10 7 10 7-4 7-10 7S2 12 2 12z"/><circle cx="12" cy="12" r="3"/>',
    "bug": '<ellipse cx="12" cy="13.5" rx="5" ry="6"/><path d="M12 7.5V5M9 7l-2-2M15 7l2-2M7 13H3M17 13h4M7.5 18l-3 2M16.5 18l3 2"/>',
    "shield": '<path d="M12 3l8 3v6c0 5-3.5 8-8 9-4.5-1-8-4-8-9V6l8-3z"/><path d="M9 12l2 2 4-4"/>',
    "terminal": '<rect x="3" y="4" width="18" height="16" rx="2"/><path d="M7 10l3 2-3 2M12 15h5"/>',
    "code": '<path d="M8 8l-4 4 4 4M16 8l4 4-4 4M14 5l-4 14"/>',
    "clock": '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
    "layers": '<path d="M12 3l9 5-9 5-9-5 9-5z"/><path d="M3 13l9 5 9-5"/>',
    "gauge": '<path d="M4 17a9 9 0 1 1 16 0"/><path d="M12 17l4-6"/>',
    "coins": '<circle cx="12" cy="12" r="9"/><path d="M12 7v10M9.5 9.8c0-1 1-1.6 2.5-1.6s2.5.6 2.5 1.6-1 1.5-2.5 1.8-2.5.7-2.5 1.8 1 1.6 2.5 1.6 2.5-.6 2.5-1.6"/>',
    "file": '<path d="M6 3h8l4 4v14H6z"/><path d="M14 3v4h4M9 12h6M9 16h6"/>',
    "bot": '<rect x="5" y="8" width="14" height="10" rx="2"/><path d="M12 8V4M9 13h.01M15 13h.01M3 12v3M21 12v3"/>',
    "list": '<path d="M9 6h11M9 12h11M9 18h11M4 6h.01M4 12h.01M4 18h.01"/>',
    "tag": '<path d="M3 12V4h8l10 10-8 8L3 12z"/><circle cx="7.5" cy="8.5" r="1"/>',
    "spark": '<path d="M12 3v4M12 17v4M3 12h4M17 12h4M5.6 5.6l2.8 2.8M15.6 15.6l2.8 2.8M18.4 5.6l-2.8 2.8M8.4 15.6l-2.8 2.8"/>',
    "check": '<path d="M5 12.5l4.5 4.5L19 7.5"/>',
    "alert": '<path d="M12 3l10 18H2L12 3z"/><path d="M12 10v5M12 18h.01"/>',
}


def icon(name, size, stroke=2.0, color="currentColor"):
    body = ICONS.get(name, ICONS["spark"])
    return (f'<svg width="{size}" height="{size}" viewBox="0 0 24 24" fill="none" stroke="{color}" stroke-width="{stroke}" '
            f'stroke-linecap="round" stroke-linejoin="round">{body}</svg>')


def e(s):
    return html.escape(str(s), quote=True)


CSS = f"""
* {{ margin: 0; padding: 0; box-sizing: border-box; }}
html, body {{ overflow: hidden; background: transparent; }}
#stage {{ position: absolute; left: 0; top: 0; width: {REF_W}px; height: {REF_H}px; transform-origin: 0 0; font-family: "Inter", sans-serif; color: {INK}; }}
.clip {{ position: absolute; left: 0; top: 0; width: {REF_W}px; height: {REF_H}px; }}
.abs {{ position: absolute; }}
.mono {{ font-family: "Mono", monospace; }}

/* cover */
.cover-pill {{ left: 80px; top: 128px; width: 560px; height: 108px; border-radius: 22px; background: linear-gradient(180deg,#14A0FF,{BLUE}); display: flex; align-items: center; justify-content: center;
  color: #fff; font-weight: 900; font-size: 64px; letter-spacing: -0.055em; box-shadow: 0 10px 28px rgba(0,149,254,.32); white-space: nowrap; }}
.cover-sub {{ left: 0; width: {REF_W}px; top: 242px; text-align: center; font-weight: 900; font-size: 56px; letter-spacing: -0.055em; color: {INK}; line-height: 62px; }}
.chip {{ background: #fff; border-radius: 10px; height: 50px; padding: 0 17px; display: flex; align-items: center; font-family: "Mono", monospace; font-weight: 700; font-size: 26px; color: {INK};
  box-shadow: 0 4px 12px rgba(30,40,70,.13); white-space: nowrap; }}
.chip i {{ color: {BLUE}; font-style: normal; margin-right: 2px; }}
.logo-dot {{ width: 74px; height: 74px; border-radius: 50%; background: #fff; box-shadow: 0 6px 18px rgba(30,40,70,.18); display: flex; align-items: center; justify-content: center; }}
.logo-dot img {{ width: 46px; height: 46px; object-fit: contain; }}

/* tiles card ("checklist grid") */
.heading {{ left: 0; width: {REF_W}px; top: 124px; text-align: center; font-weight: 800; font-size: 27px; letter-spacing: -0.035em; }}
.heading u {{ display: block; margin: 7px auto 0; width: 92px; height: 4px; border-radius: 3px; background: {BLUE}; }}
.tile {{ background: #fff; border-radius: 18px; box-shadow: 0 6px 20px rgba(30,40,70,.10); border: 2.5px solid transparent; }}
.tile .ic {{ position: absolute; left: 20px; top: 20px; width: 54px; height: 54px; border-radius: 13px; background: #E8F3FF; color: {BLUE}; display: flex; align-items: center; justify-content: center; }}
.tile .tt {{ position: absolute; left: 22px; right: 16px; font-weight: 800; font-size: 25px; line-height: 27px; letter-spacing: -0.035em; }}
.tile .sub {{ position: absolute; left: 22px; right: 12px; font-family: "Mono", monospace; font-weight: 600; font-size: 13px; color: {BLUE}; white-space: nowrap; }}
.tile .tick {{ position: absolute; right: 16px; top: 16px; width: 26px; height: 26px; border-radius: 50%; border: 2px solid #D3D7DE; background: #fff; display: flex; align-items: center; justify-content: center; color: #fff; }}
.tile .tick svg {{ opacity: 0; }}
.tile .ic.big {{ left: 24px; top: 24px; width: 80px; height: 80px; border-radius: 20px; }}
.tile .tick.big {{ right: 20px; top: 22px; width: 32px; height: 32px; }}
.tile .tt.big {{ left: 26px; right: 18px; font-size: 30px; line-height: 32px; letter-spacing: -0.04em; }}
.tile .sub.big {{ left: 26px; font-size: 15px; }}
.chev {{ width: 26px; height: 26px; border-radius: 50%; background: {BLUE}; color: #fff; display: flex; align-items: center; justify-content: center; box-shadow: 0 3px 10px rgba(0,149,254,.4); }}

/* stat card */
.card {{ left: 60px; width: 600px; background: #fff; border-radius: 28px; box-shadow: 0 10px 30px rgba(30,40,70,.12); overflow: hidden; }}
.bignum {{ font-weight: 900; font-size: 112px; letter-spacing: -0.06em; line-height: 1; }}
.unit {{ font-weight: 800; font-size: 40px; letter-spacing: -0.04em; color: {BLUE}; }}
.lab {{ font-weight: 600; font-size: 24px; letter-spacing: -0.02em; color: {GREY}; line-height: 30px; }}
.dot {{ width: 25px; height: 25px; border-radius: 50%; background: #D5D8DD; }}

/* tag pill */
.tagpill {{ height: 78px; padding: 0 26px 0 16px; border-radius: 22px; background: linear-gradient(180deg,#1AA2FF,{BLUE}); color: #fff; display: flex; align-items: center; gap: 12px;
  font-weight: 800; font-size: 35px; letter-spacing: -0.045em; box-shadow: 0 8px 22px rgba(0,149,254,.4); white-space: nowrap; }}
.tagpill .bd {{ width: 48px; height: 48px; border-radius: 14px; background: #fff; color: {BLUE}; display: flex; align-items: center; justify-content: center; font-weight: 800; font-size: 25px; }}

/* captions */
.capgrp {{ left: 0; width: {REF_W}px; top: 1004px; height: 88px; display: flex; justify-content: center; align-items: center; gap: 11px; }}
.cw {{ font-weight: 600; font-size: 54px; letter-spacing: -0.03em; line-height: 1; padding: 6px 11px 8px; border-radius: 11px; color: #fff;
  text-shadow: 0 0 3px rgba(0,0,0,.75), 0 2px 8px rgba(0,0,0,.7), 0 3px 14px rgba(0,0,0,.45); white-space: nowrap; background: rgba(241,239,236,0); }}
.dk .cw {{ color: {INK}; text-shadow: none; }}
"""


def build(spec, W, H, fonts_dir_rel="assets/fonts", logo_rel="assets/logo.png"):
    """spec: {duration, cover, cards:[{start,end,kind,...}], pills:[{start,end,...}], full:[[a,b]], caps:[{start,end,words:[{t,s,e}]}]}
    Times are overlay seconds. Returns the page HTML."""
    D = spec["duration"]
    SC = W / REF_W
    full = spec.get("full") or []
    body, js = [], []
    n = 0

    def clip(inner, start, end, track=0, cid=None):
        nonlocal n
        n += 1
        cid = cid or f"k{n}"
        body.append(f'<div id="{cid}" class="clip" data-start="{max(0.0, start):.3f}" data-duration="{max(0.05, end - max(0.0, start)):.3f}" data-track-index="{track}">{inner}</div>')
        return cid

    def hide_in_full(sel, a, b):
        for fa, fb in full:
            if fa < b and fb > a:
                js.append(f'tl.set("{sel}", {{autoAlpha: 0}}, {max(fa, a):.3f});')
                if fb < b:
                    js.append(f'tl.set("{sel}", {{autoAlpha: 1}}, {fb:.3f});')

    # ---------------------------------------------------------------- cover
    cv = spec.get("cover")
    if cv:
        a, b = 0.0, float(cv["seconds"])
        chips = cv.get("chips") or []
        rows = [chips[0:3], chips[3:4] + chips[4:5], chips[5:8]]
        parts = [f'<div class="abs cover-pill" id="cvp">{e(cv["title"])}</div>',
                 f'<div class="abs cover-sub" id="cvs">{e(cv["subtitle"])}</div>']
        rot = [-3, 2, -2, 2, -3, 3, -2, 2]
        ids = []
        ys = [326, 396, 466]
        ci = 0
        for r, row in enumerate(rows):
            cells = []
            for k, ch in enumerate(row):
                cid = f"ch{ci}"
                ids.append(cid)
                cells.append(f'<div class="chip" id="{cid}" style="transform: rotate({rot[ci % 8]}deg)"><i>/</i>{e(ch)}</div>')
                ci += 1
                if r == 1 and k == 0:
                    cells.append(f'<div class="logo-dot" id="cvl"><img src="{logo_rel}"></div>')
            if r == 1 and len(row) == 1:
                cells.append(f'<div class="logo-dot" id="cvl"><img src="{logo_rel}"></div>')
            parts.append(f'<div class="abs" style="left:0; width:{REF_W}px; top:{ys[r] - (14 if r == 1 else 0)}px; display:flex; justify-content:center; align-items:center; gap:14px">{"".join(cells)}</div>')
        clip("".join(parts), a, b, 3, "cover")
        js.append('tl.from("#cvp", {y: -26, opacity: 0, scale: .92, duration: .38, ease: "back.out(1.6)"}, 0.0);')
        js.append('tl.from("#cvs", {y: 18, opacity: 0, duration: .34, ease: "power3.out"}, 0.14);')
        for i, cid in enumerate(ids):
            js.append(f'tl.from("#{cid}", {{y: 22, opacity: 0, scale: .85, duration: .3, ease: "back.out(1.7)"}}, {0.3 + i * 0.05:.2f});')
        js.append('tl.from("#cvl", {scale: 0, opacity: 0, duration: .32, ease: "back.out(2)"}, 0.45);')
        js.append(f'tl.to("#cover", {{opacity: 0, y: -14, duration: .22, ease: "power2.in"}}, {max(a, b - 0.22):.3f});')

    # ---------------------------------------------------------------- cards
    for ci, c in enumerate(spec.get("cards") or [], 1):
        a, b = c["start"], c["end"]
        cid = f"card{ci}"
        if c["kind"] == "tiles":
            tiles = c["tiles"]
            ntile = len(tiles)
            fullpanel = c.get("panel") == "full"
            cols = 1 if ntile == 1 else 2
            tw = 280 if cols == 2 else 400
            th = 275 if fullpanel else 250
            gx, gy = (40, 50) if fullpanel else (40, 40)
            top = 250 if fullpanel else 196
            head_y = 150 if fullpanel else 124
            inner = [f'<div class="abs heading" id="{cid}h" style="top:{head_y}px">{e(c["heading"])}<u></u></div>']
            xs0 = (REF_W - (cols * tw + (cols - 1) * gx)) / 2
            pos = []
            for ti, t in enumerate(tiles):
                r, k = divmod(ti, cols)
                x = xs0 + k * (tw + gx)
                y = top + r * (th + gy)
                if cols == 2 and ntile % 2 == 1 and ti == ntile - 1:
                    x = (REF_W - tw) / 2
                pos.append((x, y))
                inner.append(
                    f'<div class="abs tile" id="{cid}t{ti}" style="left:{x:.0f}px; top:{y:.0f}px; width:{tw}px; height:{th}px">'
                    f'<div class="ic big">{icon(t.get("icon", "spark"), 40)}</div>'
                    f'<div class="tick big" id="{cid}k{ti}">{icon("check", 18, 3.2)}</div>'
                    f'<div class="tt big" style="bottom:{58 if t.get("sub") else 30}px">{e(t["title"])}</div>'
                    + (f'<div class="sub big" style="bottom:24px">{e(t["sub"])}</div>' if t.get("sub") else "") + '</div>')
            if c.get("chain") and ntile > 1:
                right = '<svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="#fff" stroke-width="3.4" stroke-linecap="round" stroke-linejoin="round"><path d="M9 5l7 7-7 7"/></svg>'
                down = '<svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="#fff" stroke-width="3.4" stroke-linecap="round" stroke-linejoin="round"><path d="M5 9l7 7 7-7"/></svg>'
                for ti in range(ntile - 1):
                    (x1, y1), (x2, y2) = pos[ti], pos[ti + 1]
                    if abs(y1 - y2) < 1:
                        cx, cy, arr = x1 + tw + gx / 2, y1 + th / 2, right
                    else:
                        cx, cy, arr = REF_W / 2 if x2 > x1 + 1 or cols == 1 else x1 + tw / 2, y1 + th + gy / 2, down
                    inner.append(f'<div class="abs chev" id="{cid}a{ti}" style="left:{cx - 13:.0f}px; top:{cy - 13:.0f}px">{arr}</div>')
            clip(f'<div id="{cid}" class="abs" style="left:0;top:0;width:{REF_W}px;height:{REF_H}px">{"".join(inner)}</div>', a, b, 0, cid + "w")
            js.append(f'tl.from("#{cid}h", {{y: -16, opacity: 0, duration: .26, ease: "power3.out"}}, {a:.3f});')
            for ti, t in enumerate(tiles):
                js.append(f'tl.from("#{cid}t{ti}", {{y: 34, opacity: 0, scale: .94, duration: .3, ease: "back.out(1.5)"}}, {a + 0.05 + ti * 0.07:.3f});')
                if c.get("chain") and ti < ntile - 1:
                    js.append(f'tl.from("#{cid}a{ti}", {{scale: 0, duration: .22, ease: "back.out(2)"}}, {a + 0.2 + ti * 0.07:.3f});')
                s_ = max(a, t["at"] - 0.05)
                nxt = tiles[ti + 1]["at"] - 0.05 if ti + 1 < ntile else s_ + 1.4
                js.append(f'tl.to("#{cid}t{ti}", {{borderColor: "{BLUE}", duration: .15}}, {s_:.3f});')
                js.append(f'tl.to("#{cid}k{ti}", {{backgroundColor: "{BLUE}", borderColor: "{BLUE}", duration: .15}}, {s_:.3f});')
                js.append(f'tl.to("#{cid}k{ti} svg", {{opacity: 1, duration: .1}}, {s_ + 0.05:.3f});')
                js.append(f'tl.fromTo("#{cid}k{ti}", {{scale: 1}}, {{scale: 1.25, duration: .12, yoyo: true, repeat: 1, immediateRender: false}}, {s_:.3f});')
                js.append(f'tl.to("#{cid}t{ti}", {{borderColor: "rgba(0,149,254,0)", duration: .25}}, {max(s_ + 0.4, min(nxt, b - 0.3)):.3f});')
        elif c["kind"] == "stat":
            dots = int(c.get("dots", 18))
            cols_d = int(c.get("dot_cols", 6))
            dot_html = "".join(f'<div class="dot" id="{cid}d{i}"></div>' for i in range(dots))
            inner = (f'<div class="abs card" id="{cid}" style="top:128px; height:{c.get("height", 340)}px">'
                     f'<div class="abs" style="left:38px; top:50px; width:{cols_d * 25 + (cols_d - 1) * 9}px; display:grid; grid-template-columns: repeat({cols_d}, 25px); gap: 9px">{dot_html}</div>'
                     f'<div class="abs" style="left:292px; top:44px; display:flex; align-items: baseline; gap: 8px"><span class="bignum" id="{cid}n">0</span><span class="unit">{e(c["unit"])}</span></div>'
                     f'<div class="abs lab" style="left:304px; top:176px; width:270px">{e(c["label"])}</div>'
                     f'<div class="abs lab mono" style="left:38px; top:{c.get("height", 340) - 62}px; width:524px; color:{BLUE}; font-size:19px; font-weight:600">{e(c.get("foot", ""))}</div></div>')
            clip(inner, a, b, 0, cid + "w")
            js.append(f'tl.from("#{cid}", {{y: 30, opacity: 0, scale: .95, duration: .3, ease: "back.out(1.4)"}}, {a:.3f});')
            val, dec = float(c["value"]), int(c.get("decimals", 0))
            t0, t1 = c["at"], c["at"] + 1.5
            js.append(f'(function(){{ const o = {{v: 0}}; const el = document.getElementById("{cid}n"); '
                      f'tl.to(o, {{v: {val}, duration: {t1 - t0:.2f}, ease: "power2.out", onUpdate: function(){{ el.textContent = o.v.toFixed({dec}); }}}}, {t0:.3f}); }})();')
            for i in range(dots):
                js.append(f'tl.to("#{cid}d{i}", {{backgroundColor: "{BLUE}", duration: .12}}, {t0 + (t1 - t0) * (i + 1) / dots * 0.9:.3f});')
        hide_in_full(f"#{cid}w", a, b)

    # ---------------------------------------------------------------- tag pills (full-frame moments)
    for pi, p in enumerate(spec.get("pills") or [], 1):
        a, b = p["start"], p["end"]
        pid = f"pill{pi}"
        badge = f'<div class="bd">{e(p["n"])}</div>' if p.get("n") else f'<div class="bd">{icon(p.get("icon", "tag"), 26, 2.4)}</div>'
        clip(f'<div id="{pid}" class="abs tagpill" style="left:50%; top:880px; transform: translateX(-50%) rotate(-1.5deg)">{badge}<span>{e(p["text"])}</span></div>', a, b, 2, pid + "w")
        js.append(f'tl.from("#{pid}", {{y: 28, opacity: 0, scale: .85, duration: .3, ease: "back.out(1.7)"}}, {a:.3f});')

    # ---------------------------------------------------------------- captions
    for gi, g in enumerate(spec.get("caps") or []):
        a, b = g["start"], g["end"]
        gid = f"cg{gi}"
        words = "".join(f'<span class="cw" id="{gid}w{k}">{e(w["t"])}</span>' for k, w in enumerate(g["words"]))
        dark = any(fa <= (a + b) / 2 <= fb for fa, fb in (spec.get("cardonly") or []))
        clip(f'<div class="abs capgrp{" dk" if dark else ""}">{words}</div>', a, b, 1, gid)
        for k, w in enumerate(g["words"]):
            if dark:
                js.append(f'tl.set("#{gid}w{k}", {{backgroundColor: "rgba(16,17,20,1)", color: "#fff"}}, {w["s"]:.3f});')
                js.append(f'tl.set("#{gid}w{k}", {{backgroundColor: "rgba(16,17,20,0)", color: "{INK}"}}, {w["e"]:.3f});')
            else:
                js.append(f'tl.set("#{gid}w{k}", {{backgroundColor: "rgba(241,239,236,1)", color: "{INK}", textShadow: "none"}}, {w["s"]:.3f});')
                js.append(f'tl.set("#{gid}w{k}", {{backgroundColor: "rgba(241,239,236,0)", color: "#fff", textShadow: "0 0 3px rgba(0,0,0,.75), 0 2px 8px rgba(0,0,0,.7), 0 3px 14px rgba(0,0,0,.45)"}}, {w["e"]:.3f});')

    faces = (f'@font-face {{ font-family: "Inter"; font-weight: 500; src: url("{fonts_dir_rel}/inter-latin-500-normal.woff2"); }}\n'
             f'@font-face {{ font-family: "Inter"; font-weight: 600; src: url("{fonts_dir_rel}/inter-latin-600-normal.woff2"); }}\n'
             f'@font-face {{ font-family: "Inter"; font-weight: 700; src: url("{fonts_dir_rel}/inter-latin-700-normal.woff2"); }}\n'
             f'@font-face {{ font-family: "Inter"; font-weight: 800; src: url("{fonts_dir_rel}/inter-latin-800-normal.woff2"); }}\n'
             f'@font-face {{ font-family: "Inter"; font-weight: 900; src: url("{fonts_dir_rel}/inter-latin-900-normal.woff2"); }}\n'
             f'@font-face {{ font-family: "Mono"; font-weight: 600; src: url("{fonts_dir_rel}/JetBrainsMono-Medium.ttf"); }}\n'
             f'@font-face {{ font-family: "Mono"; font-weight: 700; src: url("{fonts_dir_rel}/JetBrainsMono-Bold.ttf"); }}\n')
    return f"""<!doctype html>
<html lang="en"><head><meta charset="UTF-8" />
<meta name="viewport" content="width={W}, height={H}" />
<script src="assets/gsap.min.js"></script>
<style>
{faces}
{CSS}
html, body {{ width: {W}px; height: {H}px; }}
</style></head>
<body>
<div id="root" data-composition-id="main" data-start="0" data-duration="{D:.3f}" data-width="{W}" data-height="{H}">
<div id="stage" style="transform: scale({SC})">
{"".join(body)}
</div></div>
<script>
const tl = gsap.timeline({{ paused: true }});
{chr(10).join(js)}
window.__timelines["main"] = tl;
tl.seek(0);
</script></body></html>
"""
