#!/usr/bin/env python3
"""Render a short clip in the "snap" template: light grid background, cards above, the speaker in a rounded window below
(cap and hair rising over the window's top edge), word-by-word captions with the spoken word on a pale box, and a few
full-frame moments with a blue tag pill. Modelled on the team's second reference reel.

Usage: render_snap.py --source source.json --clips clips.resolved.json --transcript transcript.json --analysis analysis.json
         --snap snap.json --id 1 --out-dir DIR [--preview] [--no-popout] [--brand brand.json]

snap.json (times are given as the words spoken in the clip, never as seconds, so the graphics follow the speech):
{"cover": {"title": "...", "subtitle": "...", "chips": ["claude-code", ...up to 8], "seconds": 2.6},
 "cards": [ {"kind": "tiles", "say": "words", "heading": "...", "chain": false,
             "tiles": [{"title": "...", "sub": "...", "icon": "bug", "say": "words"}]},
            {"kind": "stat", "say": "words", "value": 1.5, "decimals": 1, "unit": "years", "label": "...", "foot": "...", "dots": 18, "count_say": "words"} ],
 "full": [ {"say": "words", "seconds": 2.2, "pill": {"text": "...", "icon": "tag" | "n": "3"}} ] }
Never overwrites: use a fresh --out-dir. Prints JSON.
"""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _vlib import clip_keep, kept_before, load_json, words_of  # noqa: E402
import captions as cap  # noqa: E402
import render_motion as rm  # noqa: E402
import snap_page  # noqa: E402
from render_long import DEFAULT_BRAND, load_brand, measure_loudness, measured_duration, run_ffmpeg, split_by_clip  # noqa: E402

SKILL = Path(__file__).resolve().parent.parent
REF_W, REF_H = 720, 1280
# geometry in the reference's 720x1280 space (measured from the reference video)
WIN_X, WIN_W, WIN_TOP, WIN_R = 60, 600, 667, 28
POP = 130         # how far the speaker's head may rise above the window (reference: about 80 px; small margin so the head is never cut flat)
GRID, GRID_LINE, BG = 60, (222, 226, 230), (239, 237, 235)  # bgr is applied by the caller
MODEL = Path.home() / ".krithi" / "video" / "models" / "u2netp.onnx"
MODEL_URL = "https://github.com/danielgatis/rembg/releases/download/v0.0.0/u2netp.onnx"
MODEL_SHA256 = "309c8469258dda742793dce0ebea8e6dd393174f89934733ecc8b14c76f4ddd8"


def setup_model():
    """Download the small person-cutout model (4.6 MB, Apache 2.0) once. Run only after the user agrees."""
    import hashlib, urllib.request
    MODEL.parent.mkdir(parents=True, exist_ok=True)
    req = urllib.request.Request(MODEL_URL, headers={"User-Agent": "video-editor-setup"})
    data = urllib.request.urlopen(req, timeout=120).read()
    if hashlib.sha256(data).hexdigest() != MODEL_SHA256:
        print(json.dumps({"ok": False, "error": "downloaded model does not match the expected checksum; nothing saved"}))
        return 1
    MODEL.write_bytes(data)
    print(json.dumps({"ok": True, "model": str(MODEL), "bytes": len(data)}))
    return 0


def reexec_in_venv():
    try:
        import cv2  # noqa: F401
        import onnxruntime  # noqa: F401
        return
    except ImportError:
        pass
    from setup_env import venv_python
    vpy = venv_python()
    if vpy.exists() and not os.environ.get("VE_REEXEC"):
        os.environ["VE_REEXEC"] = "1"
        os.execv(str(vpy), [str(vpy), __file__, *sys.argv[1:]])


def norm(w):
    return re.sub(r"[^\w']", "", w.lower())


def find_say(words, phrase, after=0.0):
    """Start time of the first run of words that spells `phrase`, at or after `after`; None when not spoken."""
    toks = [norm(x) for x in phrase.split() if norm(x)]
    ws = [(norm(w["word"]), w) for w in words]
    for i in range(len(ws) - len(toks) + 1):
        if ws[i][1]["start"] < after - 1e-6:
            continue
        if all(ws[i + j][0] == toks[j] for j in range(len(toks))):
            return ws[i][1]["start"], ws[i + len(toks) - 1][1]["end"]
    return None


def make_background(W, H, path):
    import cv2
    import numpy as np
    sc = W / REF_W
    img = np.zeros((H, W, 3), np.uint8)
    img[:] = BG[::-1]
    step = GRID * sc
    line = np.array(GRID_LINE[::-1], np.uint8)
    for k in range(int(W / step) + 1):
        x = int(round(k * step))
        if x < W:
            img[:, x:x + max(1, int(round(1.6 * sc / 1.5)))] = line
    for k in range(int(H / step) + 1):
        y = int(round(k * step))
        if y < H:
            img[y:y + max(1, int(round(1.6 * sc / 1.5))), :] = line
    cv2.imwrite(str(path), img)


def make_window_mask(w, h, r, path):
    """Alpha for the window: rounded top corners, square bottom (the window runs off the bottom of the frame)."""
    import cv2
    import numpy as np
    m = np.zeros((h, w), np.uint8)
    cv2.rectangle(m, (0, r), (w, h), 255, -1)
    cv2.rectangle(m, (r, 0), (w - r, h), 255, -1)
    cv2.circle(m, (r, r), r, 255, -1)
    cv2.circle(m, (w - r, r), r, 255, -1)
    m = cv2.GaussianBlur(m, (0, 0), 0.8)
    cv2.imwrite(str(path), m)


def make_matte(win_video, out_path, W_in, H_in, fps, top_rows, step=1, skip=()):
    """A person matte for the top `top_rows` rows of the window video (everything below is opaque), as a gray video."""
    import cv2
    import numpy as np
    import onnxruntime as ort
    sess = ort.InferenceSession(str(MODEL), providers=["CPUExecutionProvider"])
    name = sess.get_inputs()[0].name
    cap_ = cv2.VideoCapture(str(win_video))
    proc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "gray", "-s", f"{W_in}x{H_in}", "-r", str(fps),
                             "-i", "-", "-c:v", "libx264", "-crf", "10", "-preset", "ultrafast", "-pix_fmt", "yuv420p", "-r", str(fps), str(out_path)],
                            stdin=subprocess.PIPE)
    mean, std = np.array([0.485, 0.456, 0.406], np.float32), np.array([0.229, 0.224, 0.225], np.float32)
    last, i = None, 0
    while True:
        ok, fr = cap_.read()
        if not ok:
            break
        hidden = any(a_ <= i / fps <= b_ for a_, b_ in skip)  # the speaker is not drawn in the window here
        if (i % step == 0 and not hidden) or last is None:
            crop = fr[:top_rows]
            x = cv2.resize(crop, (320, 320)).astype(np.float32)[:, :, ::-1] / 255.0
            x = ((x - mean) / std).transpose(2, 0, 1)[None].astype(np.float32)
            o = sess.run(None, {name: x})[0][0, 0]
            o = (o - o.min()) / max(o.max() - o.min(), 1e-6)
            m = cv2.resize(o, (W_in, top_rows), interpolation=cv2.INTER_LINEAR)
            m = np.clip((m - 0.4) / 0.35, 0, 1)  # firm up the edge a little
            k = max(3, int(round(W_in / 300)) | 1)
            m = cv2.GaussianBlur(cv2.erode(m, np.ones((k, k), np.uint8)), (0, 0), 0.9)  # pull the edge in a hair so no background halo shows
            full = np.full((H_in, W_in), 255, np.uint8)
            full[:top_rows] = (m * 255).astype(np.uint8)
            last = full
        proc.stdin.write(last.tobytes())
        i += 1
    cap_.release()
    proc.stdin.close()
    proc.wait()
    return proc.returncode == 0


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--setup", action="store_true", help="download the person-cutout model (ask the user first), then exit")
    ap.add_argument("--source")
    ap.add_argument("--clips")
    ap.add_argument("--transcript")
    ap.add_argument("--analysis")
    ap.add_argument("--snap")
    ap.add_argument("--id", type=int)
    ap.add_argument("--out-dir")
    ap.add_argument("--brand", default=str(DEFAULT_BRAND))
    ap.add_argument("--preview", action="store_true")
    ap.add_argument("--no-popout", action="store_true")
    ap.add_argument("--keep-work", action="store_true")
    ap.add_argument("--brand-quality", action="store_true", help="use the brand file's crf instead of the high-quality default (crf 8)")
    a = ap.parse_args()
    if a.setup:
        return setup_model()
    for k in ("source", "clips", "transcript", "snap", "id", "out_dir"):
        if getattr(a, k) is None:
            ap.error(f"--{k.replace('_', '-')} is required")
    reexec_in_venv()
    from reframe import detect, crop_box  # noqa: F401

    t_all = time.time()
    src, clips = load_json(a.source), load_json(a.clips)["clips"]
    transcript, analysis = load_json(a.transcript), (load_json(a.analysis) if a.analysis else None)
    spec = load_json(a.snap)
    brand, res = load_brand(a.brand)
    clip = next((c for c in clips if int(c["id"]) == a.id), None)
    if not clip or "start" not in clip:
        print(json.dumps({"ok": False, "error": "clip not found or not resolved"}))
        return 1
    out_root = Path(a.out_dir).resolve()
    if out_root.exists() and any(out_root.iterdir()):
        print(json.dumps({"ok": False, "error": f"{out_root} is not empty; use a new --out-dir"}))
        return 1
    work = out_root / "work"
    work.mkdir(parents=True, exist_ok=True)

    sizes = brand.get("output", {}).get("short", {})
    W, H = 1080, 1920
    fps, lufs = float(sizes.get("fps", 30)), float(sizes.get("lufs", -15))
    crf, preset = str(sizes.get("crf", 21)), str(sizes.get("preset", "veryfast"))
    piece_crf, piece_preset = str(sizes.get("piece_crf", 18)), str(sizes.get("piece_preset", "ultrafast"))
    if not a.brand_quality:  # flat graphics compress to few bits, so the brand crf can fall under the source bitrate; crf 8 passes check_quality
        crf, piece_crf = "8", "8"
    if a.preview:
        W, H, crf, preset, piece_crf, piece_preset = 540, 960, "28", "veryfast", "26", "superfast"
    sc = W / REF_W
    snapt = lambda t: round(t * fps) / fps
    warnings, steps, t_mark = [], {}, time.time()

    def mark(name):
        nonlocal t_mark
        now = time.time()
        steps[name] = round(steps.get(name, 0.0) + now - t_mark, 1)
        t_mark = now

    keep = clip_keep(clip, analysis)
    clipsrc = src["clips"]
    pieces = split_by_clip(keep, clipsrc)
    ranges = [(ls, le) for (_, ls, le) in pieces]
    timed = cap.retime(words_of(transcript), keep, dedupe=True)
    D = sum(snapt(le) - snapt(ls) for (_, ls, le) in pieces)

    # ------------------------------------------------------------ the graphics' timeline, from the words spoken
    def at(phrase, after=0.0, what=""):
        hit = find_say(timed, phrase, after)
        if hit is None:
            raise SystemExit(json.dumps({"ok": False, "error": f"the words \"{phrase}\" ({what}) are not spoken in this clip after {after:.1f}s"}))
        return hit

    cards, last = [], 0.0
    for c in spec.get("cards") or []:
        s, _ = at(c["say"], last, "card")
        cc = {**c, "start": max(0.0, s - 0.1)}
        if c["kind"] == "tiles":
            tl_last = cc["start"]
            tiles = []
            for t in c["tiles"]:
                ts, _ = at(t["say"], tl_last, "tile " + t["title"])
                tiles.append({**t, "at": ts})
                tl_last = ts
            cc["tiles"] = tiles
        elif c["kind"] == "stat":
            cc["at"], _ = at(c.get("count_say") or c["say"], cc["start"], "stat")
        cards.append(cc)
        last = s + 0.2
    for i, c in enumerate(cards):
        c["end"] = cards[i + 1]["start"] if i + 1 < len(cards) else D
    for c in cards:  # big tile grids take the whole screen, as in the reference: the speaker is hidden while they show
        if c["kind"] == "tiles" and (c.get("panel") == "full" or (c.get("panel") is None and len(c["tiles"]) >= 3)):
            c["panel"] = "full"
    cardonly = [[c["start"], c["end"]] for c in cards if c.get("panel") == "full"]
    full, pills, last = [], [], 0.0
    for f in spec.get("full") or []:
        s, _ = at(f["say"], last, "full-frame moment")
        fa, fb = max(0.0, s - 0.05), min(D, s - 0.05 + float(f.get("seconds", 2.2)))
        full.append([fa, fb])
        if f.get("pill"):
            pills.append({**f["pill"], "start": fa + 0.05, "end": fb})
        last = fb + 0.3
    cv = spec.get("cover")
    # captions: up to three words a group, the spoken word boxed
    groups = []
    for g in cap.group(timed, 3):
        # a line must fit the 720 px frame at 54 px type: split by character budget (about 18 letters)
        cur = []
        for w in g:
            if cur and sum(len(x["word"].rstrip(".,;:!?")) + 1 for x in cur) + len(w["word"].rstrip(".,;:!?")) > 18:
                groups.append(cur); cur = []
            cur.append(w)
        groups.append(cur)
    caps = []
    for gi, g in enumerate(groups):
        gs = g[0]["start"]
        ge = groups[gi + 1][0]["start"] if gi + 1 < len(groups) else g[-1]["end"] + 0.3
        ge = min(ge, g[-1]["end"] + 0.35)
        caps.append({"start": gs, "end": max(ge, gs + 0.1),
                     "words": [{"t": re.sub(r"[.,;:!?]+$", "", w["word"]), "s": w["start"], "e": max(w["end"], w["start"] + 0.06)} for w in g]})
    # ------------------------------------------------------------ 1. cut and crop each piece (window and full-frame)
    plan_w = detect(clipsrc[0]["path"], ranges, 1.0, WIN_W / float(REF_H - WIN_TOP + POP), zoom=1.15, face_at=0.45)
    plan_f = detect(clipsrc[0]["path"], ranges, 1.0, W / float(H))
    mark("face detection")
    ww, wh = int(round(WIN_W * sc)), int(round((REF_H - WIN_TOP + POP) * sc))
    ww, wh = ww // 2 * 2, wh // 2 * 2
    wl, fl = [], []
    for i, ((ci, ls, le), pw, pf) in enumerate(zip(pieces, plan_w["pieces"], plan_f["pieces"])):
        lsn, len_ = snapt(ls), snapt(le)
        d = max(len_ - lsn, 1 / fps)
        cw_, cf_ = pw["crop"], pf["crop"]
        fade = 0.012
        af = f"aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo,afade=t=in:st=0:d={fade},afade=t=out:st={max(d - fade, 0):.4f}:d={fade}"
        for tag, cx, (tw, th), lst in (("w", cw_, (ww, wh), wl), ("f", cf_, (W, H), fl)):
            pf_ = work / f"{tag}{i:04d}.mkv"
            cmd = ["-ss", f"{lsn:.4f}", "-i", clipsrc[ci]["path"], "-t", f"{d:.4f}", "-map", "0:v:0", "-map", "0:a:0",
                   "-vf", f"crop={cx['w']}:{cx['h']}:{cx['x']}:{cx['y']},scale={tw}:{th}:flags=lanczos,setsar=1,fps={fps},format=yuv420p",
                   "-af", af, "-c:v", "libx264", "-crf", piece_crf, "-preset", piece_preset, "-threads", "4", "-pix_fmt", "yuv420p",
                   "-r", str(fps), "-c:a", "pcm_s16le", "-ar", "48000", str(pf_)]
            code, err = run_ffmpeg(cmd)
            if code != 0:
                print(json.dumps({"ok": False, "error": f"ffmpeg failed on piece {i + 1}", "detail": err[-500:]}))
                return 1
            lst.append("file '" + str(pf_.resolve()).replace("'", "'\\''") + "'")
        print(f"piece {i + 1}/{len(pieces)}", file=sys.stderr, flush=True)
    for name, lst in (("win", wl), ("full", fl)):
        (work / f"{name}.txt").write_text("\n".join(lst) + "\n", encoding="utf-8")
        code, err = run_ffmpeg(["-f", "concat", "-safe", "0", "-i", str(work / f"{name}.txt"), "-c", "copy", str(work / f"{name}.mkv")])
        if code != 0:
            print(json.dumps({"ok": False, "error": f"concat {name} failed", "detail": err[-400:]}))
            return 1
    mark("cut and crop")

    # ------------------------------------------------------------ 2. the head pop-out matte
    popout = not a.no_popout
    if popout and not MODEL.exists():
        print(json.dumps({"ok": False, "error": f"person-cutout model missing ({MODEL}). Ask the user, then run: python3 render_snap.py --setup  (or pass --no-popout)"}))
        return 1
    if popout:
        top_rows = int(round((POP + 330) * sc))
        ok = make_matte(work / "win.mkv", work / "matte.mkv", ww, wh, fps, top_rows, 1, cardonly + full)
        if not ok:
            warnings.append("matte failed; no head pop-out")
            popout = False
    mark("person matte")

    # ------------------------------------------------------------ 3. the graphics overlay (HyperFrames)
    st = rm.status()
    if not st["ready"]:
        print(json.dumps({"ok": False, "error": "HyperFrames is not ready: " + st["detail"], "fix": st["fix"]}))
        return 1
    proj = (work / "hf").resolve()
    (proj / "assets" / "fonts").mkdir(parents=True)
    for f in (SKILL / "assets" / "snap" / "fonts").glob("*.woff2"):
        shutil.copy(f, proj / "assets" / "fonts" / f.name)
    for f in ("JetBrainsMono-Medium.ttf", "JetBrainsMono-Bold.ttf"):
        shutil.copy(SKILL / "assets" / "brand" / "fonts" / f, proj / "assets" / "fonts" / f)
    shutil.copy(rm.gsap_file(), proj / "assets" / "gsap.min.js")
    shutil.copy(res(brand["logo"]["square"]) if brand.get("logo", {}).get("square") else SKILL / "assets" / "brand" / "logo-square-alpha.png", proj / "assets" / "logo.png")
    page_spec = {"duration": D, "cover": ({**cv, "seconds": float(cv.get("seconds", 2.6))} if cv else None), "cards": cards, "pills": pills, "full": full, "cardonly": cardonly, "caps": caps}
    (proj / "index.html").write_text(snap_page.build(page_spec, W, H), encoding="utf-8")
    (proj / "hyperframes.json").write_text(json.dumps({"name": "snap"}), encoding="utf-8")
    (proj / "meta.json").write_text(json.dumps({"id": "snap", "name": "snap"}), encoding="utf-8")
    (work / "spec.json").write_text(json.dumps(page_spec, indent=1), encoding="utf-8")
    ov = work / "overlay.webm"
    err = rm.hf_render(proj, ov)
    if err:
        print(json.dumps({"ok": False, "error": err}))
        return 1
    mark("graphics (HyperFrames)")

    # ------------------------------------------------------------ 4. composite
    bg, mask = work / "bg.png", work / "mask.png"
    make_background(W, H, bg)
    make_window_mask(ww, int(round((REF_H - WIN_TOP) * sc)) // 2 * 2, int(round(WIN_R * sc)), mask)
    meas = measure_loudness(work / "win.txt", lufs)
    ln = (f"loudnorm=I={lufs}:TP=-1.5:LRA=11:measured_I={meas['input_i']}:measured_TP={meas['input_tp']}:measured_LRA={meas['input_lra']}:"
          f"measured_thresh={meas['input_thresh']}:offset={meas['target_offset']}:linear=true") if meas else f"loudnorm=I={lufs}:TP=-1.5:LRA=11"
    mark("loudness")
    win_h = int(round((REF_H - WIN_TOP) * sc)) // 2 * 2
    pop_px = wh - win_h
    wx, wy = int(round(WIN_X * sc)), int(round(WIN_TOP * sc))
    inputs = ["-loop", "1", "-framerate", str(fps), "-i", str(bg), "-i", str(work / "win.mkv"), "-i", str(work / "full.mkv"),
              "-c:v", "libvpx-vp9", "-i", str(ov), "-loop", "1", "-framerate", str(fps), "-i", str(mask)]
    en_card = "+".join(f"between(t\\,{fa:.3f}\\,{fb:.3f})" for fa, fb in cardonly) or "0"
    g = [f"[1:v]split=2[wa][wb]",
         f"[wa]crop={ww}:{win_h}:0:{pop_px},format=yuva420p[wc]",
         f"[4:v]format=gray[mk]",
         f"[wc][mk]alphamerge[wm]",
         f"[0:v][wm]overlay={wx}:{wy}:shortest=1:enable='not({en_card})'[b1]"]
    last = "[b1]"
    if popout:
        inputs += ["-i", str(work / "matte.mkv")]
        g += ["[5:v]format=gray[pm]", "[wb]format=yuva420p[wf]", "[wf][pm]alphamerge[wp]", f"{last}[wp]overlay={wx}:{wy - pop_px}:shortest=1:enable='not({en_card})'[b2]"]
        last = "[b2]"
    en = "+".join(f"between(t\\,{fa:.3f}\\,{fb:.3f})" for fa, fb in full) or "0"
    # each full-frame moment fades in over 0.3 s (and out over 0.25 s unless it runs to the end), instead of a hard cut
    if full:
        g.append(f"[2:v]split={len(full)}" + "".join(f"[fs{i}]" for i in range(len(full))))
        for i, (fa, fb) in enumerate(full):
            chain = f"[fs{i}]format=yuva420p,fade=t=in:st={fa:.3f}:d=0.3:alpha=1"
            if fb < D - 0.1:
                chain += f",fade=t=out:st={fb - 0.25:.3f}:d=0.25:alpha=1"
            g.append(chain + f"[fz{i}]")
            g.append(f"{last}[fz{i}]overlay=0:0:format=auto:shortest=1:eof_action=pass[fo{i}]")
            last = f"[fo{i}]"
    g += [f"{last}null[b3]",
          f"[3:v]format=yuva420p[ovl]", "[b3][ovl]overlay=0:0:format=auto:shortest=1,format=yuv420p[fv]",
          f"[1:a]{ln}[fa]"]
    script = work / "filtergraph.txt"
    script.write_text(";\n".join(g), encoding="utf-8")
    out_mp4 = out_root / "clip.mp4"
    code, err = run_ffmpeg([*inputs, "-filter_complex_script", str(script), "-map", "[fv]", "-map", "[fa]", "-t", f"{D:.3f}",
                            "-c:v", "libx264", "-crf", crf, "-preset", preset, "-pix_fmt", "yuv420p", "-r", str(fps),
                            "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
                            "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-movflags", "+faststart", str(out_mp4)])
    if code != 0:
        print(json.dumps({"ok": False, "error": "ffmpeg failed on the final pass", "detail": err[-900:], "filtergraph": str(script)}))
        return 1
    mark("final encode")
    for k, t in enumerate((0.8, max(3.0, cards[0]["start"] + 1.0) if cards else 3.0)):
        run_ffmpeg(["-ss", f"{t:.2f}", "-i", str(out_mp4), "-frames:v", "1", "-q:v", "2", str(out_root / f"frame{k}.png")])
    (out_root / "clip.srt").write_text(cap.to_srt(cap.group(timed)), encoding="utf-8")
    (out_root / "meta.md").write_text(f"# {clip['title']}\n\n**Post caption**\n\n{clip.get('caption', '')}\n\n**Why this moment**\n\n{clip.get('reason', '')}\n", encoding="utf-8")
    if not a.keep_work:
        shutil.rmtree(work, ignore_errors=True)
    print(json.dumps({"ok": True, "video": str(out_mp4), "expected_seconds": round(D, 3), "measured_seconds": measured_duration(out_mp4),
                      "seconds_taken": round(time.time() - t_all, 1), "step_seconds": steps, "warnings": warnings,
                      "full_frame_moments": [[round(x, 2), round(y, 2)] for x, y in full], "cards": [[c["kind"], round(c["start"], 2)] for c in cards]}, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
