#!/usr/bin/env python3
"""Render a "promo": a vertical motion-graphics video told by a voiceover, with no camera footage. Needs ffmpeg (libass, libx264).

Usage: render_promo.py --audio voice.mp3 --transcript transcript.json --promo promo.json --out-dir DIR
         [--brand brand.json] [--preview] [--check] [--keep-work]

The voiceover is any audio file (MP3, WAV, M4A, or the audio of a video). Transcribe it first with probe.py and
transcribe.py so every word has a time. promo.json:
  {"title": "Meet Krithi", "accent": "Krithi", "header": "LOWTOUCH.AI · AGENTIC SDLC", "highlights": ["Krithi", "approves"]}
All of title, accent and header are optional. The title belongs to the content (leave it out unless one thing is being
introduced); the header defaults to the brand's line (brand.json shorts.promo.header, else the brand name).
The picture is a purple-to-navy gradient with the header and title at the top and word-by-word captions in the lower
third; the words already spoken are white, key words (highlights) in the brand's accent colour and the rest dim.
Writes DIR/promo.mp4, DIR/promo.srt and DIR/cover.png. --check only validates. Never overwrites: use a fresh --out-dir.
Prints JSON.
"""
import argparse
import json
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _vlib import load_json, words_of  # noqa: E402
from fontmetrics import Font  # noqa: E402
import captions as cap  # noqa: E402
import promo as pm  # noqa: E402
import promo_scenes as ps  # noqa: E402
from validate_clips import find_phrase  # noqa: E402
from render_long import (DEFAULT_BRAND, ass_color, ass_time, esc, font_info, load_brand,  # noqa: E402
                         measure_loudness, measured_duration, run_ffmpeg)


def build_ass(brand, res, W, H, words, p, cfg, total):
    colors = brand["colors"]
    col = lambda n: colors.get(n, n if str(n).startswith("#") else "#FFFFFF")
    fonts = brand["fonts"]
    white, hi = ass_color(col("text")), ass_color(col("secondary"))
    dim = ass_color(cfg["caption_dim"])
    mono_path = res(fonts.get("mono_medium", fonts.get("mono", fonts["regular"])))
    bold_path = res(fonts["bold"])
    Fm, Fb = Font(mono_path), Font(bold_path)
    styles, _hs, cs = pm.style_lines({"mono": font_info(mono_path), "bold": font_info(bold_path)}, {"mono": Fm, "bold": Fb},
                                     H, cfg, white, ass_color(cfg["header_color"]))
    L = ["[Script Info]", "ScriptType: v4.00+", f"PlayResX: {W}", f"PlayResY: {H}", "WrapStyle: 0", "ScaledBorderAndShadow: yes", "",
         "[V4+ Styles]",
         "Format: Name,Fontname,Fontsize,PrimaryColour,SecondaryColour,OutlineColour,BackColour,Bold,Italic,Underline,StrikeOut,ScaleX,ScaleY,Spacing,Angle,BorderStyle,Outline,Shadow,Alignment,MarginL,MarginR,MarginV,Encoding",
         *styles, "", "[Events]", "Format: Layer,Start,End,Style,Name,MarginL,MarginR,MarginV,Effect,Text"]
    ev = lambda layer, a, b, style, text: L.append(f"Dialogue: {layer},{ass_time(a)},{ass_time(b)},{style},,0,0,0,,{text}")
    safe = lambda s: s.replace("{", "(").replace("}", ")").replace("\\", "")
    pm.header_events(ev, W, H, p["header"], cfg, safe, 0.0, total)
    pm.title_events(ev, W, H, p["title"], p["accent"], Fb, cfg, safe, white, hi, 0.0, total)
    groups = pm.phrase_groups(pm.join_numbers(words), Fb, cs, W * cfg["caption_width"], cfg)
    pm.caption_events(ev, Fb, W, H, groups, cfg, white, dim, hi, safe, cs, p["highlights"], cfg["lead"], total)
    return "\n".join(L) + "\n", groups


def main():
    t0 = time.time()
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--audio", required=True)
    ap.add_argument("--transcript", required=True)
    ap.add_argument("--promo", required=True)
    ap.add_argument("--out-dir")
    ap.add_argument("--brand", default=str(DEFAULT_BRAND))
    ap.add_argument("--preview", action="store_true")
    ap.add_argument("--motion", choices=["auto", "off", "on"], default="auto",
                    help="auto: draw the scenes with HyperFrames when it is installed (the scenes are skipped otherwise); on: fail if it is not; off: no scenes")
    ap.add_argument("--check", action="store_true", help="only check promo.json against the voiceover")
    ap.add_argument("--keep-work", action="store_true")
    a = ap.parse_args()

    def die(msg, **kw):
        print(json.dumps({"ok": False, "error": msg, **kw}))
        return 1

    try:
        brand, res = load_brand(a.brand)
        promo = load_json(a.promo)
        words = words_of(load_json(a.transcript))
    except (OSError, ValueError, KeyError) as e:
        return die(f"cannot read input: {e}")
    if not Path(a.audio).is_file():
        return die(f"voiceover not found: {a.audio}")
    cfg = pm.settings(brand)
    secs = measured_duration(a.audio)
    if not secs:
        return die("cannot read the voiceover's length (is it an audio file?)")
    errors, warnings, p = pm.check(promo, words, secs, cfg)
    if "header" not in promo:  # the header line is the brand's, unless the file says otherwise (an empty string turns it off)
        p["header"] = str(cfg.get("header") or brand.get("name", "")).strip()
    if errors:
        return die("promo.json has problems", errors=errors, warnings=warnings)
    band_top, band_bottom = ps.band(1920, cfg, bool(p["title"]))
    scenes = []
    if promo.get("scenes"):
        s_err = []
        scenes = ps.resolve(promo, words, secs, s_err, warnings, find_phrase, band_bottom - band_top)
        ps.fill_end_defaults(scenes, brand)
        customs = [sc for sc in scenes if sc["type"] == "custom"]
        if customs and not s_err:
            import tempfile
            with tempfile.TemporaryDirectory() as tmpd:
                hs = ps.measure_heights(customs, brand, res, tmpd, cfg)
            if hs is None:
                warnings.append("custom scenes could not be measured (HyperFrames is not installed); they are drawn without a height check")
            for sc, h in zip(customs, hs or []):
                sc["data"]["measured_height"] = h
                if h > band_bottom - band_top:
                    s_err.append(f"custom scene at {sc['at']:.1f} s is too tall ({h:.0f} of {band_bottom - band_top:.0f} px)")
        if s_err:
            return die("promo.json has problems", errors=s_err, warnings=warnings)
    if a.check:
        print(json.dumps({"ok": True, "checked": True, "seconds": round(secs + cfg["lead"] + cfg["tail"], 1), "scenes": len(scenes),
                          "scene_times": [{"type": sc["type"], "from": sc["at"], "to": (sc["end"] if k_ < len(scenes) - 1 else round(secs + cfg["tail"], 3)),
                                           "seconds": round((sc["end"] if k_ < len(scenes) - 1 else secs + cfg["tail"]) - sc["at"], 1),
                                           "parts": {f"{n}{i}": prt["at"] for n, i, prt in ps._parts(sc) if "at" in prt}} for k_, sc in enumerate(scenes)],
                          "warnings": warnings}))
        return 0

    if not a.out_dir:
        return die("give --out-dir")
    out = Path(a.out_dir)
    if (out / "promo.mp4").exists():
        return die(f"{out / 'promo.mp4'} already exists; use a new --out-dir (earlier renders are kept)")
    work = (out / "work").resolve()
    work.mkdir(parents=True, exist_ok=True)
    sizes = brand.get("output", {}).get("short", {})
    W, H = map(int, sizes.get("resolution", "1080x1920").lower().split("x"))
    fps, lufs = float(sizes.get("fps", 30)), float(sizes.get("lufs", -15))
    crf, preset = str(sizes.get("crf", 21)), str(sizes.get("preset", "veryfast"))
    if a.preview:
        W, H, crf, preset = 540, 960, "30", "veryfast"
    total = secs + cfg["lead"] + cfg["tail"]
    steps, mark_t = {}, [time.time()]

    def mark(name):
        now = time.time()
        steps[name] = round(now - mark_t[0], 1)
        mark_t[0] = now

    bg, err = pm.make_background(W, H, cfg, work, run_ffmpeg)
    if bg is None:
        return die("could not build the background", detail=err)
    scene_ov, scene_off, band_y = None, 0.0, 0
    if scenes and a.motion != "off":
        k = H / 1920.0
        band_y = int(round(band_top * k / 2.0)) * 2
        band_h = int(round(band_bottom * k / 2.0)) * 2 - band_y
        placed = ps.place(scenes, band_top, band_bottom)
        placed = [{**sc, "start": sc["at"] + cfg["lead"] - ps.PRE, "end": (total if k_ == len(placed) - 1 else sc["end"] + cfg["lead"]), "top": sc["top"] - band_top,
                   "part_at": {f"{n}{i}": prt["at"] + cfg["lead"] for n, i, prt in ps._parts(sc) if "at" in prt}} for k_, sc in enumerate(placed)]
        scene_ov, scene_off, serr = ps.render_overlay(placed, brand, res, W, band_h, work, cfg)
        if serr and a.motion == "on":
            return die("scenes unavailable: " + serr)
        warnings.append("scenes drawn with HyperFrames" if not serr else "scenes not drawn: " + serr)
        mark("scenes (HyperFrames)")
    elif scenes:
        warnings.append("scenes are skipped because --motion off was given")
    ass, groups = build_ass(brand, res, W, H, words, p, cfg, total)
    (work / "overlays.ass").write_text(ass, encoding="utf-8")
    (out / "promo.srt").write_text(cap.to_srt([[{**w, "start": w["start"] + cfg["lead"], "end": w["end"] + cfg["lead"]} for w in g] for g in groups]), encoding="utf-8")
    mark("background and captions")

    lst = work / "voice.txt"
    lst.write_text("file '" + str(Path(a.audio).resolve()).replace("'", "'\\''") + "'\n", encoding="utf-8")
    meas = measure_loudness(lst, lufs)
    mark("loudness measure")
    if meas:
        ln = (f"loudnorm=I={lufs}:TP=-1.5:LRA=11:measured_I={meas['input_i']}:measured_TP={meas['input_tp']}:"
              f"measured_LRA={meas['input_lra']}:measured_thresh={meas['input_thresh']}:offset={meas['target_offset']}:linear=true")
    else:
        warnings.append("could not measure loudness first; single pass used")
        ln = f"loudnorm=I={lufs}:TP=-1.5:LRA=11"
    ms = int(round(cfg["lead"] * 1000))
    head = f"[0:v]scale={W}:{H},setsar=1,format=yuv420p"
    if scene_ov:
        head += f"[b];[2:v]setpts=PTS+{scene_off:.3f}/TB,format=yuva420p[sc];[b][sc]overlay=0:{band_y}:eof_action=pass:format=auto"
    g = [f"{head},ass='{esc(work / 'overlays.ass')}':fontsdir='{esc(res(brand['fonts']['regular']).parent)}'[v]",
         f"[1:a]aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo,{ln},adelay={ms}|{ms},apad=whole_dur={total:.3f}[a]"]
    script = work / "filtergraph.txt"
    script.write_text(";\n".join(g), encoding="utf-8")
    mp4 = out / "promo.mp4"
    code, err = run_ffmpeg(["-loop", "1", "-framerate", str(fps), "-t", f"{total:.3f}", "-i", str(bg), "-i", str(Path(a.audio).resolve()),
                            *(["-c:v", "libvpx-vp9", "-i", str(scene_ov)] if scene_ov else []), "-filter_complex_script", str(script), "-map", "[v]", "-map", "[a]", "-t", f"{total:.3f}",
                            "-c:v", "libx264", "-crf", crf, "-preset", preset, "-pix_fmt", "yuv420p", "-r", str(fps),
                            "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
                            "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-movflags", "+faststart", str(mp4)])
    if code != 0:
        return die("ffmpeg failed on the final pass", detail=err[-800:], filtergraph=str(script))
    mark("final encode")
    run_ffmpeg(["-ss", f"{min(2.5, total / 2):.2f}", "-i", str(mp4), "-frames:v", "1", "-q:v", "2", str(out / "cover.png")])
    measured = measured_duration(mp4)
    if measured is not None and abs(measured - total) > 0.5:
        warnings.append(f"measured length {measured:.2f}s differs from expected {total:.2f}s")
    if not a.keep_work:
        import shutil
        shutil.rmtree(work, ignore_errors=True)
    print(json.dumps({"ok": True, "video": str(mp4), "expected_seconds": round(total, 3), "measured_seconds": measured,
                      "seconds_taken": round(time.time() - t0, 1), "step_seconds": steps, "captions": len(groups), "warnings": warnings}, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
