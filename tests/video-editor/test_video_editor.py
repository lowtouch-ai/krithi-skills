#!/usr/bin/env python3
"""Smoke test for video-editor scripts that need no ffmpeg. Run: python3 tests/video-editor/test_video_editor.py"""
import io, json, os, subprocess, sys, tempfile
from pathlib import Path

root = Path(__file__).resolve().parents[2]
scripts = root / "skills/video-editor/scripts"
tmp = Path(tempfile.mkdtemp())
problems = []


def run(name, *a):
    return subprocess.run([sys.executable, str(scripts / name), *a], capture_output=True, text=True)


def expect(cond, msg):
    if not cond:
        problems.append(msg)


def write(name, data):
    p = tmp / name
    p.write_text(json.dumps(data))
    return str(p)


# 100 s source; remove 20-30 (false start) and 60-65 (pause). Output = 85 s.
cutlist = {
    "version": 1, "source": {"inputs": ["a.mp4"], "duration": 100.0},
    "keep": [{"start": 0.0, "end": 20.0}, {"start": 30.0, "end": 60.0}, {"start": 65.0, "end": 100.0}],
    "cuts": [{"start": 20.0, "end": 30.0, "kind": "false_start", "reason": "restarts the sentence"},
             {"start": 60.0, "end": 65.0, "kind": "pause", "reason": "long pause"}],
    "chapters": [{"at": 0, "title": "Intro"}, {"at": 30, "title": "Pricing"}, {"at": 70, "title": "Wrap up"}],
}
cl = write("cutlist.json", cutlist)

r = run("validate_cutlist.py", cl)
j = json.loads(r.stdout)
expect(r.returncode == 0 and j["ok"], f"valid cut list rejected: {r.stdout}")
expect(abs(j["output_seconds"] - 85.0) < 1e-6, f"output duration {j.get('output_seconds')} != 85")
# chapter at source 30 -> output 20; chapter at 70 -> 20 + 30 + 5 = 55
expect([c["at_out"] for c in j["chapters_out"]] == [0, 20, 55], f"chapter mapping {j['chapters_out']}")

# overlap, missing reason, bad chapters
bad = json.loads(json.dumps(cutlist)); bad["keep"][1]["start"] = 15.0
expect(json.loads(run("validate_cutlist.py", write("bad1.json", bad)).stdout)["ok"] is False, "overlap accepted")
bad = json.loads(json.dumps(cutlist)); del bad["cuts"][0]["reason"]
expect(json.loads(run("validate_cutlist.py", write("bad2.json", bad)).stdout)["ok"] is False, "missing reason accepted")
bad = json.loads(json.dumps(cutlist)); bad["chapters"] = [{"at": 30, "title": "A"}, {"at": 31, "title": "B"}]
jb = json.loads(run("validate_cutlist.py", write("bad3.json", bad)).stdout)
expect(not jb["ok"] and any("00:00" in e for e in jb["errors"]) and any("at least 3" in e for e in jb["errors"]), "chapter rules not enforced")
bad = json.loads(json.dumps(cutlist)); bad["keep"][1]["end"] = 999
expect(json.loads(run("validate_cutlist.py", write("bad4.json", bad)).stdout)["ok"] is False, "out-of-range accepted")
unexplained = json.loads(json.dumps(cutlist)); unexplained["cuts"] = unexplained["cuts"][:1]
ju = json.loads(run("validate_cutlist.py", write("unexpl.json", unexplained)).stdout)
expect(ju["ok"] and any("no cut explains" in w for w in ju["warnings"]), "unexplained gap should warn")

# a boundary inside a word is an error
words = [{"word": "hello", "start": 19.5, "end": 20.5}, {"word": "world", "start": 30.2, "end": 30.8}]
tr = write("transcript.json", {"segments": [{"start": 19.5, "end": 30.8, "words": words}]})
jw = json.loads(run("validate_cutlist.py", cl, "--transcript", tr).stdout)
expect(not jw["ok"] and any("inside the word" in e for e in jw["errors"]), f"mid-word cut not caught: {jw}")

# chapters.txt
out = tmp / "chapters.txt"
r = run("chapters.py", cl, "--out", str(out))
expect(r.returncode == 0 and out.read_text().splitlines() == ["00:00 Intro", "00:20 Pricing", "00:55 Wrap up"], f"chapters.txt wrong: {out.read_text() if out.exists() else r.stdout}")
expect([c["time"] + " " + c["title"] for c in j["chapters_out"]] == out.read_text().splitlines(), "validator and chapters.txt print different chapter times")
import importlib.util as _iu
_sp = _iu.spec_from_file_location("vlib_t", str(scripts / "_vlib.py")); _vl = _iu.module_from_spec(_sp); _sp.loader.exec_module(_vl)
expect(_vl.fmt_clock(300.6) == "05:00" and _vl.fmt_clock(3725) == "1:02:05" and _vl.fmt_clock(65, True) == "0:01:05", "chapter time should round down to the second and add hours when needed")

# captions are re-timed through the cuts and dropped inside cuts
w = lambda t, s, e: {"word": t, "start": s, "end": e}
trans = write("t2.json", {"segments": [{"words": [
    w("Welcome", 1.0, 1.4), w("everyone.", 1.5, 2.0),
    w("um", 22.0, 22.3),                     # inside the 20-30 cut: dropped
    w("Pricing", 30.0, 30.5), w("is", 30.6, 30.8), w("simple.", 30.9, 31.5),
]}]})
srt = tmp / "long.srt"
r = run("captions.py", trans, "--cutlist", cl, "--out", str(srt))
text = srt.read_text()
expect(r.returncode == 0 and "um" not in text.split(), "word inside a cut survived")
expect("00:00:01,000 --> 00:00:02,000" in text, f"first cue timing wrong:\n{text}")
expect("00:00:20,000 --> 00:00:21,500" in text, f"cue after a cut not re-timed (30.0 -> 20.0):\n{text}")

# a clip range is timed from zero
srt2 = tmp / "clip.srt"
run("captions.py", trans, "--range", "30", "32", "--max-words", "2", "--out", str(srt2))
t2 = srt2.read_text()
expect("00:00:00,000 --> 00:00:00,800" in t2 and "Pricing is" in t2, f"clip captions wrong:\n{t2}")

# environment check always prints JSON and names fixes when something is missing
r = run("check_env.py")
try:
    env = json.loads(r.stdout)
    expect(env["ok"] == (r.returncode == 0), "check_env exit code does not match ok")
    expect(env["ok"] or env["fix_first"], "check_env failed without saying what to fix")
    expect(any(c["name"] == "brand fonts" and c["ok"] for c in env["checks"]), "bundled brand fonts not found")
except ValueError:
    problems.append(f"check_env did not print JSON: {r.stdout[:200]} {r.stderr[:200]}")

# ---- cuts are placed on real silence (no ffmpeg needed) ----
_sp2 = _iu.spec_from_file_location("vlib_t2", str(scripts / "_vlib.py")); _vl2 = _iu.module_from_spec(_sp2); _sp2.loader.exec_module(_vl2)
lv = _vl2.Levels({"t0": 0.0, "step": 0.1, "threshold_db": -40, "db": [-10] * 50 + [-80] * 20 + [-10] * 5 + [-80] * 40 + [-10] * 10})
run_ = lv.longest_quiet_run(0.0, 12.5)
expect(run_ and abs(run_[0] - 7.5) < 0.11 and abs(run_[1] - 11.5) < 0.11, f"longest quiet run wrong (a loud burst must split a gap): {run_}")
expect(lv.loud(2.0) and not lv.loud(6.0), "loud()/quiet detection wrong")
expect(lv.next_quiet(4.0, 10.0) is not None and abs(lv.next_quiet(4.0, 10.0) - 5.0) < 0.11, "next_quiet wrong")
lvf = write("levels_t.json", {"t0": 0.0, "step": 0.05, "threshold_db": -40, "db": [-10] * 100 + [-80] * 100})
cl_l = write("cut_levels.json", {"version": 1, "source": {"duration": 10.0}, "keep": [{"start": 0.0, "end": 4.0}, {"start": 6.0, "end": 10.0}],
                                 "cuts": [{"start": 4.0, "end": 6.0, "kind": "pause", "reason": "r"}]})
jl = json.loads(run("validate_cutlist.py", cl_l, "--levels", lvf).stdout)
expect(jl["ok"] and any("still going just after it" in w for w in jl["warnings"]), f"cut landing in sound not warned: {jl}")

# ---- sentences and clip proposals (no ffmpeg needed) ----
def mk_words(text, start, step=0.4, speaker=None):
    out, t = [], start
    for tok in text.split():
        d = {"word": tok, "start": round(t, 3), "end": round(t + step * 0.8, 3)}
        if speaker:
            d["speaker"] = speaker
        out.append(d)
        t += step
    return out


# 4 sentences of ~40 s each, then a 3 s pause and one more
sw = (mk_words(" ".join(["Pilots stall because nobody owns the workflow"] + ["word"] * 99 + ["end."]), 0.0)
      + mk_words("Second thing is access " + " ".join(["more"] * 98) + " done.", 45.0)
      + mk_words("So this is short.", 100.0))
st = write("clip_tr.json", {"segments": [{"words": sw}]})
r = run("sentences.py", st, "--out", str(tmp / "sentences.json"))
sj = json.loads(r.stdout)
expect(r.returncode == 0 and sj["sentences"] >= 3, f"sentences wrong: {r.stdout}")
sents = json.loads((tmp / "sentences.json").read_text())["sentences"]
expect(sents[0]["text"].startswith("Pilots stall") and sents[0]["pause_before"] == 0, "first sentence wrong")
expect((tmp / "sentences.md").is_file() and "S0 [00:00:00]" in (tmp / "sentences.md").read_text(), "readable sentences file missing")
ids = {s["text"].split()[0]: s["id"] for s in sents}
first, second, short = ids["Pilots"], ids["Second"], ids["So"]

good = {"clips": [{"id": 1, "from": first, "to": first, "title": "Why pilots stall", "caption": "Pilots stall because nobody owns the workflow.",
                   "reason": "clear claim", "hook": "Pilots stall because nobody owns", "score": 80}]}
rj = json.loads(run("validate_clips.py", write("clips_good.json", good), "--sentences", str(tmp / "sentences.json"), "--out", str(tmp / "resolved.json")).stdout)
expect(rj["ok"] and rj["resolved"] and 35 < rj["resolved"][0]["seconds"] < 45 and (tmp / "resolved.json").is_file(), f"good clip rejected: {rj}")
expect(rj["resolved"] and rj["resolved"][0]["start"] <= sents[first]["start"] and rj["resolved"][0]["end"] >= sents[first]["end"], "clip should cover its whole sentence")


def clip_errors(**over):
    c = {**good["clips"][0], **over}
    j = json.loads(run("validate_clips.py", write("clips_x.json", {"clips": [c]}), "--sentences", str(tmp / "sentences.json")).stdout)
    return j


expect(not clip_errors(hook="Something else entirely")["ok"], "wrong hook accepted")
expect(not clip_errors(title="x" * 61)["ok"], "overlong title accepted")
expect(not clip_errors(title="Unlock seamless growth")["ok"], "banned copy accepted in title")
expect(not clip_errors(caption="Big news — read on")["ok"], "em dash accepted in caption")
expect(not clip_errors(caption="a #one #two #three")["ok"], "three hashtags accepted")
expect(not clip_errors(reason="")["ok"], "missing reason accepted")
expect(not clip_errors(**{"from": short, "to": short, "hook": "So this is short"})["ok"], "7-second clip accepted")
weak = clip_errors(**{"from": second, "to": second, "hook": "Second thing is access"})
expect(weak["ok"], f"valid second clip rejected: {weak}")
expect(not json.loads(run("validate_clips.py", write("clips_ov.json", {"clips": [
    {**good["clips"][0], "id": 1}, {**good["clips"][0], "id": 2}]}), "--sentences", str(tmp / "sentences.json")).stdout)["ok"], "overlapping clips accepted")
so_clip = clip_errors(**{"from": short, "to": short, "hook": "So this is short"})
expect(any("opens with 'so'" in w for w in so_clip["warnings"]) or not so_clip["ok"], "weak opener not flagged")


# ---- 9:16 crop maths (no OpenCV needed) ----
sys.path.insert(0, str(scripts))
import reframe as _rf
x, y, cw, ch = _rf.crop_box(1920, 1080, 1000, 400)
expect(ch == 1080 and abs(cw / ch - 9 / 16) < 0.01 and 0 <= x <= 1920 - cw and abs((x + cw / 2) - 1000) < 4, f"crop_box wrong: {(x, y, cw, ch)}")
expect(_rf.crop_box(1920, 1080, 20, 400)[0] == 0, "crop should clamp at the left edge")
expect(_rf.crop_box(1920, 1080, 1900, 400)[0] + _rf.crop_box(1920, 1080, 1900, 400)[2] <= 1920, "crop should clamp at the right edge")
px, py, pw, ph = _rf.crop_box(1920, 1080, 1000, 400, 1.25)
expect(ph < 1080 and abs(pw / ph - 9 / 16) < 0.01 and py >= 0 and py + ph <= 1080, f"punch-in crop wrong: {(px, py, pw, ph)}")

# ---- unreliable stretches: detection and repair (no model needed) ----
_spx = _iu.spec_from_file_location("vlib_t4", str(scripts / "_vlib.py")); _vl3 = _iu.module_from_spec(_spx); _spx.loader.exec_module(_vl3)
import types as _ty
_w2 = lambda t_, s_, e_, p_=0.9: {"word": t_, "start": s_, "end": e_, "probability": p_}
_good = [_w2("one", 0, .4), _w2("two", .5, .9), _w2("three", 1.0, 1.4)]
_bad = [_w2("thank", 5.0, 5.8, 0.0)] + [_w2(f"w{k}", 5.8, 5.8, 0.1) for k in range(6)]
_tail = [_w2("four", 9.0, 9.4), _w2("five", 9.5, 9.9)]
expect(_vl3.unreliable_spans(_good + _tail) == [], "healthy words should not be flagged")
_sp = _vl3.unreliable_spans(_good + _bad + _tail, before=1)
expect(len(_sp) == 1 and _sp[0][0] <= 3 and _sp[0][1] >= 3 + 6, f"a run of zero-length words should be flagged: {_sp}")
_lowc = [_w2(f"x{k}", k * 0.5, k * 0.5 + 0.4, 0.2) for k in range(8)]
expect(len(_vl3.unreliable_spans(_lowc)) == 1, "a long run of low-confidence words should be flagged")
sys.path.insert(0, str(scripts))
import transcribe as _tr


def _seg(words):
    return {"start": words[0]["start"], "end": words[-1]["end"], "text": " ".join(w["word"] for w in words), "words": words}


_segs = [_seg(_good), _seg(_bad), _seg(_tail)]
_mk = lambda t_, s_, e_, p_=0.95: _ty.SimpleNamespace(word=" " + t_, start=s_, end=e_, probability=p_)
_fix = lambda chunk: [_ty.SimpleNamespace(start=0.0, end=4.0, words=[_mk("real", 2.6, 3.0), _mk("words", 3.1, 3.6), _mk("here", 3.7, 4.2)])]
_notes = []
_audio = [0.0] * (16000 * 12)
_out = _tr.repair_unreliable(None, _audio, 0.0, _segs, _fix, None, _notes)
expect(_notes and _notes[0]["status"] == "repaired" and any("real" in sg["text"] for sg in _out) and not any("thank" in sg["text"] for sg in _out),
       f"a healthier re-decode should replace the broken stretch: {_notes} {[sg['text'] for sg in _out]}")
_still = lambda chunk: [_ty.SimpleNamespace(start=0.0, end=1.0, words=[_mk(f"z{k}", 3.0, 3.0, 0.1) for k in range(5)])]
_notes2 = []
_out2 = _tr.repair_unreliable(None, _audio, 0.0, _segs, _still, None, _notes2)
expect(_notes2 and _notes2[0]["status"] == "still unreliable" and any("thank" in sg["text"] for sg in _out2), f"a repair that is still broken must keep the original: {_notes2}")

# ---- speech Whisper skipped, and word times pulled onto the sound
_step = 0.02
def _db(n_s, loud_ranges):
    d = [-80.0] * int(n_s / _step)
    for a_, b_ in loud_ranges:
        for i_ in range(int(a_ / _step), int(b_ / _step)):
            d[i_] = -20.0
    return d
_dbh = _db(12.0, [(0.5, 1.0), (3.0, 6.0), (8.0, 8.5)])
_wh = [_w2("one", 0.5, 1.0), _w2("end", 8.0, 8.5)]
_thr = _vl3.sound_threshold(_dbh, _step, _wh)
_holes = _vl3.missing_speech_spans(_wh, _dbh, _step, _thr)
expect(len(_holes) == 1 and abs(_holes[0][0] - 1.0) < 0.01 and abs(_holes[0][1] - 8.0) < 0.01, f"sound with no words between two words must be found: {_holes}")
expect(_vl3.missing_speech_spans(_wh, _db(12.0, [(0.5, 1.0), (8.0, 8.5)]), _step, _thr) == [], "a silent gap is not missing speech")
_fill = lambda chunk: [_ty.SimpleNamespace(start=0.0, end=4.0, words=[_mk("one", 0.6, 0.9), _mk("hello", 3.2, 3.5), _mk("there", 3.6, 4.0)])]
_nf = []
_segf = _tr.fill_missing_speech([0.0] * (16000 * 12), 0.0, [_seg([_wh[0]]), _seg([_wh[1]])], _fill, None, _nf, _dbh)
_txt = " ".join(sg["text"] for sg in _segf)
expect(_nf and _nf[0]["status"] == "filled" and _txt == "one hello there end", f"words heard in the hole must be added in order, and only those: {_txt} {_nf}")
_ne = []
_tr.fill_missing_speech([0.0] * (16000 * 12), 0.0, [_seg([_wh[0]]), _seg([_wh[1]])], lambda chunk: [], None, _ne, _dbh)
expect(_ne and _ne[0]["status"] == "nothing heard", f"a hole that decodes to nothing is noted, not an error: {_ne}")
_dbs = _db(6.0, [(1.5, 2.2), (4.0, 4.6)])
_sw = [_w2("early", 1.0, 3.0), _w2("late", 4.3, 4.6)]   # starts 0.5 s before the sound, runs 0.8 s past it; second starts 0.3 s late
_ths = -50.0
_snapped, _chg = _vl3.snap_to_sound(_sw, _dbs, _step, _ths)
expect(abs(_snapped[0]["start"] - 1.5) < 0.05 and abs(_snapped[0]["end"] - 2.2) < 0.08, f"start and end must move onto the sound: {_snapped[0]}")
expect(abs(_snapped[1]["start"] - 4.0) < 0.05 and _chg == 2, f"a start that came after the sound began moves back to it: {_snapped[1]} {_chg}")
_tight = [_w2("a", 1.5, 1.9), _w2("b", 1.95, 2.2)]
expect(_vl3.snap_to_sound(_tight, _dbs, _step, _ths)[1] == 0 or _vl3.snap_to_sound(_tight, _dbs, _step, _ths)[1] <= 1, "words already on the sound are left alone")

# ---- transcription in pieces: cut at pauses, never inside speech
_ds = [-20.0] * int(100 / 0.02)
for _a, _b in ((31.0, 31.5), (62.0, 62.1), (88.0, 88.6)):
    for _i in range(int(_a / 0.02), int(_b / 0.02)):
        _ds[_i] = -80.0
_cuts = _tr.split_points(_ds, 0.02, 100.0, target=30.0, reach=6.0)
expect(len(_cuts) >= 2 and abs(_cuts[0] - 31.25) < 0.05 and abs(_cuts[1] - 62.05) < 0.1, f"cuts must land in the pauses near each 30 s mark: {_cuts}")
expect(_tr.split_points(_ds, 0.02, 100.0, target=0) == [] and _tr.split_points(_ds[:1000], 0.02, 20.0, target=30.0) == [], "no cuts for one pass or a short file")
_flat = [-20.0] * int(100 / 0.02)
_cf = _tr.split_points(_flat, 0.02, 100.0, target=30.0)
expect(all(b - a <= 36.1 for a, b in zip([0.0] + _cf, _cf + [100.0])), f"with no pause at all the pieces still stay near the target length: {_cf}")

# the checker: words over silence, collapsed stretches, and --drop
chk_t = write("chk_tr.json", {"engine": "t", "granularity": "word", "language": "en", "segments": [{"start": 0, "end": 30, "text": "x", "words": [
    _w2("hello", 0.2, 0.8), _w2("there", 0.9, 1.5), _w2("thank", 22.0, 22.4), _w2("you", 22.5, 22.9), _w2("so", 23.0, 23.3), _w2("much", 23.4, 23.8),
    _w2("later", 8.5, 9.5)] + [_w2(f"real{k}", 10.0 + k * 1.0, 10.8 + k * 1.0) for k in range(7)]}]})

# ---- review fixes (no ffmpeg needed) ----
sys.path.insert(0, str(scripts))
import check_env as _ce
_none = lambda c: None
_only = lambda *names: (lambda c: "/usr/bin/" + c if c in names else None)
expect(_ce.transcriber_status(True, _none) == (True, "faster-whisper"), "faster-whisper should pass the transcriber check")
_ok_c, _msg_c = _ce.transcriber_status(False, _only("whisper-cli"))
expect(_ok_c is False and "whisper.cpp" in _msg_c and "cannot use" in _msg_c, f"whisper.cpp alone must not pass the check: {_ok_c} {_msg_c}")
expect(_ce.transcriber_status(False, _only("whisper"))[0] is False, "the openai-whisper CLI alone must not pass the check")
expect(_ce.transcriber_status(False, _none) == (False, "none found"), "no transcriber should say so")

ch_cut = {"version": 1, "source": {"duration": 100.0}, "keep": [{"start": 0.0, "end": 20.0}, {"start": 30.0, "end": 60.0}, {"start": 65.0, "end": 100.0}],
          "cuts": [{"start": 20.0, "end": 30.0, "kind": "false_start", "reason": "r"}, {"start": 60.0, "end": 65.0, "kind": "pause", "reason": "r"}]}
str_ch = write("cut_strch.json", {**ch_cut, "chapters": [{"at": "0:00", "title": "Intro"}, {"at": "0:30", "title": "Pricing"}, {"at": "1:10", "title": "Wrap up"}]})
r_sc = run("validate_cutlist.py", str_ch)
j_sc = json.loads(r_sc.stdout)
expect(r_sc.returncode == 0 and j_sc["ok"] and [c["at_out"] for c in j_sc["chapters_out"]] == [0, 20, 55], f"chapter times given as mm:ss should work: {r_sc.stdout[:300]}")
for bad_at in ("soon", None):
    r_b = run("validate_cutlist.py", write("cut_badat.json", {**ch_cut, "chapters": [{"at": bad_at, "title": "X"}]}))
    expect(r_b.returncode == 1 and "Traceback" not in r_b.stderr and json.loads(r_b.stdout)["ok"] is False, f"a bad chapter time must give an error, not a traceback: {r_b.stdout[:200]} {r_b.stderr[-200:]}")
r_bc = run("validate_cutlist.py", write("cut_badcut.json", {**ch_cut, "cuts": [{"start": "abc", "end": 30, "kind": "pause", "reason": "r"}]}))
expect("Traceback" not in r_bc.stderr, f"a bad cut time must not crash: {r_bc.stderr[-200:]}")

# caption and lower-third text cannot inject ASS override tags
import render_long as _rl
_brand, _res = _rl.load_brand(str(_rl.DEFAULT_BRAND))
_ass = _rl.build_ass(_brand, _res, 1920, 1080, [[{"word": "{\\b1}hello", "start": 1.0, "end": 1.5}, {"word": "back\\slash", "start": 1.5, "end": 2.0}]],
                     [{"start": 1.0, "end": 4.0, "name": "A{\\i1}B", "title": "C}D"}], 0.0)
expect("{\\b1}" not in _ass and "{\\i1}" not in _ass and "C}D" not in _ass, "braces or backslashes in text must not become ASS override tags")

# ---- transcript corrections (no ffmpeg needed) ----
_sp3 = _iu.spec_from_file_location("vlib_t3", str(scripts / "_vlib.py")); _vl3 = _iu.module_from_spec(_sp3); _sp3.loader.exec_module(_vl3)
_w = lambda t_, s_, e_: {"word": t_, "start": s_, "end": e_, "probability": 0.9}
fixed, lg = _vl3.apply_corrections([_w("some", 0, .3), _w("are", .3, .5), _w("most", .5, .9), _w("Chat", 1, 1.2), _w("bots.", 1.2, 1.6), _w("lotage", 2, 2.4)],
                                    {"some are most": "some or most", "chat bots": "chatbots", "lotage": "lowtouch"})
expect([x["word"] for x in fixed] == ["some", "or", "most", "chatbots.", "lowtouch"] or False, f"corrections wrong: {[x['word'] for x in fixed]}")
expect(len(lg) == 3 and fixed[3]["start"] == 1 and fixed[3]["end"] == 1.6, f"corrected word should span the original words' time: {fixed[3]}")
spread, _ = _vl3.apply_corrections([_w("x", 0, 1)], {"x": "a b"})
expect(len(spread) == 2 and abs(spread[0]["end"] - 0.5) < 1e-6, f"one word to two should spread the time: {spread}")
ct = write("corr_tr.json", {"engine": "t", "granularity": "word", "language": "en", "segments": [{"start": 0, "end": 3, "text": "x", "words": [
    _w("in", 0, .2), _w("lotage", .3, .7), _w(".ai", .72, 1.0), _w("we", 1.1, 1.2), _w("have", 1.3, 1.5)]}]})
cr = json.loads(run("correct_transcript.py", ct, "--replace", "lotage.ai=lowtouch.ai").stdout)
cdata = json.loads(Path(ct).read_text())
expect(cr["ok"] and cr["changes"] == 1 and [w["word"] for w in cdata["segments"][0]["words"]] == ["in", "lowtouch.ai", "we", "have"], f"correct_transcript wrong: {cr} {[w['word'] for w in cdata['segments'][0]['words']]}")
expect((tmp / "transcript.original.json").is_file() and (tmp / "transcript.edits.json").is_file() and (tmp / "transcript.md").is_file(), "original, edits log and transcript.md should be written")
sj_ = json.loads(run("correct_transcript.py", ct, "--suspects", "--below", "0.95").stdout)
expect(sj_["ok"] and len(sj_["suspects"]) >= 1 and all(x["word"].lower() not in ("in", "we", "have", "the") for x in sj_["suspects"]),
       f"suspects should list content words, not function words: {sj_}")
expect(json.loads(run("correct_transcript.py", ct, "--replace", "bad").stdout)["ok"] is False, "a malformed --replace should fail")

# ---- caption boxes stay on their word, even for a very wide group ----
sys.path.insert(0, str(scripts))
from fontmetrics import Font as _Font
import render_shorts as _rs
_F = _Font(str(root / "skills/video-editor/assets/brand/fonts/Poppins-Bold.ttf"))
_events = []
_ev = lambda layer, a_, b_, style, text: _events.append((layer, a_, b_, style, text))
_g = [{"word": "interfaces.", "start": 0.0, "end": 0.5}, {"word": "extraordinarily", "start": 0.5, "end": 1.0}, {"word": "unmistakable", "start": 1.0, "end": 1.6}]
_rs.caption_box_events(_ev, _F, 540, 960, [_g], int(960 * 0.072), "&HFFFFFF&", "&HFF47FB&", lambda t_: t_)
_txt = [e for e in _events if e[3] == "CapW"]
_fs = int(__import__("re").search(r"\\fs(\d+)", _txt[0][4]).group(1))
_line_w = _F.width("interfaces. extraordinarily unmistakable", _fs)
expect(_line_w <= 540 * 0.91 and "\\q2" in _txt[0][4], f"a wide caption must shrink to fit the frame and never wrap (width {_line_w:.0f} px at size {_fs})")
expect(len(_txt) == 3 and len([e for e in _events if e[3] == "Shape"]) == 3, "one box and one text event per word")

# ---- stutters in captions (no ffmpeg needed) ----
sys.path.insert(0, str(scripts))
import captions as _cap
_wd = lambda w_, s_, e_: {"word": w_, "start": s_, "end": e_}
_st = _cap.dedupe_repeats([_wd("a", 0, .3), _wd("also", .4, .7), _wd("also", .8, 1.1), _wd("figured", 1.2, 1.6)])
expect([x["word"] for x in _st] == ["a", "also", "figured"] and abs(_st[1]["end"] - 1.1) < 1e-6, f"a repeated word should show once, for the whole repetition: {_st}")
_ph = _cap.dedupe_repeats([_wd("is", 0, .2), _wd("that", .3, .5), _wd("Is", .6, .8), _wd("that", .9, 1.1), _wd("true", 1.2, 1.5)])
expect([x["word"] for x in _ph] == ["is", "that", "true"], f"a repeated two-word phrase should show once: {[x['word'] for x in _ph]}")
expect([x["word"] for x in _cap.dedupe_repeats([_wd("never,", 0, .4), _wd("never", .5, .9)])] == ["never,", "never"], "a repeat after punctuation is deliberate and must stay")
expect([x["word"] for x in _cap.dedupe_repeats([_wd("no", 0, .2), _wd("no", .3, .5), _wd("no", .6, .8)])] == ["no"], "a triple repeat should collapse to one")
expect(len(_cap.dedupe_repeats([_wd("hello", 0, .4), _wd("hello", 5.0, 5.4)])) == 2, "a word repeated after a long pause is not a stutter")
expect(len(_cap.retime([_wd("so", 0, .3), _wd("so", .4, .7)], [{"start": 0, "end": 5}], dedupe=False)) == 2, "dedupe=False must keep repeats")

# ---- keyword cards (no ffmpeg needed) ----
sys.path.insert(0, str(scripts))
from fontmetrics import Font as _Font
_fw = _Font(str(root / "skills/video-editor/assets/brand/fonts/Poppins-Bold.ttf")).width("Domain knowledge", 100)
expect(560 <= _fw <= 570, f"font metrics should match libass drawing (about 565 px at size 100): {_fw}")


def card_check(cards, *extra, with_transcript=True):
    clip = {**good["clips"][0], "cards": cards}
    args = ["validate_clips.py", write("clips_cards.json", {"clips": [clip]}), "--sentences", str(tmp / "sentences.json")]
    if with_transcript:
        args += ["--transcript", st]
    return json.loads(run(*args, *extra).stdout)


ok_card = [{"label": "Why pilots stall", "items": [{"text": "Nobody owns it", "say": "nobody owns"}, {"text": "The workflow", "say": "the workflow"}]}]
cj = card_check(ok_card)
expect(cj["ok"] and cj["resolved"][0]["cards"], f"valid card rejected: {cj}")
if cj.get("ok") and cj["resolved"][0]["cards"]:
    it = cj["resolved"][0]["cards"][0]["items"]
    expect(abs(it[0]["at"] - 1.2) < 0.01 and it[1]["at"] > it[0]["at"], f"card item times should come from the spoken words: {it}")
    expect(cj["resolved"][0]["cards"][0]["label"] == "WHY PILOTS STALL", "card label should be upper-cased")
    expect(all("clip_at" in i for i in it) and "clip_start" in cj["resolved"][0]["cards"][0], "resolved cards should give times in the finished clip")
expect(not card_check([{"label": "L", "items": [{"text": "X", "say": "never said this"}]}])["ok"], "a pill whose words are not spoken was accepted")
_rp = card_check([{"label": "Nobody owns", "items": [{"text": "Nobody owns", "say": "nobody owns"}]}])
expect(_rp["ok"] and any("repeats the pill" in w for w in _rp["warnings"]), f"a label that repeats its pill should be warned about: {_rp['warnings']}")
_ok_lab = card_check([{"label": "Why pilots stall", "items": [{"text": "Nobody owns it", "say": "nobody owns"}]}])
expect(not any("repeats the pill" in w for w in _ok_lab["warnings"]), "a label that adds context must not be warned about")
_close = card_check([{"label": "First idea", "items": [{"text": "Owners", "say": "nobody owns"}]}, {"label": "Second idea", "items": [{"text": "Workflow", "say": "workflow"}]}])
expect(any("under 3 s" in w for w in _close["warnings"]), f"two cards within 3 s should be warned about: {_close['warnings']}")
oo = card_check([{"label": "L", "items": [{"text": "A", "say": "the workflow"}, {"text": "B", "say": "nobody owns"}]}])
expect(not oo["ok"] and any("only spoken earlier" in e for e in oo["errors"]), f"items out of spoken order should say the words were only spoken earlier: {oo['errors']}")
# a word said before AND after the previous item must resolve to the later one
rep_words = mk_words("alpha coding bravo charlie delta " + " ".join(["filler"] * 50) + " foxtrot coding golf. " + " ".join(["more"] * 10) + " end.", 0.0)
rep_tr = write("rep_tr.json", {"segments": [{"words": rep_words}]})
run("sentences.py", rep_tr, "--out", str(tmp / "rep_sent.json"))
rep_clip = {"id": 1, "from": 0, "to": 0, "title": "Repeated word", "caption": "A caption.", "reason": "r", "hook": "alpha coding bravo",
            "cards": [{"label": "L", "items": [{"text": "Delta", "say": "delta"}, {"text": "Coding", "say": "coding"}]}]}
rj_ = json.loads(run("validate_clips.py", write("rep_clips.json", {"clips": [rep_clip]}), "--sentences", str(tmp / "rep_sent.json"), "--transcript", rep_tr).stdout)
expect(rj_["ok"] and rj_["resolved"][0]["cards"][0]["items"][1]["at"] > 15, f"a repeated word should resolve to the one spoken after the previous item: {rj_}")
expect(not card_check([{"label": "L", "items": [{"text": "50% faster", "say": "nobody owns"}]}])["ok"], "a number that is not in the clip was accepted")
expect(not card_check([{"label": "L", "items": [{"text": str(k), "say": "nobody owns"} for k in range(5)]}])["ok"], "more than 4 items accepted")
expect(not card_check([{"label": "one two three four five six seven eight", "items": [{"text": "X", "say": "nobody owns"}]}])["ok"], "an overlong label was accepted")
expect(not card_check([{"label": "Unlock growth", "items": [{"text": "X", "say": "nobody owns"}]}])["ok"], "banned copy accepted in a card label")
expect(not card_check(ok_card, with_transcript=False)["ok"], "cards without a transcript should be refused")

# ---- transcript import (no model needed) ----
def do_import(name, content):
    f = tmp / name
    f.write_text(content)
    d = tmp / ("imp_" + name.replace(".", "_"))
    r = run("transcribe.py", "--import", str(f), "--out-dir", str(d))
    return json.loads(r.stdout), d


ij, idir = do_import("whisper.json", json.dumps({"language": "en", "segments": [
    {"start": 0, "end": 2, "text": " Hello there.", "words": [{"word": " Hello", "start": 0.0, "end": 0.8}, {"word": " there.", "start": 0.9, "end": 1.6}]}]}))
expect(ij["ok"] and ij["granularity"] == "word" and ij["words"] == 2, f"whisper json import wrong: {ij}")
saved = json.loads((idir / "transcript.json").read_text())
expect(saved["segments"][0]["words"][0]["word"] == "Hello" and (idir / "transcript.md").is_file(), "imported words should be trimmed and a readable transcript written")

ij, idir = do_import("captions.json", json.dumps([{"text": "Hi", "startMs": 0, "endMs": 400}, {"text": "all.", "startMs": 450, "endMs": 900}, {"text": "Next", "startMs": 3000, "endMs": 3400}]))
expect(ij["ok"] and ij["segments"] == 2 and ij["words"] == 3, f"remotion-style import wrong: {ij}")

ij, idir = do_import("subs.srt", "1\n00:00:01,000 --> 00:00:03,000\nHello brave new world\n\n2\n00:00:04,000 --> 00:00:05,000\nBye\n")
expect(ij["ok"] and ij["granularity"] == "phrase" and ij["words"] == 5, f"srt import wrong: {ij}")
sw = json.loads((idir / "transcript.json").read_text())["segments"][0]["words"]
expect(abs(sw[0]["start"] - 1.0) < 1e-6 and abs(sw[-1]["end"] - 3.0) < 1e-6, "srt words should be spread inside the cue")
ij, _ = do_import("bad.json", json.dumps({"nothing": True}))
expect(ij["ok"] is False, "unrecognised transcript JSON should fail")

# ---- media checks (need ffmpeg; skipped when it is missing) ----
import shutil
if shutil.which("ffmpeg") and shutil.which("ffprobe"):
    media = tmp / "media.mp4"
    # 30 s: gray picture, 5-8 s silent (still picture), 20-28 s silent while the picture flips colour (a "demo")
    segs = ["color=c=gray:s=320x240:r=10:d=20"] + [f"color=c={'red' if i % 2 == 0 else 'blue'}:s=320x240:r=10:d=1" for i in range(8)] + ["color=c=gray:s=320x240:r=10:d=2"]
    cmd = ["ffmpeg", "-v", "error", "-y"]
    for s in segs:
        cmd += ["-f", "lavfi", "-i", s]
    cmd += ["-f", "lavfi", "-i", "sine=frequency=300:sample_rate=16000:duration=30", "-filter_complex",
            f"{''.join(f'[{i}]' for i in range(len(segs)))}concat=n={len(segs)}:v=1:a=0[v];[{len(segs)}]volume=0:enable='between(t,5,8)+between(t,20,28)'[a]",
            "-map", "[v]", "-map", "[a]", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", str(media)]
    g = subprocess.run(cmd, capture_output=True, text=True)
    expect(g.returncode == 0, f"could not generate test media: {g.stderr[-200:]}")
    if g.returncode == 0:
        src = tmp / "source.json"
        r = run("probe.py", str(media), "--out", str(src))
        pj = json.loads(r.stdout)
        expect(r.returncode == 0 and abs(pj["duration"] - 30.0) < 0.2 and pj["clips"][0]["width"] == 320 and pj["clips"][0]["has_audio"], f"probe wrong: {r.stdout[:300]}")
        expect(json.loads(run("probe.py", str(tmp / "nope.mp4")).stdout)["ok"] is False, "probe should fail on a missing file")

        r = run("analyse.py", str(src), "--dead-stretch", "6")
        aj = json.loads(r.stdout)
        by_gap = {round(c["gap"][0]): c for c in aj["candidates"]}
        expect(set(by_gap) == {5, 20}, f"expected gaps near 5 s and 20 s, got {sorted(by_gap)}")
        if set(by_gap) == {5, 20}:
            expect(by_gap[5]["kind"] == "pause" and not by_gap[5]["keep_suggested"], "still-picture silence should be a removable pause")
            expect(by_gap[20]["kind"] == "dead_stretch" and by_gap[20]["keep_suggested"], "silence with a changing picture should be a dead stretch marked keep_suggested")
            c0, c1 = by_gap[5]["cut"]
            expect(c0 > by_gap[5]["gap"][0] and c1 < by_gap[5]["gap"][1], "cut should be padded inside the gap")
        # transcript basis: words at 0-2 s, 2.2-4 s, then a 6 s hole, then speech to the end
        tw = write("t3.json", {"segments": [{"words": [w("a", 0.0, 2.0), w("b", 2.2, 4.0), w("c", 10.0, 20.0)]}]})  # tone really ends at 20 s, then silence
        aj2 = json.loads(run("analyse.py", str(src), "--transcript", tw).stdout)
        expect(aj2["basis"] == "transcript" and any(c["kind"] == "pause" and abs(c["gap"][0] - 4.0) < 0.01 for c in aj2["candidates"]),
               f"transcript gap not found: {aj2.get('candidates')}")
        expect(any(c["kind"] == "tail_out" for c in aj2["candidates"]), "tail after the last word not reported")
        # Whisper's word ends 0.5 s early (4.5 s) but the tone really ends at 5.0 s: the cut must start after 5.0, never inside the sound
        tw6 = write("t6.json", {"segments": [{"words": [w("a", 0.0, 2.0), w("b", 2.2, 4.5), w("c", 8.1, 29.0)]}]})
        aj6 = json.loads(run("analyse.py", str(src), "--transcript", tw6).stdout)
        g6 = [c for c in aj6["candidates"] if c["kind"] == "pause" and abs(c["gap"][0] - 4.5) < 0.01]
        expect(g6 and g6[0]["cut"][0] >= 5.0 and g6[0]["cut"][1] <= 8.0, f"cut not snapped to the real silence (5.0 to 8.0): {g6}")
        # a long gap with audible sound but no words (speech the transcript missed) is flagged and never proposed for cutting
        tw2 = write("t4.json", {"segments": [{"words": [w("a", 0.0, 2.0), w("z", 8.5, 19.5)]}]})
        aj3 = json.loads(run("analyse.py", str(src), "--transcript", tw2).stdout)
        big = [c for c in aj3["candidates"] if c["gap"][0] < 3 and c["gap_seconds"] > 5]
        expect(big and big[0]["speech_suspected"] and big[0]["keep_suggested"] and big[0]["gap_loud_fraction"] >= 0.4,
               f"audible gap not flagged as speech_suspected: {big}")
        # true digital silence is not flagged
        tw3 = write("t5.json", {"segments": [{"words": [w("a", 0.0, 2.0), w("b", 2.2, 4.9), w("c", 8.1, 29.0)]}]})
        aj4 = json.loads(run("analyse.py", str(src), "--transcript", tw3).stdout)
        quiet = [c for c in aj4["candidates"] if c["kind"] == "pause" and abs(c["gap"][0] - 4.9) < 0.01]
        expect(quiet and not quiet[0]["speech_suspected"] and not quiet[0]["keep_suggested"], f"truly silent gap wrongly flagged: {quiet}")

        # render_long: keeps 0-5.2, 7.9-20, 28-30 => 19.3 s; preview has no intro/outro
        rcl = write("render_cutlist.json", {
            "version": 1, "source": {"duration": 30.0},
            "keep": [{"start": 0.0, "end": 5.2}, {"start": 7.9, "end": 20.0}, {"start": 28.0, "end": 30.0}],
            "cuts": [{"start": 5.2, "end": 7.9, "kind": "pause", "reason": "dead air"}, {"start": 20.0, "end": 28.0, "kind": "dead_stretch", "reason": "waiting"}],
            "speakers": [{"id": "S1", "name": "Alex Doe", "title": "Head of Product"}]})
        rt = write("render_transcript.json", {"segments": [{"speaker": "S1", "words": [
            w("Welcome", 0.5, 1.0), w("to", 1.05, 1.2), w("the", 1.25, 1.4), w("session.", 1.45, 2.2),
            w("Today", 8.2, 8.7), w("we", 8.75, 8.9), w("talk", 8.95, 9.3), w("pricing.", 9.35, 10.0)]}]})

        def render(out, *extra):
            return run("render_long.py", "--source", str(src), "--cutlist", rcl, "--transcript", rt, "--out-dir", str(tmp / out), *extra)

        r = render("r_plain", "--preview", "--captions", "none", "--no-lower-thirds")
        rj = json.loads(r.stdout)
        expect(r.returncode == 0 and rj["ok"], f"render failed: {r.stdout[:400]}")
        if rj.get("ok"):
            expect(abs(rj["measured_seconds"] - 19.3) < 0.2, f"rendered length {rj['measured_seconds']} != 19.3")
            expect(isinstance(rj.get("seconds_taken"), (int, float)) and rj["seconds_taken"] > 0, f"render_long should report how long it took: {rj}")
            lufs = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", rj["video"], "-af", "ebur128", "-f", "null", "-"], capture_output=True, text=True).stderr
            import re as _re
            m = _re.findall(r"I:\s+(-?[\d.]+) LUFS", lufs)
            expect(m and abs(float(m[-1]) + 16) < 0.8, f"loudness not within 0.8 of -16 LUFS: {m[-1:] }")
            streams = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_type,duration", "-of", "csv=p=0", rj["video"]], capture_output=True, text=True).stdout.split()
            durs = [float(x.split(",")[1]) for x in streams if "," in x]
            expect(len(durs) == 2 and abs(durs[0] - durs[1]) < 0.15, f"audio/video lengths differ: {streams}")
            # same render again must refuse to overwrite
            expect(json.loads(render("r_plain", "--preview").stdout)["ok"] is False, "render overwrote an existing output")

            # burned captions + lower third change the picture at 1.5 s; a clean render does not
            r2 = render("r_text", "--preview", "--captions", "both")
            r2j = json.loads(r2.stdout)
            expect(r2j.get("ok") and r2j["lower_thirds"] == 1 and (tmp / "r_text" / "long.srt").is_file(), f"caption/lower-third render wrong: {r2.stdout[:300]}")
            if r2j.get("ok"):
                def frame_md5(p):
                    return subprocess.run(["ffmpeg", "-v", "error", "-ss", "1.5", "-i", p, "-frames:v", "1", "-f", "md5", "-"], capture_output=True, text=True).stdout
                expect(frame_md5(rj["video"]) != frame_md5(r2j["video"]), "captions/lower third were not drawn on the picture")

        # full render adds the brand intro (3 s) and outro (5 s)
        r3 = render("r_full", "--captions", "srt")
        r3j = json.loads(r3.stdout)
        expect(r3j.get("ok") and abs(r3j["measured_seconds"] - 27.3) < 0.3, f"full render length wrong: {r3.stdout[:300]}")
        # the video starts with a 3 s intro, so the sidecar captions must start 3 s later than the words (first word at 0.5 s)
        srt_full = (tmp / "r_full" / "long.srt").read_text()
        expect("00:00:03,500 --> " in srt_full, f"long.srt must include the 3 s intro offset (first cue at 3.5 s):\n{srt_full[:200]}")
        srt_prev = (tmp / "r_plain" / "long.srt") if (tmp / "r_plain" / "long.srt").exists() else None


        # render_shorts: 9:16 clip from the synthetic media (no face in it, so the crop falls back and says so)
        sclips = write("short_clips.json", {"version": 1, "clips": [{
            "id": 1, "title": "Test clip", "start": 0.0, "end": 12.0, "at": "00:00:00", "seconds": 12.0, "effective_seconds": 12.0,
            "caption": "A caption.", "reason": "A reason.", "hook": "Welcome"}]})
        sr = run("render_shorts.py", "--source", str(src), "--clips", sclips, "--transcript", rt, "--out-dir", str(tmp / "shorts"),
                 "--preview", "--speaker", "Alex Doe|Head of Product")
        sj2 = json.loads(sr.stdout)
        expect(sr.returncode == 0 and sj2["ok"], f"render_shorts failed: {sr.stdout[:500]} {sr.stderr[-300:]}")
        if sj2.get("ok"):
            c1 = sj2["clips"][0]
            expect(isinstance(c1.get("seconds_taken"), (int, float)) and c1["seconds_taken"] > 0, f"each rendered clip should report how long it took: {c1}")
            expect(abs(c1["measured_seconds"] - 15.0) < 0.4, f"short length {c1['measured_seconds']} != 15 (12 + 3 s end card)")
            dims = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height", "-of", "csv=p=0", c1["video"]],
                                  capture_output=True, text=True).stdout.strip()
            expect(dims == "540,960", f"short is not 9:16 preview size: {dims}")
            expect(any("no face found" in w for w in c1["warnings"]), f"missing-face fallback not reported: {c1['warnings']}")
            d = Path(c1["video"]).parent
            expect((d / "clip.srt").is_file() and "A caption." in (d / "meta.md").read_text(), "clip.srt or meta.md missing")
            expect(not (d / "work").exists(), "work files should be removed after a good render")
            expect(json.loads(run("render_shorts.py", "--source", str(src), "--clips", sclips, "--transcript", rt, "--out-dir", str(tmp / "shorts"), "--preview").stdout)["ok"] is False,
                   "render_shorts should refuse a non-empty output folder")
            # the default cover is the staggered reveal; the plain static cover still renders too
            sa = run("render_shorts.py", "--source", str(src), "--clips", sclips, "--transcript", rt, "--out-dir", str(tmp / "shorts_static"), "--preview", "--cover", "static")
            saj = json.loads(sa.stdout)
            expect(sa.returncode == 0 and saj["ok"] and abs(saj["clips"][0]["measured_seconds"] - 15.0) < 0.4, f"static cover render failed: {sa.stdout[:400]} {sa.stderr[-300:]}")
            expect((tmp / "shorts_static" / Path(c1["video"]).parent.name / "cover.png").is_file(), "static render should also write cover.png")

        # words placed over the silent stretch (22 to 24 s) have no sound behind them; real words over the tone do
        cw = json.loads(run("check_words.py", "--source", str(src), "--transcript", chk_t).stdout)
        expect(cw["ok"] and cw["unvoiced_words"] == 4 and cw["spans"] and "thank you so much" in cw["spans"][0]["text"], f"words over silence not found: {cw}")
        cw2 = json.loads(run("check_words.py", "--source", str(src), "--transcript", chk_t, "--drop").stdout)
        left = [w["word"] for sg in json.loads(Path(chk_t).read_text())["segments"] for w in sg["words"]]
        expect(cw2["dropped"] == 4 and left == ["hello", "there", "later"] + [f"real{k}" for k in range(7)], f"--drop should remove only the words with no sound: {left}")

        # keyword cards render, and the lower third steps aside for them
        cclips = write("card_clips.json", {"version": 1, "clips": [{
            "id": 1, "title": "Test clip", "start": 0.0, "end": 12.0, "at": "00:00:00", "seconds": 12.0, "effective_seconds": 12.0,
            "caption": "A caption.", "reason": "A reason.", "hook": "Welcome",
            "cards": [{"label": "PRICING", "chain": True, "start": 8.0, "end": 11.5,
                       "items": [{"text": "Talk", "say": "talk", "at": 8.95}, {"text": "Pricing", "say": "pricing", "at": 9.35}]}]}]})
        cr = run("render_shorts.py", "--source", str(src), "--clips", cclips, "--transcript", rt, "--out-dir", str(tmp / "shorts_cards"), "--preview", "--speaker", "Alex Doe|Head")
        crj = json.loads(cr.stdout)
        expect(cr.returncode == 0 and crj["ok"] and any("lower third shown from" in w for w in crj["clips"][0]["warnings"]),
               f"with room before the first card (8 s) the name tag should show until the card: {cr.stdout[:500]} {cr.stderr[-300:]}")
        early = write("card_early.json", {"version": 1, "clips": [{
            "id": 1, "title": "Test clip", "start": 0.0, "end": 12.0, "at": "00:00:00", "seconds": 12.0, "effective_seconds": 12.0,
            "caption": "A caption.", "reason": "A reason.", "hook": "Welcome",
            "cards": [{"label": "EARLY", "chain": False, "start": 4.0, "end": 8.0, "items": [{"text": "Welcome", "say": "welcome", "at": 4.4}]}]}]})
        er = run("render_shorts.py", "--source", str(src), "--clips", early, "--transcript", rt, "--out-dir", str(tmp / "shorts_early"), "--preview", "--speaker", "Alex Doe|Head")
        erj = json.loads(er.stdout)
        expect(er.returncode == 0 and erj["ok"] and any("lower third skipped" in w and "less than 3 s" in w for w in erj["clips"][0]["warnings"]),
               f"a first card at 4 s leaves under 3 s, so the name tag should be skipped: {er.stdout[:500]}")

        # one clip failing must not stop the others, and the report must list every clip
        import os as _os
        _os.environ["VE_REEXEC"] = "1"  # never re-launch this test process inside the virtualenv
        import reframe as _rf2
        _real_detect, _calls = _rf2.detect, [0]

        def _flaky(video, ranges, *a_, **k_):
            _calls[0] += 1
            if _calls[0] == 1:
                raise RuntimeError("face model missing (test)")
            # a stand-in face plan (the system Python running the tests has no OpenCV): a centred 9:16 crop of the 320x240 test media
            return {"source_size": [320, 240], "pieces": [{"range": [x0, x1], "crop": {"x": 90, "y": 0, "w": 134, "h": 240}, "faces_found": 1, "samples": 1, "flag": None} for x0, x1 in ranges]}

        _rf2.detect = _flaky
        two = write("two_clips.json", {"version": 1, "clips": [
            {"id": 1, "title": "First", "start": 0.0, "end": 12.0, "at": "00:00:00", "effective_seconds": 12.0, "caption": "c", "reason": "r", "hook": "Welcome"},
            {"id": 2, "title": "Second", "start": 0.0, "end": 12.0, "at": "00:00:00", "effective_seconds": 12.0, "caption": "c", "reason": "r", "hook": "Welcome"}]})
        import io as _io, contextlib as _cl
        _buf = _io.StringIO()
        _argv = sys.argv
        sys.argv = ["render_shorts.py", "--source", str(src), "--clips", two, "--transcript", rt, "--out-dir", str(tmp / "shorts_two"), "--preview", "--no-lower-third"]
        try:
            with _cl.redirect_stdout(_buf):
                _code = _rs.main()
        finally:
            sys.argv = _argv
            _rf2.detect = _real_detect
        _rep = json.loads(_buf.getvalue())
        expect(_code == 1 and len(_rep["clips"]) == 2 and _rep["clips"][0]["ok"] is False and "face detection failed" in _rep["clips"][0]["error"] and _rep["clips"][1]["ok"] is True,
               f"a failing clip must be recorded while the next one still renders: {_rep}")

        # a folder left by an earlier failed run (only empty work folders) must not block a new render
        (tmp / "shorts_left" / "clip-01-first" / "work").mkdir(parents=True)
        _calls[0] = 5
        _rf2.detect = _flaky
        _buf2 = _io.StringIO()
        _argv = sys.argv
        sys.argv = ["render_shorts.py", "--source", str(src), "--clips", two, "--transcript", rt, "--out-dir", str(tmp / "shorts_left"), "--ids", "1", "--preview", "--no-lower-third"]
        try:
            with _cl.redirect_stdout(_buf2):
                _code2 = _rs.main()
        finally:
            sys.argv = _argv
            _rf2.detect = _real_detect
        expect(_code2 == 0 and (tmp / "shorts_left" / "clip-01-first" / "clip.mp4").exists(), f"leftover empty work folders must not block a render: {_buf2.getvalue()[:300]}")
        _buf3 = _io.StringIO(); sys.argv = ["render_shorts.py", "--source", str(src), "--clips", two, "--transcript", rt, "--out-dir", str(tmp / "shorts_left"), "--ids", "1", "--preview"]
        try:
            with _cl.redirect_stdout(_buf3):
                _code3 = _rs.main()
        finally:
            sys.argv = _argv
        expect(_code3 != 0 and "finished clips" in _buf3.getvalue(), f"a folder with a finished clip must still be refused: {_buf3.getvalue()[:200]}")

        # the explainer style renders: split layout, upper-case mono captions, cards ignored
        _rf2.detect = _flaky
        _calls[0] = 5
        two_e = write("explainer_clip.json", {"version": 1, "clips": [
            {"id": 1, "title": "Ex", "start": 0.0, "end": 12.0, "at": "00:00:00", "effective_seconds": 12.0, "caption": "c", "reason": "r", "hook": "Welcome",
             "highlights": ["welcome"], "panel_title": "A topic", "cards": [{"label": "L", "chain": False, "start": 3.0, "end": 6.0, "items": [{"text": "x", "at": 3.5}]}]}]})
        _bufe = _io.StringIO()
        sys.argv = ["render_shorts.py", "--source", str(src), "--clips", two_e, "--transcript", rt, "--out-dir", str(tmp / "shorts_exp"), "--style", "explainer", "--preview", "--keep-work", "--no-end-card"]
        try:
            with _cl.redirect_stdout(_bufe):
                _codee = _rs.main()
        finally:
            sys.argv = _argv
            _rf2.detect = _real_detect
        _repe = json.loads(_bufe.getvalue()) if _bufe.getvalue().strip().startswith("{") else {}
        _vid = tmp / "shorts_exp" / "clip-01-ex" / "clip.mp4"
        expect(_codee == 0 and _vid.exists(), f"the explainer style must render: {_bufe.getvalue()[:400]}")
        if _vid.exists():
            _pr = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=width,height", "-of", "csv=p=0", str(_vid)], capture_output=True, text=True).stdout.split()
            expect(_pr and _pr[0].startswith("540,960"), f"the explainer output is 9:16: {_pr}")
            _assf = (tmp / "shorts_exp" / "clip-01-ex" / "work" / "overlays.ass").read_text(encoding="utf-8")
            expect("ExpCap" in _assf and "WELCOME" in _assf and "Style: Cap," in _assf, "the explainer captions are upper case in the mono style")
            expect("CardPill" not in _assf.split("[Events]")[1], "keyword cards are not drawn in the explainer style")
            expect(any("not used in the explainer" in w_ for c_ in _repe.get("clips", []) for w_ in c_.get("warnings", [])), "a clip with cards says they are not used")

        # an invalid cut list is refused before ffmpeg runs
        badcl = write("render_bad.json", {"version": 1, "source": {"duration": 30.0}, "keep": [{"start": 5.0, "end": 2.0}]})
        rb = run("render_long.py", "--source", str(src), "--cutlist", badcl, "--out-dir", str(tmp / "r_bad"))
        expect(rb.returncode == 1 and not (tmp / "r_bad" / "long.mp4").exists(), "invalid cut list should be refused")
else:
    print("SKIP: ffmpeg/ffprobe not found; media checks not run")

# ---- cards land on the sound: onset_near finds the first loud window after a pause
from _vlib import Levels as _Lv
_db = [-60.0] * 30 + [-20.0] * 20 + [-60.0] * 10 + [-20.0] * 10   # sound from 0.5 s, pause 1.0 to 1.1 s, sound again at 1.1 s
_lv = _Lv({"db": _db, "threshold_db": -40.0, "t0": 0.0, "step": 0.0167})
_on = _lv.onset_near(0.35, 0.3)
expect(_on is not None and abs(_on - 30 * 0.0167) < 0.02, f"onset after a pause expected near 0.5 s, got {_on}")
expect(_lv.onset_near(0.75, 0.1) is None, "a word that runs on from the previous one has no onset")

import cardlayout as _cardl
from fontmetrics import Font as _Font
_semi = _Font(str(scripts / "../assets/brand/fonts/Poppins-SemiBold.ttf"))
_cc = _cardl.settings({})
# ---- card layout: the panel stays below the captions and fits its content for 1 to 4 terms
for _n, _chain in ((1, False), (2, False), (3, True), (4, True)):
    _L = _cardl.layout({"label": "FOR AN AGENT TO WORK WELL", "chain": _chain, "items": [{"text": "Term number %d" % i} for i in range(_n)]}, 1080, 1920, _semi, _cc)
    expect(_L["top"] >= (_cardl.CAPTION_Y + 0.03) * 1920, f"{_n} terms: the card must stay below the captions, top at {_L['top'] / 1920:.3f}")
    expect(_L["bottom"] <= 0.95 * 1920 + 1 and _L["panel_w"] <= 0.86 * 1080 + 1, f"{_n} terms: the card must stay inside the frame")
_one = _cardl.layout({"label": "A", "chain": False, "items": [{"text": "x"}]}, 1080, 1920, _semi, _cc)
_two = _cardl.layout({"label": "A", "chain": False, "items": [{"text": "x"}, {"text": "y"}]}, 1080, 1920, _semi, _cc)
expect(_one["panel_w"] >= 0.54 * 1080 - 1 and _two["panel_h"] > _one["panel_h"], "the panel has a minimum width and grows with the terms")
_h = _cardl.layout({"label": "A", "chain": False, "items": [{"text": "x"}]}, 540, 960, _semi, _cc)
expect(abs(_h["panel_w"] * 2 - _one["panel_w"]) < 2 and abs(_h["panel_h"] * 2 - _one["panel_h"]) < 2, "the layout must scale with the output size")

# ---- optional motion-graphics layer (HyperFrames): page content and the not-installed path, no browser needed
import render_motion as _rm
_cols = {"magenta": "#FB47DE", "green": "#7ED957", "navy": "#041250", "surface": "#0F1E66", "white": "#FFFFFF"}
_mc = [{"label": "A <b>tag</b>", "chain": True, "start": 1.0, "end": 6.0,
        "items": [{"text": "First & one", "at": 1.5}, {"text": "Second", "at": 3.0}]},
       {"label": "Other", "chain": False, "start": 8.0, "end": 11.0, "items": [{"text": "Solo", "at": 8.5}]}]
_lay = lambda W, H: [_cardl.layout(c, W, H, _semi, _cc) for c in _mc]
_page = _rm.build_page(_mc, _lay(1080, 1920), _cols, [("Brand", 600, "a.ttf")], 1080, 1920, 12.0)
expect("<b>tag</b>" not in _page and "&lt;b&gt;tag&lt;/b&gt;" in _page and "First &amp; one" in _page, "card text must be HTML-escaped")
expect(_page.count('class="pill"') == 3 and _page.count('class="arrow"') == 1, "pills and one chain arrow expected")
expect("http://" not in _page and "https://" not in _page, "the page must not load anything from the network")
expect("background: transparent" in _page and 'data-duration="12.000"' in _page, "overlay must be transparent and last the given time")
expect(_page.count('ease: "power2.in", immediateRender: false') == 2, "each card's exit tween needs immediateRender: false")
_half = _rm.build_page(_mc, _lay(540, 960), _cols, [("Brand", 600, "a.ttf")], 540, 960, 12.0)
expect("font-size: 22.0px" in _half, "sizes must scale with the output width")
import os
# card phrases match however the word is split or hyphenated
import validate_clips as _vc
_pw = [_w2("a", 0, .2), _w2("sub-agents.", 1.0, 1.6), _w2("do", 2.0, 2.2), _w2("the", 2.3, 2.4), _w2("work", 2.5, 2.9), _w2("sub", 4.0, 4.2), _w2("agents", 4.3, 4.7)]
for _say in ("sub-agents", "subagents", "sub agents"):
    _h, _ = _vc.find_phrase(_pw, _say)
    expect(_h == (1.0, 1.6), f"'{_say}' must match the transcript's hyphenated word: {_h}")
expect(_vc.find_phrase(_pw, "agents", 3.0)[0] == (4.3, 4.7), "a later match is found after an earlier time")
expect(_vc.find_phrase(_pw, "the work")[0] == (2.3, 2.9) and _vc.find_phrase(_pw, "do work")[0] is None, "multi-word phrases keep their order and adjacency")

# card size limits: five pills, four when linked by arrows
_fiv = _cardl.layout({"label": "THE SUB-AGENTS", "chain": False, "items": [{"text": x} for x in ("Requirements", "Testing", "Coding", "Quality checks", "Compliance checks")]}, 1080, 1920, _semi, _cc)
expect(_fiv["top"] >= (_cardl.CAPTION_Y + 0.03) * 1920, f"five pills must still clear the captions: top {_fiv['top'] / 1920:.3f}")
expect(_vc.MAX_ITEMS == 5 and _vc.MAX_ITEMS_CHAIN == 4, "five pills plain, four when linked by arrows")

# ffmpeg 7 and later spell "filter graph from a file" differently
import render_long as _rlg
_fa = ["-i", "in.mp4", "-filter_complex_script", "g.txt", "-map", "[v]"]
expect(_rlg.translate_filter_args(_fa, "new") == ["-i", "in.mp4", "-/filter_complex", "g.txt", "-map", "[v]"], "ffmpeg 7 and later: -/filter_complex")
expect(_rlg.translate_filter_args(_rlg.translate_filter_args(_fa, "new"), "old") == _fa, "older ffmpeg: -filter_complex_script")
expect(_rlg.filter_script_style() in ("old", "new"), "the style is detected from the installed ffmpeg")
import render_shorts as _rsh
expect(isinstance(_rsh.face_model_present(), bool), "the face-model check answers yes or no")

# explainer style: crop shape, geometry, captions and name tag
import explainer as _ex
import reframe as _rfm
_bx = _rfm.crop_box(1920, 1080, 960, 450, 1.0, 1080 / 1152.0, 0.40)
expect(abs(_bx[2] / _bx[3] - 1080 / 1152.0) < 0.01 and _bx[0] >= 0 and _bx[0] + _bx[2] <= 1920, f"the crop must have the requested shape and stay inside the frame: {_bx}")
_bz = _rfm.crop_box(1920, 1080, 960, 450, 1.25, 1080 / 1152.0, 0.40)
expect(_bz[3] < _bx[3], "a zoom must give a tighter crop")
_ecf = _ex.settings({})
_vy, _vh = _ex.geometry(1080, 1920, _ecf)
expect(_vy % 2 == 0 and _vh % 2 == 0 and _vy + _vh == 1920 and abs(_vy - 0.40 * 1920) < 3, f"geometry: {_vy} {_vh}")
_evs = []
_evf = lambda layer, a_, b_, sty, txt: _evs.append((layer, a_, b_, sty, txt))
_mono = _Font(str(scripts / "../assets/brand/fonts/JetBrainsMono-Bold.ttf"))
_cap_size = int(1920 * _ecf["caption_em"] / _mono.em(1))
_grp = [[_w2("so", 0.0, 0.2), _w2("agents", 0.3, 0.7), _w2("managing", 0.8, 1.2)], [_w2("agents.", 1.3, 1.8)]]
_ex.caption_events(_evf, _mono, 1080, 1920, _grp, _ecf, "&H00FFFFFF&", "&H0057D97E&", "", lambda s_: s_, ["Agents"], _cap_size)
_t0 = _evs[0][4]
expect(len(_evs) == 2 and "SO" in _t0 and "AGENTS" in _t0 and "MANAGING" in _t0, f"captions are upper case: {_t0}")
expect(_t0.count("&H0057D97E&") == 1 and _evs[1][4].count("&H0057D97E&") == 1, f"only the keyword is in the accent colour: {_t0} {_evs[1][4]}")
expect(_evs[0][2] <= _grp[1][0]["start"] + 1e-6, "a caption ends when the next one starts")
_long = [[_w2("extraordinarily", 0, .5), _w2("complicated", .6, 1), _w2("orchestration", 1.1, 1.6), _w2("infrastructure", 1.7, 2.2)]]
_evs.clear(); _ex.caption_events(_evf, _mono, 1080, 1920, _long, _ecf, "&H00FFFFFF&", "&H0057D97E&", "", lambda s_: s_, None, _cap_size)
_fs = int(__import__("re").search(r"\\fs(\d+)", _evs[0][4]).group(1))
expect(_fs < _cap_size, f"a caption that is too wide for the frame is drawn smaller: {_fs} < {_cap_size}")
_evs.clear(); _ex.name_tag_events(_evf, 1080, 1920, ["Ann Lee", "CEO"], _ecf, "&H00000000&", "&H0057D97E&", lambda s_: s_, 0.5, 5.5)
expect(len(_evs) == 4 and any("ExpName" in e_[3] for e_ in _evs) and any("ExpRole" in e_[3] for e_ in _evs), "name tag: box, bar, name and role")
_evs.clear(); _ex.name_tag_events(_evf, 1080, 1920, None, _ecf, "", "", lambda s_: s_, 0, 1)
expect(_evs == [], "no speaker, no name tag")

# panel scenes (explainer style): checks, spoken moments, page
import scenes as _scn
_w3 = [_w2(x, 0.4 * i, 0.4 * i + 0.3) for i, x in enumerate("so there is a managing agent and sub-agents do requirements then testing then coding".split())]
_ok_sc = {"type": "flow", "say": "managing agent", "tag": "A", "data": {"nodes": [{"title": "Manager", "say": "managing agent"}, {"title": "Subs", "say": "subagents"}]}}
expect(_scn.check_scene(_ok_sc, "s") == [], f"a valid scene has no errors: {_scn.check_scene(_ok_sc, 's')}")
expect(any("one of" in e_ for e_ in _scn.check_scene({"type": "chart", "say": "x"}, "s")), "an unknown scene type is refused")
expect(any("say" in e_ for e_ in _scn.check_scene({"type": "terminal", "data": {"lines": [{"text": "x"}]}}, "s")), "a scene needs its 'say'")
expect(any("at most" in e_ or "needs 1 to" in e_ for e_ in _scn.check_scene({"type": "terminal", "say": "x", "data": {"lines": [{"text": "l"}] * 9}}, "s")), "too many terminal lines are refused")
expect(any("longer than" in e_ for e_ in _scn.check_scene({"type": "flow", "say": "x", "data": {"nodes": [{"title": "t" * 60}]}}, "s")), "a title that is too long is refused")
_errs, _warns = [], []
_res = _scn.resolve_scenes({"scenes": [_ok_sc, {"type": "terminal", "say": "requirements", "data": {"lines": [{"kind": "cmd", "text": "go", "say": "testing"}, {"kind": "ok", "text": "done", "say": "coding"}]}}]},
                           "clip 1", _w3, 0.0, 6.0, _errs, _warns, _vc.find_phrase)
expect(not _errs and len(_res) == 2 and abs(_res[0]["at"] - 0.4 * 4) < 0.01 and _res[0]["end"] == _res[1]["at"], f"scenes get their spoken times and run until the next one: {_errs} {_res}")
expect(_res[0]["data"]["nodes"][1].get("at") is not None and _res[1]["data"]["lines"][0]["at"] < _res[1]["data"]["lines"][1]["at"], "each part gets its own spoken time")
_errs2 = []
_scn.resolve_scenes({"scenes": [{"type": "terminal", "say": "coding", "data": {"lines": [{"text": "x"}]}}, {"type": "terminal", "say": "requirements", "data": {"lines": [{"text": "x"}]}}]},
                    "clip 1", _w3, 0.0, 6.0, _errs2, [], _vc.find_phrase)
expect(any("order spoken" in e_ for e_ in _errs2), f"scenes out of order are refused: {_errs2}")
_pg = _scn.build_page([{"type": "terminal", "tag": "TIP <1>", "start": 0.0, "end": 6.0, "els": [1.0, 2.0], "data": {"title": "t & t", "lines": [{"kind": "cmd", "text": "/init <x>"}, {"kind": "ok", "text": "done"}]}}],
                      {"accent": "#7ED957", "accent2": "#FB47DE", "text": "#fff", "dim": "#999", "card": "#111", "border": "#222"}, [("Brand", 600, "a.ttf")], 1080, 768, 7.0)
expect("TIP &lt;1&gt;" in _pg and "/init &lt;x&gt;" in _pg and "t &amp; t" in _pg and "<x>" not in _pg, "scene text is escaped")
expect("http://" not in _pg and "https://" not in _pg and "background: transparent" in _pg, "the page loads nothing from the network and is transparent")
expect(_pg.count("immediateRender: false") == 1 and 'steps(9)' in _pg, "the exit tween has immediateRender false and a 9-character command is typed in 9 steps")

# more scene types: checklist, bubble, steps
_ck = {"type": "checklist", "say": "managing agent", "data": {"heading": "PLAN", "toggles": ["Build", "Plan"], "items": [{"text": "One", "say": "sub-agents"}, {"text": "Two", "flag": "?"}], "bubble": {"text": "Why?", "say": "testing"}}}
expect(_scn.check_scene(_ck, "s") == [], f"a valid checklist: {_scn.check_scene(_ck, 's')}")
expect(len(_scn._parts(_ck)) == 3, "a checklist's parts are its items, then its bubble")
expect(any("1 to 5" in e_ for e_ in _scn.check_scene({"type": "checklist", "say": "x", "data": {"items": [{"text": "a"}] * 7}}, "s")), "too many checklist items are refused")
expect(any("state" in e_ for e_ in _scn.check_scene({"type": "checklist", "say": "x", "data": {"items": [{"text": "a", "state": "maybe"}]}}, "s")), "an unknown item state is refused")
_bb = {"type": "bubble", "say": "managing agent", "data": {"bubbles": [{"from": "user", "text": "Hi"}, {"from": "agent", "text": "Hello"}]}}
expect(_scn.check_scene(_bb, "s") == [] and any("from must be" in e_ for e_ in _scn.check_scene({"type": "bubble", "say": "x", "data": {"bubbles": [{"from": "bot", "text": "x"}]}}, "s")), "bubbles: from is user or agent")
_stp = {"type": "steps", "say": "managing agent", "data": {"label": "Jobs", "steps": [{"title": "One", "sub": "a"}, {"title": "Two"}]}}
expect(_scn.check_scene(_stp, "s") == [] and any("1 to 4" in e_ for e_ in _scn.check_scene({"type": "steps", "say": "x", "data": {"steps": [{"title": "t"}] * 6}}, "s")), "steps: one to four")
_cols = {"accent": "#7ED957", "accent2": "#FB47DE", "text": "#fff", "dim": "#999", "card": "#111", "border": "#222"}
_pg2 = _scn.build_page([{**_ck, "tag": "T", "start": 0.0, "end": 8.0, "els": [1.0, 2.0, 3.0]}, {**_bb, "start": 8.0, "end": 14.0, "els": [9.0, 10.0]}, {**_stp, "start": 14.0, "end": 20.0, "els": [15.0, 16.0]}],
                       _cols, [("Brand", 600, "a.ttf")], 1080, 768, 21.0)
expect(_pg2.count('class="ln ck') == 2 and "flagged" in _pg2 and '<b class=on>Plan</b>' in _pg2, "the checklist draws its rows, the flag and the active toggle")
expect('class="bub user"' in _pg2 and 'class="bub agent"' in _pg2 and 'class="num"' in _pg2 and "id=\"s1b0\"" in _pg2, "bubbles and numbered steps are drawn")

# custom (free-form) scenes: what is allowed, and what is refused
_cu = lambda **k_: {"type": "custom", "say": "managing agent", "data": {"html": '<div id="a" class="x"><b>Hi</b></div>', "css": ".x{color:var(--accent)}", "anim": [{"el": "a", "effect": "rise"}], **k_}}
expect(_scn.check_scene(_cu(), "s") == [], f"a valid custom scene: {_scn.check_scene(_cu(), 's')}")
for _bad_html, _why in (('<script>alert(1)</script>', "a script tag"), ('<div onclick="x()">a</div>', "an event attribute"), ('<img src="http://x/y.png">', "an image tag"),
                        ('<div style="background:url(http://x)">a</div>', "url() in a style"), ('<div style="position: fixed">a</div>', "position fixed"),
                        ('<div style="font-family: Arial">a</div>', "a font that is not available"), ('<div id="Bad Id">a</div>', "a bad id"), ('<a href="x">a</a>', "a link")):
    expect(_scn.check_scene(_cu(html=_bad_html), "s") != [], f"refused: {_why}")
for _bad_css, _why in (("@import 'x';", "an @rule"), (".a{background:url(x)}", "url() in css"), ("body{color:red}", "styling body"), (".a{font-family:Arial}", "an unavailable font"), (".a{color:red", "unbalanced braces")):
    expect(_scn.check_scene(_cu(css=_bad_css), "s") != [], f"refused css: {_why}")
expect(any("'el' must be the id" in e_ for e_ in _scn.check_scene(_cu(anim=[{"el": "nope"}]), "s")), "a reveal must point at an id in the html")
expect(any("effect must be" in e_ for e_ in _scn.check_scene(_cu(anim=[{"el": "a", "effect": "explode"}]), "s")), "a reveal effect must be a known one")
expect(any("html is at most" in e_ for e_ in _scn.check_scene(_cu(html="<div>" + "x" * 6000 + "</div>"), "s")), "html size is limited")
expect(_scn.scope_css(".a, .b > i { color: red; } p { margin: 0 }", "s3") == "#s3 .a, #s3 .b > i { color: red; }\n      #s3 p { margin: 0 }", "css is scoped to the scene")
_pc = _scn.build_page([{**_cu(), "start": 0.0, "end": 6.0, "els": [1.0], "tag": "T"}], {"accent": "#7ED957", "accent2": "#FB47DE", "text": "#fff", "dim": "#999", "card": "#111", "border": "#222"}, [("Brand", 600, "a.ttf")], 1080, 768, 7.0)
expect('id="s1-a"' in _pc and "#s1 .x" in _pc and 'tl.fromTo("#s1-a"' in _pc and "<script>alert" not in _pc, "ids are prefixed, css is scoped and the reveal is timed")
_pm = _scn.build_page([{**_cu(), "start": 0.0, "end": 6.0, "els": []}], {"accent": "#7ED957", "accent2": "#FB47DE", "text": "#fff", "dim": "#999", "card": "#111", "border": "#222"}, [("Brand", 600, "a.ttf")], 1080, 768, 7.0, measure=True)
expect("setAttribute('data-h'" in _pm and "setAttribute('data-h'" not in _pc, "the measuring script is added only when asked for")

# a pill and a tall scene must not share the panel
_tall = {"type": "terminal", "tag": "T", "at": 10.0, "end": 30.0, "data": {"lines": [{"text": "a"}] * 6}}
_short = {"type": "flow", "tag": "T", "at": 30.0, "end": 50.0, "data": {"nodes": [{"title": "a"}]}}
expect(len(_scn.cta_conflicts([_tall, _short], [{"at": 20.0, "seconds": 4}])) == 1, "a pill during a tall scene is a conflict")
expect(_scn.cta_conflicts([_tall, _short], [{"at": 35.0, "seconds": 4}]) == [] and _scn.cta_conflicts([_tall], [{"at": 31.0, "seconds": 4}]) == [], "a pill over a short scene, or between scenes, is fine")
expect(_scn.est_height({"type": "terminal", "data": {"lines": [{"text": "a"}]}}) >= 310, "a window is at least as tall as its minimum body")

# panel spacing: small scenes are scaled up and centred; a pill keeps the bottom clear
_small = {"type": "flow", "tag": "T", "start": 0.0, "end": 10.0, "data": {"nodes": [{"title": "a"}, {"title": "b"}]}}
_pl = _scn.place([_small], [])[0]
expect(1.2 < _pl["fit"] <= 1.4 and _pl["top"] >= 180 and _pl["top"] + _scn.est_height(_small) * _pl["fit"] <= 740, f"a small scene is scaled up and kept inside the panel: {_pl['fit']} {_pl['top']}")
_big = {"type": "terminal", "tag": "T", "start": 0.0, "end": 10.0, "data": {"lines": [{"text": "a"}] * 6}}
_pb = _scn.place([_big], [])[0]
expect(_pb["top"] >= 180 and _pb["top"] + _scn.est_height(_big) * _pb["fit"] <= 740 + 1, f"a big scene is scaled only as far as the panel allows: {_pb}")
_wp = _scn.place([_small], [{"start": 4.0, "end": 8.0}])[0]
expect(_wp["top"] + _scn.est_height(_small) * _wp["fit"] <= 650 + 1, f"a scene shown with a pill stays above it: {_wp}")
_cu0 = _scn.place([{"type": "custom", "start": 0.0, "end": 5.0, "data": {"html": "<div></div>"}}], [])[0]
expect(_cu0["fit"] == 1.0 and _cu0["top"] == 250, "an unmeasured custom scene is left alone")
_one = _scn.build_page([{"type": "title", "tag": "", "start": 0.0, "end": 6.0, "els": [1.0], "fit": 1.3, "top": 200, "data": {"label": "L", "items": [{"n": "1", "text": "Only point"}]}}],
                       {"accent": "#7ED957", "accent2": "#FB47DE", "text": "#fff", "dim": "#999", "card": "#111", "border": "#222"}, [("Brand", 600, "a.ttf")], 1080, 768, 7.0)
expect("<span>1</span>" not in _one and "Only point" in _one and "zoom:1.300" in _one and "top:200.0px" in _one, "a lone item is not numbered, and the scene is scaled and placed")

# structure elements: call-to-action pills and the recap end card
_e1, _w1 = [], []
_ct, _rc = _ex.check_extras({"cta": [{"text": "DM us", "say": "managing agent", "seconds": 3}], "recap": {"label": "3 ideas", "items": [{"n": "01", "text": "One"}, {"text": "Two"}], "follow": "Follow us"}},
                            "clip 1", _w3, 0.0, _vc.find_phrase, _e1, _w1)
expect(not _e1 and len(_ct) == 1 and abs(_ct[0]["at"] - 1.6) < 0.01 and _rc["label"] == "3 ideas", f"a valid pill and recap pass: {_e1} {_ct}")
_e2 = []
_ex.check_extras({"cta": [{"text": "x" * 30, "say": "managing agent"}, {"text": "ok", "say": "nowhere at all"}, {"text": "ok", "say": "agent", "seconds": 20}],
                  "recap": {"items": [{"text": "a"}] * 6}}, "clip 1", _w3, 0.0, _vc.find_phrase, _e2, [])
expect(len(_e2) == 4, f"a long pill, an unspoken phrase, a bad length and too many recap items are all refused: {_e2}")
_evs.clear()
_ex.cta_events(_evf, 1080, 1920, 768, [{"text": "DM lowtouch.ai", "start": 2.0, "end": 6.0}], _mono, "&H00DE47FB&", "&H00FFFFFF&", lambda s_: s_, lambda w_, h_, r_: "m 0 0", 5.0)
expect(len(_evs) == 2 and _evs[0][2] == 5.0 and "DM lowtouch.ai" in _evs[1][4], f"the pill is drawn and cut off at the end of the clip: {_evs}")
_rows = _ex.recap_rows([{"n": "01", "text": "Docs first"}, {"n": "02", "text": "Prompt builder"}, {"n": "03", "text": "Plan mode, then challenge it"}], _mono, 60, 1080)
expect(len(_rows) >= 2 and sum(len(r_) for r_ in _rows) == 3, f"recap items wrap into rows that fit the width: {[len(r_) for r_ in _rows]}")

# the speaker's zoom follows the face, so a close-up is not zoomed further and a wide shot is not blown up
expect(_rfm.fit_zoom([], 1080, 0.60, 1.6, 1.0) == 1.0, "no face found: the fallback zoom")
expect(_rfm.fit_zoom([700, 720, 710], 1080, 0.60, 1.6) == 1.0, "a face already as big as the picture wants: no zoom")
expect(abs(_rfm.fit_zoom([270], 1080, 0.60, 1.6) - 1.6) < 1e-9, "a small face is zoomed, but never past the cap")
expect(abs(_rfm.fit_zoom([540], 1080, 0.60, 1.6) - 1.2) < 1e-9, "a mid-size face: zoom = picture height x share / face height")
expect(_rfm.fit_zoom([100, 540, 540], 1080, 0.60, 1.6) == _rfm.fit_zoom([540, 540, 540], 1080, 0.60, 1.6), "one stray detection does not move the median zoom")

# a phone video stored sideways (a rotation flag) is read upright, so the face and the crop use the right coordinates
expect(_rfm.upright_size(1920, 1440, 90) == (1440, 1920) and _rfm.upright_size(1920, 1440, 270) == (1440, 1920), "a 90 or 270 degree flag swaps width and height")
expect(_rfm.upright_size(1920, 1080, 0) == (1920, 1080) and _rfm.upright_size(1920, 1080, 180) == (1920, 1080), "no flag, or 180 degrees: the same size")
_vpy = Path.home() / ".krithi" / "video" / "venv" / "bin" / "python"
if shutil.which("ffmpeg") and _vpy.exists():
    _rot = tmp / "rotated.mp4"
    _mk = subprocess.run(["ffmpeg", "-v", "error", "-y", "-display_rotation", "90", "-f", "lavfi", "-i", "testsrc=s=320x240:r=10:d=2", "-pix_fmt", "yuv420p", str(_rot)], capture_output=True, text=True)
    if _mk.returncode == 0:
        _chk = subprocess.run([str(_vpy), "-c", "import sys; sys.path.insert(0, %r); import reframe; cap, read, size = reframe.open_upright(%r); f = read(0.5); print(size[0], size[1], f.shape[1], f.shape[0])" % (str(scripts), str(_rot))], capture_output=True, text=True)
        expect(_chk.stdout.split() == ["240", "320", "240", "320"], f"a rotated video is opened upright (240 wide, 320 high): {_chk.stdout} {_chk.stderr[-200:]}")

# a relative work folder must not break the render (it runs inside the project folder)
import subprocess as _sp, types as _ty2
_seen = {}
def _fake_run(cmd, **kw):
    _seen["cmd"], _seen["cwd"] = cmd, kw.get("cwd")
    out = Path(cmd[cmd.index("--output") + 1]); out.write_bytes(b"x")
    return _ty2.SimpleNamespace(returncode=0, stdout="", stderr="")
_real_run, _real_status, _real_gsap = _sp.run, _rm.status, _rm.gsap_file
_rm.status = lambda: {"ready": True, "detail": "", "fix": ""}
_gs = tmp / "gsap.min.js"; _gs.write_text("//")
_rm.gsap_file = lambda home=None: _gs
_rm_brand = {"fonts": {"regular": "a.ttf", "semibold": "a.ttf"}, "colors": {"primary": "#FB47DE", "secondary": "#7ED957", "background": "#041250", "surface": "#0F1E66", "text": "#FFFFFF"}}
_fp = tmp / "a.ttf"; _fp.write_bytes((scripts / "../assets/brand/fonts/Poppins-SemiBold.ttf").read_bytes())
_sp.run = _fake_run
_cwd0 = os.getcwd(); os.chdir(tmp)
try:
    _p, _o, _e = _rm.render_overlay([{**_mc[0]}], _rm_brand, lambda x: _fp, 1080, 1920, "rel_work")
finally:
    os.chdir(_cwd0); _sp.run, _rm.status, _rm.gsap_file = _real_run, _real_status, _real_gsap
expect(_e is None and _p is not None and Path(_seen["cmd"][_seen["cmd"].index("--output") + 1]).is_absolute() and _p.exists(),
       f"the overlay path must be absolute and found even when the work folder is given relative: {_e} {_seen}")
_old_home = os.environ.get("KRITHI_HOME")
os.environ["KRITHI_HOME"] = str(tmp / "no_motion_home")
_st = _rm.status()
expect(_st["ready"] is False and _st["fix"], f"status must say how to fix a missing install: {_st}")
_path, _off, _err = _rm.render_overlay([{**_mc[0]}], {}, lambda x: x, 1080, 1920, tmp / "mw")
expect(_path is None and _err, "render_overlay must report an error, not raise, when the layer is not installed")
if _old_home is None:
    os.environ.pop("KRITHI_HOME")
else:
    os.environ["KRITHI_HOME"] = _old_home

# promo style, step one: checks, caption phrases and word-by-word colouring, background, and an end-to-end render from a voice file
import promo as _pm
_pcfg = _pm.settings({})
_pw = [{"word": w, "start": 0.4 * i, "end": 0.4 * i + 0.3} for i, w in enumerate("Your backlog keeps growing. Give it a ticket and approve".split())]
_e, _w, _n = _pm.check({"title": "Meet Krithi", "accent": "Krithi", "header": "A · B", "highlights": ["ticket", "nope"]}, _pw, 30.0, _pcfg)
expect(not _e and any("nope" in x for x in _w), f"a spoken highlight passes and a never-spoken one warns: {_e} {_w}")
expect(_pm.check({"title": "Meet", "accent": "Krithi"}, _pw, 30.0, _pcfg)[0], "an accent that is not in the title must be refused")
expect(_pm.check({"title": "x" * 40}, _pw, 30.0, _pcfg)[0], "a title over 28 characters must be refused")
expect(_pm.check({"title": "T"}, _pw, 400.0, _pcfg)[0], "a promo over the hard length limit must be refused")
expect(_pm.check({"title": "T"}, [], 30.0, _pcfg)[0], "no words must be refused")
expect(not _pm.check({}, _pw, 30.0, _pcfg)[0], "a promo with no title is allowed: the title belongs to the content")
_nt = []
_pm.title_events(lambda *a_: _nt.append(a_), 1080, 1920, "", "", None, _pcfg, str, "W", "H", 0, 1)
expect(not _nt, "no title means no title event")
from fontmetrics import Font as _Font
_F = _Font(scripts.parent / "assets/brand/fonts/Poppins-Bold.ttf")
_g = _pm.phrase_groups(_pw, _F, 60, 1080 * 0.88, _pcfg)
expect([" ".join(x["word"] for x in grp) for grp in _g][:2] == ["Your backlog keeps growing.", "Give it a ticket and"], f"captions break at punctuation and the word limit: {_g}")
_ev = []
_pm.caption_events(lambda l, a, b, st, t: _ev.append((a, b, t)), _F, 1080, 1920, _g[:1], _pcfg, "W", "D", "H", lambda s: s, 60, ["growing"], lead=0.0)
expect(len(_ev) == 4 and all(abs(a2 - b1) < 1e-9 for (_, b1, _), (a2, _, _) in zip(_ev, _ev[1:])), f"one event per word, back to back: {_ev}")
expect(_ev[0][2].count("\\1c" + "W") == 1 and _ev[0][2].count("\\1cD") == 3, f"only the first word is lit on the first word: {_ev[0][2]}")
expect(_ev[3][2].count("\\1cH") == 1 and _ev[3][2].count("\\1cD") == 0, f"the highlighted word shows in the accent colour once spoken: {_ev[3][2]}")
_bgd = tmp / "bgd"; _bgd.mkdir()
import render_long as _rl
_bp, _berr = _pm.make_background(270, 480, _pcfg, _bgd, _rl.run_ffmpeg)
expect(_bp is not None and _bp.exists(), f"the promo background must render: {_berr}")
_vo = tmp / "voice.wav"
subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "sine=f=220:d=12", str(_vo)])
_ptr = write("ptr.json", {"segments": [{"start": 0, "end": 11, "words": [{"word": w, "start": 0.5 + 0.5 * i, "end": 0.9 + 0.5 * i} for i, w in enumerate("Meet the agent that delivers, with a human at every gate.".split())]}]})
_pj = write("promo.json", {"title": "Meet Krithi", "accent": "Krithi", "header": "LOWTOUCH.AI", "highlights": ["delivers"]})
_r = run("render_promo.py", "--audio", str(_vo), "--transcript", _ptr, "--promo", _pj, "--out-dir", str(tmp / "promo-out"), "--preview", "--brand", str(scripts.parent / "assets/brand/brand.json"))
_pr = json.loads(_r.stdout) if _r.stdout.strip().startswith("{") else {}
expect(_pr.get("ok") and (tmp / "promo-out/promo.mp4").exists() and (tmp / "promo-out/promo.srt").exists(), f"promo render from a voice file failed: {_r.stdout[-400:]} {_r.stderr[-300:]}")
expect(_pr.get("ok") and abs(_pr["measured_seconds"] - (12 + _pcfg["lead"] + _pcfg["tail"])) < 0.2, f"promo length is the voice plus lead and tail: {_pr}")
expect(json.loads(run("render_promo.py", "--audio", str(_vo), "--transcript", _ptr, "--promo", _pj, "--out-dir", str(tmp / "promo-out"), "--preview").stdout)["ok"] is False, "a second render into the same folder must be refused")
expect(json.loads(run("render_promo.py", "--audio", str(_vo), "--transcript", _ptr, "--promo", write("bad_promo.json", {"title": "x" * 40}), "--out-dir", str(tmp / "p2"), "--check").stdout)["ok"] is False, "--check must report a bad promo.json")

# promo style, step two: scene checks, spoken-order timing, filling untimed parts, page building
import promo_scenes as _ps
from validate_clips import find_phrase as _fp
_sw = [{"word": w, "start": 0.5 * i, "end": 0.5 * i + 0.4} for i, w in enumerate(
    "Your backlog keeps growing Give it a ticket PM approves then audit trail and air gap capable with logs".split())]
_ok = {"type": "stages", "say": "Give it a ticket", "data": {"stages": [{"title": "Plan", "pill": "PM approves", "say": "Give it a ticket", "done_say": "approves"}]}}
expect(not _ps.check_scene(_ok, "t"), f"a valid stages scene: {_ps.check_scene(_ok, 't')}")
expect(_ps.check_scene({"type": "nope", "say": "x"}, "t"), "an unknown scene type must be refused")
expect(_ps.check_scene({"type": "pile", "data": {"label": "B"}}, "t"), "a scene with no 'say' must be refused")
expect(_ps.check_scene({"type": "stages", "say": "x", "data": {"stages": [{"title": "t"}] * 6}}, "t"), "more than five stages must be refused")
expect(_ps.check_scene({"type": "pile", "say": "x", "data": {"label": "B", "from": 9, "to": 3}}, "t"), "a count that falls must be refused")
expect(_ps.check_scene({"type": "equation", "say": "x", "data": {"left": "A =", "lines": [{"text": "t", "style": "loud"}]}}, "t"), "an unknown line style must be refused")
expect(_ps.check_scene({"type": "stages", "say": "x", "data": {"stages": [{"title": "t", "sub": "s"}] * 5}}, "t", max_height=700), "a scene taller than the space must be refused")
_e2, _w2 = [], []
_bnd = {"scenes": [{"type": "boundary", "say": "audit trail", "data": {"label": "L", "trail": [{"text": "a", "say": "audit trail"}, {"text": "b"}], "chips": ["Air-gap"], "chips_say": "air gap capable"}}]}
_r = _ps.resolve(_bnd, _sw, 9.0, _e2, _w2, _fp)
_tr = [p for n, i, p in _ps._parts(_r[0]) if n == "trail"]
expect(not _e2 and len(_r) == 1 and _tr[1]["at"] > _tr[0]["at"], f"a trail line with no say follows the one before it: {_e2} {_tr}")
_ch = [p for n, i, p in _ps._parts(_r[0]) if n == "chips"]
expect(_ch and _ch[0]["at"] > _tr[0]["at"], "different lists (trail, chips) may be timed independently")
_e3 = []
_ps.resolve({"scenes": [{"type": "pile", "say": "Give it a ticket", "data": {"label": "B"}}, {"type": "pile", "say": "Your backlog", "data": {"label": "B"}}]}, _sw, 9.0, _e3, [], _fp)
expect(_e3 and "order spoken" in _e3[0], f"scenes out of spoken order must be refused: {_e3}")
_cols = {"accent": "#7ED957", "accent2": "#FB47DE", "text": "#FFF", "dim": "#999", "card": "#111", "border": "#222"}
for _t, _d in (("pile", {"label": "B", "cards": 4}), ("timeline", {"nodes": [{"label": "a"}, {"label": "b"}]}),
               ("stages", _ok["data"]), ("grid", {"label": "L", "rows": 2, "cols": 3, "strike_say": "approves"}),
               ("boundary", _bnd["scenes"][0]["data"]), ("outcomes", {"rows": [{"from": "a", "to": "b"}]}),
               ("equation", {"left": "A =", "lines": [{"text": "b"}]}), ("end", {"name": "n", "accent": ".ai", "button": "Go", "button_say": "approves"})):
    _sc = {"type": _t, "data": _d, "say": "Your backlog", "start": 1.0, "end": 6.0, "fit": 1.0, "top": 0, "part_at": {}}
    _h = _ps.build_page([_sc], _cols, [("Brand", 600, "x.ttf")], 1080, 864, 7.0)
    expect('id="s1"' in _h and "tl.fromTo" in _h and "{{" not in _h.split("<script>")[-1], f"the {_t} page must build")
_cust = {"type": "custom", "say": "x", "start": 0, "end": 3, "fit": 1.0, "top": 0, "part_at": {}, "data": {"html": '<div id="a">x</div>', "css": ".a { color: red; }", "anim": [{"el": "a", "effect": "pop"}]}}
expect('id="s1-a"' in _ps.build_page([_cust], _cols, [], 1080, 864, 4.0), "a custom promo scene must prefix its ids")
_pe = json.loads(run("render_promo.py", "--audio", str(_vo), "--transcript", _ptr, "--promo", write("sc_promo.json", {"scenes": [{"type": "pile", "say": "never said", "data": {"label": "B"}}]}), "--check").stdout)
expect(_pe["ok"] is False and any("not spoken" in e for e in _pe["errors"]), f"--check must report a scene whose words are never spoken: {_pe}")
_pm_ok = json.loads(run("render_promo.py", "--audio", str(_vo), "--transcript", _ptr, "--promo", write("sc_ok.json", {"scenes": [{"type": "pile", "say": "Meet the agent", "data": {"label": "B"}}]}), "--check").stdout)
expect(_pm_ok["ok"] and _pm_ok["scenes"] == 1, f"--check counts a valid scene: {_pm_ok}")

# promo script check
_sp = tmp / "script.txt"
_sp.write_text("# a note\n[pause here]\nYour backlog keeps growing. Tickets pile up and sprints slip.\nMeet Krithi, an AI agent that delivers software end to end, from the first ticket to the release, with a human approving at every gate along the way.\nSee us at www.lowtouch.ai and the PRD in 2 days.\n", encoding="utf-8")
_sj = json.loads(run("promo_script.py", str(_sp), "--seconds", "30", "--out", str(tmp / "voice.txt")).stdout)
expect(_sj["ok"] and _sj["words"] > 30 and _sj["estimated_seconds"] == round(_sj["words"] / 2.5, 1), f"script check ran: {_sj}")
expect(_sj["sentences"] == 4 and "note" not in (tmp / "voice.txt").read_text() and "pause" not in (tmp / "voice.txt").read_text(), "notes and brackets are left out of the voice text")
expect(any("one sentence" in w for w in _sj["warnings"]), f"a long sentence is flagged: {_sj['warnings']}")
expect(any("www.lowtouch.ai" in w and "PRD" in w and "2" in w for w in _sj["warnings"]), f"addresses, abbreviations and digits are flagged for the voice: {_sj['warnings']}")
expect(any("aimed for" in w for w in _sj["warnings"]), f"a length far from the target is flagged: {_sj['warnings']}")
expect(json.loads(run("promo_script.py", str(tmp / "nope.txt")).stdout)["ok"] is False, "a missing script is reported")

# promo scenes, fixes from the blind test: doubled end name, crowded timeline, invented count, equation without a left part, stuck thin scenes
expect(_ps.check_scene({"type": "end", "say": "x", "data": {"name": "Krithi", "accent": "Krithi"}}, "t"), "an accent that repeats the name must be refused")
expect(not _ps.check_scene({"type": "end", "say": "x", "data": {"name": "lowtouch", "accent": ".ai"}}, "t"), "name and accent that differ are fine")
_tl = lambda labels: {"type": "timeline", "say": "x", "data": {"nodes": [{"label": l} for l in labels]}}
expect(_ps.check_scene(_tl(["Ticket", "Requirements", "Plan", "Build", "Test", "Merge"]), "t"), "six nodes with a 12-letter label must be refused")
expect(not _ps.check_scene(_tl(["Req", "Plan", "Code", "Test", "Release"]), "t"), "five short labels fit")
_pg = lambda d: _ps.build_page([{"type": "pile", "data": d, "say": "x", "start": 0, "end": 5, "fit": 1.0, "top": 0}], _cols, [], 1080, 864, 6.0)
expect('id="s1n"' not in _pg({"label": "B", "cards": 3}), "a pile with no 'to' shows no count")
expect('id="s1n"' in _pg({"label": "B", "cards": 3, "from": 1, "to": 9, "count_label": "open"}), "a pile with 'to' shows the count")
expect(not _ps.check_scene({"type": "equation", "say": "x", "data": {"lines": [{"text": "a"}]}}, "t"), "an equation needs no left part")
_wd = {"scenes": [{"type": "timeline", "say": "Your backlog", "data": {"nodes": [{"label": "a"}, {"label": "b"}]}}, {"type": "pile", "say": "air gap capable", "data": {"label": "B"}}]}
_wl = []
_ps.resolve(_wd, [{**w, "start": w["start"] * 3, "end": w["end"] * 3} for w in _sw], 30.0, [], _wl, _fp)
expect(any("stays on screen" in w for w in _wl), f"a thin scene on screen over 10 s is flagged even with timed parts: {_wl}")

# check_env: one install list for everything missing
_bare = {**os.environ, "PATH": "/nonexistent"}
_j = json.loads(subprocess.run([sys.executable, str(scripts / "check_env.py"), "--motion"], capture_output=True, text=True, env=_bare).stdout)
_items = {p_["item"]: p_ for p_ in _j["install_plan"]}
expect(_j["ok"] is False and any(k.startswith("ffmpeg") for k in _items), f"a missing ffmpeg must appear in the install plan: {_j['install_plan']}")
expect(all(p_["command"] and p_["who"] in ("skill", "user") for p_ in _j["install_plan"]), "every plan step has a command and who runs it")
expect("Node.js 22 or newer" in _items and "HyperFrames graphics layer" in _items and _items["HyperFrames graphics layer"].get("needs") == "Node.js 22 or newer",
       f"with --motion a missing Node.js and graphics layer are planned, the layer after Node.js: {list(_items)}")
_names = [p_["item"] for p_ in _j["install_plan"]]
expect(_names.index("Node.js 22 or newer") < _names.index("HyperFrames graphics layer"), f"Node.js comes before the layer that needs it: {_names}")
_j2 = json.loads(subprocess.run([sys.executable, str(scripts / "check_env.py")], capture_output=True, text=True, env=_bare).stdout)
expect(not any("Node" in p_["item"] or "HyperFrames" in p_["item"] for p_ in _j2["install_plan"]), "without --motion the graphics layer is not part of the plan")

# promo voice: HeyGen's tool wrapped, checked without spending credits (the tool and the network are faked)
import promo_voice as _pv
_real = (_pv.find_heygen, _pv.run_heygen, _pv.urllib.request.urlopen)
try:
    _pv.find_heygen = lambda: None
    _st = _pv.status()
    expect(_st["installed"] is False and "install" in _st["fix"], f"a missing heygen is reported with a fix: {_st}")
    _tx = tmp / "voice_text.txt"; _tx.write_text("Meet Krithi, an agent that delivers.\n", encoding="utf-8")
    _o = _pv.speak(_ns := type("A", (), {"text_file": str(_tx), "out": str(tmp / "v1.wav"), "voice_id": None, "model": None, "language": None, "brand": str(scripts.parent / "assets/brand/brand.json")})())
    expect(_o["ok"] is False and "not ready" in _o["error"], f"speak without heygen must refuse: {_o}")
    _calls = []
    def _fake_run(args, timeout=300):
        _calls.append(args)
        if args[:3] == ["user", "me", "get"]:
            left = 100 - sum(1 for c in _calls if c[:3] == ["model", "audio", "tts"])
            return {"data": {"email": "t@x", "billing_type": "subscription", "subscription": {"plan": "creator", "credits": {"premium_credits": {"remaining": left}, "add_on_credits": {}}}}}, None
        if args[:4] == ["model", "audio", "tts", "create"]:
            return {"data": {"audio_url": "https://example.invalid/a.wav", "duration": 4.2}}, None
        if args[:4] == ["model", "audio", "voices", "list"]:
            return {"data": [{"name": "Janet", "voice_id": "v1", "gender": "female", "locale": "en-US", "tags": ["Warm"], "preview_audio_url": "https://p"}], "has_more": True}, None
        return None, "unexpected"
    _pv.find_heygen = lambda: "/fake/heygen"
    _pv.run_heygen = _fake_run
    class _Resp(io.BytesIO):
        def __enter__(self): return self
        def __exit__(self, *a): return False
    _pv.urllib.request.urlopen = lambda url, timeout=0: _Resp(b"RIFFfake")
    _o = _pv.speak(_ns)
    expect(_o["ok"] and (tmp / "v1.wav").read_bytes() == b"RIFFfake" and _o["credits_before"] == 100 and _o["credits_after"] == 99 and _o["credits_used"] == 1, f"speak saves the audio and reports the credits: {_o}")
    _t = [c for c in _calls if c[:4] == ["model", "audio", "tts", "create"]][0]
    expect("--voice-id" in _t and _t[_t.index("--voice-id") + 1] == "83548de556df48ba8c09c42a57c51d85" and _t[_t.index("--model") + 1] == "heygen-voice-1-turbo", f"the brand's default voice and model are used: {_t}")
    expect(_pv.speak(_ns)["ok"] is False, "speak must not overwrite an earlier voice")
    _ns.out = str(tmp / "v2.wav"); _tx.write_text("x" * 10001, encoding="utf-8")
    expect(_pv.speak(_ns)["ok"] is False and "10000" in _pv.speak(_ns)["error"], "a script over 10,000 characters is refused")
    _tx.write_text("   ", encoding="utf-8")
    expect(_pv.speak(_ns)["ok"] is False, "an empty script is refused")
    _vv = _pv.voices(type("V", (), {"query": "warm", "gender": "female", "language": "en", "limit": 5})())
    expect(_vv["ok"] and _vv["voices"][0]["name"] == "Janet" and _vv["more"] is True, f"voices are listed compactly: {_vv}")
    _vc = [c for c in _calls if c[:4] == ["model", "audio", "voices", "list"]][0]
    expect(_vc[_vc.index("--query") + 1] == "warm" and "--gender" in _vc, "the search terms reach heygen")
    def _fake_run2(args, timeout=300):
        q = args[args.index("--query") + 1] if "--query" in args else ""
        hit = {"warm": [{"name": "W", "voice_id": "w1"}], "confident": [{"name": "C", "voice_id": "c1"}]}.get(q, [])
        return {"data": hit, "has_more": False}, None
    _pv.run_heygen = _fake_run2
    _v2 = _pv.voices(type("V", (), {"query": "warm confident narrator", "gender": None, "language": "en", "limit": 5})())
    expect(_v2["ok"] and {v["voice_id"] for v in _v2["voices"]} == {"w1", "c1"} and "any one" in _v2["note"], f"a phrase that finds nothing falls back to its single words: {_v2}")
    _pv.run_heygen = _fake_run
    _bv = tmp / "bv.json"; _bv.write_text(json.dumps({"voice": {"voice_id": "abc"}}))
    expect(_pv.brand_voice(str(_bv))["voice_id"] == "abc" and _pv.brand_voice(str(_bv))["model"] == "heygen-voice-1-turbo", "a brand's voice settings override the defaults one by one")
finally:
    _pv.find_heygen, _pv.run_heygen, _pv.urllib.request.urlopen = _real
_vj = json.loads(subprocess.run([sys.executable, str(scripts / "check_env.py"), "--voice"], capture_output=True, text=True, env={**os.environ, "PATH": "/nonexistent", "HOME": str(tmp / "nohome")}).stdout)
_vi = {p_["item"]: p_ for p_ in _vj["install_plan"]}
expect("HeyGen's command-line tool (heygen)" in _vi and _vi["HeyGen's command-line tool (heygen)"]["who"] == "user" and "Sign in to HeyGen with the team account" in _vi, f"--voice plans the tool and the sign-in as steps for the user: {list(_vi)}")

# a scene field of the wrong type is an error message, not a crash (from the blind test)
_wt = _ps.check_scene({"type": "pile", "say": "x", "data": {"label": "B", "cards": ["a", "b"]}}, "t")
expect(_wt and "wrong type" in _wt[0], f"cards given as a list must be reported, not raise: {_wt}")
expect(_ps.check_scene({"type": "grid", "say": "x", "data": {"label": "L", "rows": "two"}}, "t"), "text where a number belongs must be reported")
_ct = json.loads(run("render_promo.py", "--audio", str(_vo), "--transcript", _ptr, "--promo", write("st.json", {"scenes": [{"type": "pile", "say": "Meet the agent", "data": {"label": "B"}}, {"type": "pile", "say": "at every gate", "data": {"label": "C"}}]}), "--check").stdout)
expect(_ct["ok"] and len(_ct["scene_times"]) == 2 and _ct["scene_times"][0]["seconds"] > 0 and "to" in _ct["scene_times"][0], f"--check lists each scene's times: {_ct}")

# promo polish: scenes scale up as far as their text allows; end card defaults and kicker
_oc = lambda a, b: {"type": "outcomes", "data": {"rows": [{"from": a, "to": b}]}}
expect(_ps.fit_cap(_oc("A", "B")) > _ps.fit_cap(_oc("Reviewer approves", "Change goes ahead")) > _ps.fit_cap(_oc("A very long left side text here", "and a long right side text")), "longer text lowers how far a scene may scale")
_pl = _ps.place([{"type": "outcomes", "data": {"rows": [{"from": "A", "to": "B"}]}}], 336, 1200)[0]
expect(1.25 < _pl["fit"] <= _ps.MAX_FIT, f"a small scene scales past the old 1.25 limit but not beyond the maximum: {_pl['fit']}")
_mid = _oc("Reviewer approves", "Merged")
_pl2 = _ps.place([_mid], 336, 1200)[0]
expect(1.0 < _ps.fit_cap(_mid) < _ps.MAX_FIT and _pl2["fit"] <= _ps.fit_cap(_mid) + 1e-3, f"place never scales past the text's own limit: {_pl2['fit']} vs {_ps.fit_cap(_mid)}")
_wide = {"type": "outcomes", "say": "x", "data": {"rows": [{"from": "A very long left side text here", "to": "and a long right side text"}]}}
expect(any("too long to fit" in e for e in _ps.check_scene(_wide, "t")), "text too wide for the frame even at normal size is refused")
_tn = {"type": "timeline", "data": {"nodes": [{"label": "Req"}, {"label": "Plan"}, {"label": "Code"}]}}
_tn6 = {"type": "timeline", "data": {"nodes": [{"label": "Ticket"}] * 6}}
expect(_ps.fit_cap(_tn) > _ps.fit_cap(_tn6), "more timeline nodes lower the limit")
_es = [{"type": "end", "data": {"button": "Go"}}]
_ps.fill_end_defaults(_es, {"name": "lowtouch.ai", "shorts": {"end_card": {"url": "www.lowtouch.ai"}}})
expect(_es[0]["data"]["name"] == "lowtouch" and _es[0]["data"]["accent"] == ".ai" and _es[0]["data"]["url"] == "www.lowtouch.ai", f"an end card with no name or address takes the brand's: {_es[0]['data']}")
_es2 = [{"type": "end", "data": {"name": "Acme", "url": "acme.io"}}]
_ps.fill_end_defaults(_es2, {"name": "lowtouch.ai", "shorts": {"end_card": {"url": "www.lowtouch.ai"}}})
expect(_es2[0]["data"]["name"] == "Acme" and _es2[0]["data"]["url"] == "acme.io", "an end card that gives its own name and address keeps them")
expect(not _ps.check_scene({"type": "end", "say": "x", "data": {"button": "Go", "kicker": "Krithi · Review"}}, "t"), "an end card needs no name, and may have a kicker")
expect(">KRITHI · PULL REQUEST REVIEW<" in _ps.build_page([{"type": "end", "data": {"name": "n", "kicker": "Krithi · Pull request review"}, "say": "x", "start": 0, "end": 4, "fit": 1.0, "top": 0, "part_at": {}}], _cols, [], 1080, 864, 5.0), "the kicker shows on the end card, in capitals")

# promo stat scene: one big number
_st = {"type": "stat", "say": "Your backlog", "data": {"before": "Two weeks of sprint work", "value": "0.5", "unit": "day", "label": "per AI sprint", "strike_say": "keeps growing", "value_say": "ticket"}}
expect(not _ps.check_scene(_st, "t"), f"a valid stat scene: {_ps.check_scene(_st, 't')}")
expect(_ps.check_scene({"type": "stat", "say": "x", "data": {"unit": "day"}}, "t"), "a stat needs a value")
expect(_ps.check_scene({"type": "stat", "say": "x", "data": {"value": "12345678"}}, "t"), "a value over 7 characters is refused")
_er = []
_sr = _ps.resolve({"scenes": [_st]}, _sw, 9.0, _er, [], _fp)
_sp = {n: p_["at"] for n, i, p_ in _ps._parts(_sr[0])}
expect(not _er and set(_sp) == {"strike", "value"} and _sp["value"] > _sp["strike"], f"the strike and the number are timed on their own words: {_er} {_sp}")
_pg2 = lambda d: _ps.build_page([{"type": "stat", "data": d, "say": "x", "start": 0, "end": 6, "fit": 1.0, "top": 0, "part_at": {}}], _cols, [], 1080, 864, 7.0)
_h1 = _pg2({"value": "0.5", "unit": "day"})
expect("toFixed(1)" in _h1 and 'class="stv"' in _h1 and 'class="sl"' not in _h1, "a numeric value counts up, keeping its decimals, and uses its own style names")
expect("toFixed" not in _pg2({"value": "3x"}), "a value that is not a plain number does not count up")
expect('class="stb"' not in _pg2({"value": "5"}) and 'class="stb"' in _pg2({"value": "5", "before": "Before"}), "the struck-out line shows only with a before figure")
expect("padding-top" in _ps.build_page([{"type": "boundary", "data": {"label": "L"}, "say": "x", "start": 0, "end": 4, "fit": 1.0, "top": 0, "part_at": {}}], _cols, [], 1080, 864, 5.0), "the boundary box leaves room for its tab above")
expect(0 < _ps.fit_cap(_st) <= 3 and _ps.est_height(_st) > 0, "a stat has a size estimate and a limit")

# promo outcomes rows: a detail line, and a warning for rows that say nothing
_ro = {"type": "outcomes", "say": "x", "data": {"rows": [{"kicker": "K", "from": "Reviewer", "to": "Decides", "sub": "Always a person"}]}}
expect(not _ps.check_scene(_ro, "t"), f"an outcomes row may have a sub line: {_ps.check_scene(_ro, 't')}")
expect(_ps.check_scene({**_ro, "data": {"rows": [{"from": "A", "to": "B", "sub": "x" * 41}]}}, "t"), "a sub line over 40 characters is refused")
_h_sub = _ps.build_page([{**_ro, "start": 0, "end": 5, "fit": 1.0, "top": 0, "part_at": {}}], _cols, [], 1080, 864, 6.0)
expect("<em>Always a person</em>" in _h_sub, "the sub line is drawn under the row")
expect(_ps.est_height({"type": "outcomes", "data": {"rows": [{"from": "a", "to": "b", "sub": "c"}]}}) > _ps.est_height({"type": "outcomes", "data": {"rows": [{"from": "a", "to": "b"}]}}), "a sub line adds height")
expect(_ps.repeats("Flag", "Flagged") and _ps.repeats("Same", "same!") and not _ps.repeats("Database migration", "Flagged"), "repeats compares the plain letters, either way round")
_cw = _ps.content_warnings({"type": "outcomes", "data": {"rows": [{"from": "Flag", "to": "Flagged"}, {"from": "Human", "to": "Decision"}, {"from": "Human", "to": "Decision"}]}}, "S")
expect(len(_cw) == 2 and "say the same" in _cw[0] and "same apart" in _cw[1], f"repeating and duplicate rows are warned about: {_cw}")
_ew = []
_ps.resolve({"scenes": [{"type": "outcomes", "say": "Meet the agent", "data": {"rows": [{"from": "Flag", "to": "Flagged"}]}}]}, [{"word": w, "start": 0.4 * i, "end": 0.4 * i + 0.3} for i, w in enumerate("Meet the agent that delivers".split())], 4.0, [], _ew, _fp)
expect(any("say the same" in w for w in _ew), f"resolve passes the row warnings on: {_ew}")

# promo: rows and trail lines are on screen as faint placeholders before their words are spoken
_gh = _ps.build_page([{"type": "outcomes", "data": {"rows": [{"from": "A", "to": "B"}, {"from": "C", "to": "D"}]}, "say": "x", "start": 0, "end": 8, "fit": 1.0, "top": 0, "part_at": {"rows0": 3.0, "rows1": 5.0}}], _cols, [], 1080, 864, 9.0)
expect('opacity: 0.35' in _gh and 'class="oc"' in _gh and "immediateRender: false" in _gh, "outcomes rows show as faint outlines first")
from html.parser import HTMLParser as _HP
class _Nest(_HP):
    def __init__(self):
        super().__init__(); self.stack, self.bad = [], []
    def handle_starttag(self, tag, attrs):
        if tag == "div" and "p" in self.stack:
            self.bad.append("div inside p")
        if tag not in ("br", "i", "u") or tag in ("i", "u"):
            self.stack.append(tag)
    def handle_endtag(self, tag):
        if tag in self.stack:
            while self.stack and self.stack.pop() != tag:
                pass
_nest = _Nest(); _nest.feed(_gh)
expect(not _nest.bad, f"the row markup must not put a block inside a paragraph (the browser would split it): {_nest.bad}")
import re as _re
_first = [float(m.group(1)) for m in _re.finditer(r'tl.fromTo\("#s1o0", \{opacity: 0\}, \{opacity: 0.35[^}]*\}, ([0-9.]+)\)', _gh)]
expect(_first and _first[0] < 3.0, f"the outline of a row appears before the row's words (at 3.0 s): {_first}")
_bg = _ps.build_page([{"type": "boundary", "data": {"label": "L", "trail": [{"text": "Stays inside", "say": "x"}]}, "say": "x", "start": 0, "end": 8, "fit": 1.0, "top": 0, "part_at": {"trail0": 4.0}}], _cols, [], 1080, 864, 9.0)
expect('class="gh"' in _bg and 'class="tc"' in _bg and "Stays inside" in _bg, "a trail line has a placeholder bar until it is spoken")

# blind-test fixes: title size, timeline end labels, sparse scene starts, repeated end-card text, real last-scene length
import promo as _pm2
_Fb = _Font(scripts.parent / "assets/brand/fonts/Poppins-Bold.ttf")
_c2 = _pm2.settings({})
_s_short, _s_long, _s_huge = (_pm2.title_size(_Fb, t, 1080, 1920, _c2) for t in ("Meet Krithi", "Krithi writes unit tests", "A title that is far too long to fit across"))
expect(_s_short == _pm2.title_size(_Fb, "Hi", 1080, 1920, _c2), "short titles all use the same size, as in the reference")
expect(_s_huge < _s_long < _s_short, f"a title shrinks only once it would be too wide: {_s_short} {_s_long} {_s_huge}")
expect(_Fb.width("Krithi writes unit tests", _s_long) <= 1080 * 0.84 + 2, "a long title stays within the widest allowed")
_edge = lambda labels: {"type": "timeline", "data": {"nodes": [{"label": l} for l in labels]}}
_tlh = _ps.build_page([{**_edge(["Read", "Check", "Propose tests"]), "say": "x", "start": 0, "end": 6, "fit": 1.0, "top": 0, "part_at": {}}], _cols, [], 1080, 864, 7.0)
expect('class="tn first"' in _tlh and 'class="tn last"' in _tlh and _tlh.count('class="tn"') == 1 and ".tn.last span" in _tlh, "the first and last timeline labels line up with their dots, so a long end label cannot leave the frame")
_sp = {"scenes": [{"type": "stat", "say": "Meet the agent", "data": {"value": "7", "before": "B", "value_say": "every gate"}}]}
_spw = []
_ps.resolve(_sp, [{"word": w, "start": 0.9 * i, "end": 0.9 * i + 0.4} for i, w in enumerate("Meet the agent that delivers, with a human at every gate.".split())], 11.0, [], _spw, _fp)
expect(any("shows little" in w for w in _spw), f"a scene whose first part comes much later is warned about: {_spw}")
_ew2 = _ps.content_warnings({"type": "end", "data": {"line": "Book a demo", "button": "Book a demo"}}, "S")
expect(_ew2 and "repeats the button" in _ew2[0], f"an end-card line that repeats its button is warned about: {_ew2}")
expect(not _ps.content_warnings({"type": "end", "data": {"line": "See it on your own pull requests.", "button": "Book a demo"}}, "S"), "different line and button are fine")
_st2 = json.loads(run("render_promo.py", "--audio", str(_vo), "--transcript", _ptr, "--promo", write("lastscene.json", {"scenes": [{"type": "pile", "say": "Meet the agent", "data": {"label": "B"}}, {"type": "pile", "say": "at every gate", "data": {"label": "C"}}]}), "--check").stdout)
expect(_st2["scene_times"][-1]["to"] > 11.5 and abs(_st2["scene_times"][-1]["seconds"] - (_st2["scene_times"][-1]["to"] - _st2["scene_times"][-1]["from"])) < 0.15, f"the last scene's length includes the closing picture: {_st2['scene_times'][-1]}")

# promo captions: written numbers split by speech recognition are put back together; thin and repetitive scene plans are flagged
_jw = _pm2.join_numbers([{"word": w, "start": i * 0.3, "end": i * 0.3 + 0.2} for i, w in enumerate(["has", "4", ",200", "panels", "saves", "20", "%", "on", "More", "than", "3", ",000", "homes.", "Book", "in", "10", "minutes."])])
expect([x["word"] for x in _jw] == ["has", "4,200", "panels", "saves", "20%", "on", "More", "than", "3,000", "homes.", "Book", "in", "10", "minutes."], f"split numbers are joined: {[x['word'] for x in _jw]}")
expect(abs(_jw[1]["start"] - 0.3) < 1e-9 and abs(_jw[1]["end"] - 0.8) < 1e-9, "a joined number keeps the first piece's start and the last piece's end")
expect(_pm2.join_numbers([{"word": ",200", "start": 0, "end": 1}])[0]["word"] == ",200", "a piece with no number before it is left alone")
_ow = _ps.content_warnings({"type": "outcomes", "data": {"rows": [{"from": "Power from your share", "to": "Credit on your bill"}]}}, "S")
expect(any("one row looks thin" in w for w in _ow), f"a one-row outcomes scene is flagged as thin: {_ow}")
_rw = []
_ps.resolve({"scenes": [{"type": "outcomes", "say": w, "data": {"rows": [{"from": "A", "to": "B"}, {"from": "C", "to": "D"}]}} for w in ("Meet", "the", "agent", "that")]}, [{"word": w, "start": 1.0 * i, "end": 1.0 * i + 0.4} for i, w in enumerate("Meet the agent that delivers, with a human at every gate.".split())], 12.0, [], _rw, _fp)
expect(any("repetitive" in w for w in _rw), f"four scenes of the same type are flagged as repetitive: {_rw}")
from validate_cutlist import validate

# filler sounds ("um", "uh"): kept in the transcript, ignored by captions, cut only where the audio backs them up
import _vlib as _vl
import apply_fillers as _af
expect(all(_vl.is_filler(x) for x in ("Um,", "uh.", "Hmm", "Erm", "uhh")) and not any(_vl.is_filler(x) for x in ("ah", "umbrella", "um-hm", "so", "like")), "what counts as a filler sound")
_ft = {"segments": [{"words": [{"word": "so", "start": 0.5, "end": 0.95}, {"word": "um,", "start": 1.1, "end": 1.45}, {"word": "yes", "start": 1.55, "end": 2.0}]}]}
expect([w["word"] for w in _vl.words_of(_ft)] == ["so", "yes"] and [w["word"] for w in _vl.words_of(_ft, fillers=True)] == ["so", "um,", "yes"] and len(_vl.fillers_of(_ft)) == 1, "words_of leaves fillers out unless asked")
_fdb = [-20.0] * 60
for _k in range(60):
    if 0.95 <= _k * 0.05 <= 1.05 or 1.45 <= _k * 0.05 <= 1.55:
        _fdb[_k] = -45.0
_flv = _vl.Levels({"db": _fdb, "threshold_db": -35.0, "t0": 0.0, "step": 0.05})
_fc = _vl.filler_cuts(_ft, _flv, -20.0)
expect(len(_fc) == 1 and _fc[0]["safe"] and 0.95 <= _fc[0]["cut"][0] <= 1.1 and 1.4 <= _fc[0]["cut"][1] <= 1.55, f"a filler with sound and a dip is cut between the dips: {_fc}")
_qdb = [-20.0 if (_k * 0.05 < 0.95 or _k * 0.05 > 1.55) else -70.0 for _k in range(60)]
_fq = _vl.filler_cuts(_ft, _vl.Levels({"db": _qdb, "threshold_db": -35.0, "t0": 0.0, "step": 0.05}), -20.0)
expect(not _fq[0]["safe"] and "no sound" in _fq[0]["reason"], f"a filler in near-silence (invented by the transcriber) is not cut: {_fq}")
_cdb = [-20.0] * 60
_fcont = _vl.filler_cuts(_ft, _vl.Levels({"db": _cdb, "threshold_db": -35.0, "t0": 0.0, "step": 0.05}), -20.0)
expect(not _fcont[0]["safe"] and "runs straight on" in _fcont[0]["reason"], f"a filler the voice runs straight through is left in: {_fcont}")
# a filler that follows a word with a dip between them is cut from the dip, so the word's tail is kept
_ft5 = {"segments": [{"words": [{"word": "so", "start": 0.5, "end": 0.95}, {"word": "um,", "start": 1.1, "end": 1.4}, {"word": "yes", "start": 1.7, "end": 2.2}]}]}
_db5 = [-20.0] * 60
for _k in range(60):
    _t5 = _k * 0.05
    if 1.0 <= _t5 < 1.10 or 1.45 <= _t5 < 1.70:
        _db5[_k] = -55.0
_f5 = _vl.filler_cuts(_ft5, _vl.Levels({"db": _db5, "threshold_db": -35.0, "t0": 0.0, "step": 0.05}), -20.0)
expect(_f5[0]["safe"] and 1.0 <= _f5[0]["cut"][0] <= 1.12, f"a filler after a word with a dip between is cut from the dip, keeping the word's tail: {_f5}")
expect(not _vl.filler_cuts(_ft, None, None)[0]["safe"], "without audio levels nothing is cut")
# the transcript's own time for a filler can be off: the burst of sound between the neighbouring words is what gets cut
_ft2 = {"segments": [{"words": [{"word": "so", "start": 0.5, "end": 0.95}, {"word": "um,", "start": 1.40, "end": 1.50}, {"word": "yes", "start": 1.75, "end": 2.2}]}]}
_db2 = [-20.0] * 60
for _k in range(60):
    _t = _k * 0.05
    if 0.95 <= _t < 1.05 or 1.40 <= _t < 1.70:
        _db2[_k] = -60.0
_fm = _vl.filler_cuts(_ft2, _vl.Levels({"db": _db2, "threshold_db": -35.0, "t0": 0.0, "step": 0.05}), -20.0)
expect(_fm[0]["safe"] and 1.0 <= _fm[0]["cut"][0] <= 1.1 and 1.35 <= _fm[0]["cut"][1] <= 1.45, f"the cut covers the burst of sound in the gap, not the transcript's time for the filler: {_fm}")
_ft3 = {"segments": [{"words": [{"word": "so", "start": 0.5, "end": 0.95}, {"word": "um,", "start": 1.0, "end": 1.1}, {"word": "uh,", "start": 1.2, "end": 1.3}, {"word": "yes", "start": 1.55, "end": 2.0}]}]}
_f3 = _vl.filler_cuts(_ft3, _flv, -20.0)
expect(sum(x["safe"] for x in _f3) == 1 and any("same sound" in x["reason"] for x in _f3), f"two filler tokens for one burst of sound make one cut: {_f3}")
_db4 = [-20.0 if (_k * 0.05 < 0.95 or _k * 0.05 >= 1.40) else -60.0 for _k in range(60)]
for _k in range(60):
    if 1.30 <= _k * 0.05 < 1.40:
        _db4[_k] = -20.0
_f4 = _vl.filler_cuts({"segments": [{"words": [{"word": "so", "start": 0.5, "end": 0.95}, {"word": "um,", "start": 1.0, "end": 1.2}, {"word": "yes", "start": 1.40, "end": 2.0}]}]}, _vl.Levels({"db": _db4, "threshold_db": -35.0, "t0": 0.0, "step": 0.05}), -20.0)
expect(not _f4[0]["safe"], f"a short burst that is just the start of the next word is not a filler: {_f4}")
_cuts_in_word = _vl.filler_cuts({"segments": [{"words": [{"word": "so", "start": 0.5, "end": 1.2}, {"word": "um,", "start": 1.1, "end": 1.4}, {"word": "yes", "start": 1.55, "end": 2.0}]}]}, _flv, -20.0)[0]
expect(not _cuts_in_word["cut"] or _cuts_in_word["cut"][0] >= 1.2 - 1e-9, f"a cut never starts before the previous word ends: {_cuts_in_word}")
expect(_vl.subtract_ranges([{"start": 0, "end": 10}], [(2, 3), (5, 5.05)]) == [{"start": 0, "end": 2}, {"start": 3, "end": 5}, {"start": 5.05, "end": 10}], "subtract_ranges drops the cut spans and tiny leftovers")
_an = {"candidates": [], "fillers": [{"safe": True, "cut": [5.0, 5.5], "word": "um"}, {"safe": False, "cut": [8.0, 8.5], "word": "uh"}]}
_kk = _vl.clip_keep({"start": 0, "end": 10}, _an)
expect(_kk == [{"start": 0, "end": 5.0}, {"start": 5.5, "end": 10}], f"a clip drops the fillers that are safe to cut and keeps the rest: {_kk}")
expect(_vl.clip_keep({"start": 0, "end": 10, "remove_fillers": False}, _an) == [{"start": 0, "end": 10}], "a clip can keep its fillers")
_acl = {"version": 1, "source": {"duration": 100}, "keep": [{"start": 0, "end": 50}, {"start": 52, "end": 100}], "cuts": [{"start": 50, "end": 52, "kind": "pause", "reason": "x"}]}
_aan = {"fillers": [{"at": "00:00:10", "word": "um,", "cut": [10.0, 10.4], "safe": True}, {"at": "00:00:51", "word": "uh,", "cut": [51.9, 52.3], "safe": True}, {"at": "00:00:30", "word": "uh", "cut": [30, 30.3], "safe": False, "reason": "quiet"}]}
import copy as _cp
_c2, _rep = _af.apply(_cp.deepcopy(_acl), _aan)
expect(_rep["fillers_cut"] == 2 and _rep["left_in_count"] == 1 and _c2["keep"] == [{"start": 0, "end": 10.0}, {"start": 10.4, "end": 50}, {"start": 52.3, "end": 100}], f"apply_fillers cuts the safe fillers out of keep: {_rep} {_c2['keep']}")
expect(any(c["kind"] == "filler" for c in _c2["cuts"]) and any("and a filler" in c["reason"] for c in _c2["cuts"] if c["kind"] == "pause"), "a filler next to a pause joins that cut, so one cut explains each removed stretch")
expect(_af.apply(_c2, _aan)[1]["fillers_cut"] == 0 and _af.apply(_cp.deepcopy(_acl), _aan, keep_fillers=True)[0]["keep"] == _acl["keep"], "running it twice, or with --keep, changes nothing")
_vc = [{"start": 0, "end": 10.0}, {"start": 10.4, "end": 50}]
_vw, _ve, _vi = None, None, None
_ve2, _vw2, _vi2 = validate({"version": 1, "source": {"duration": 60}, "keep": _vc, "cuts": [{"start": 10.0, "end": 10.4, "kind": "filler", "reason": "filler"}, {"start": 50, "end": 60, "kind": "tail", "reason": "end"}]}, None, _vl.Levels({"db": [-20.0] * 1200, "threshold_db": -35.0, "t0": 0.0, "step": 0.05}))
expect(not any("may clip a word" in w and ("00:00:10" in w) for w in _vw2), f"a filler cut's edges do not raise the 'may clip a word' warning: {_vw2}")
import transcribe as _trn
expect(_trn.cache_key([{"path": str(_vo), "duration": 12.0}], "small", "auto", (), 30.0, True) != _trn.cache_key([{"path": str(_vo), "duration": 12.0}], "small", "auto", (), 30.0, False), "asking for fillers changes the cache key, so an old transcript is not reused")
expect("Umm" in _trn.VERBATIM and _trn.VERSION >= 4, "the transcription prompt shows that fillers belong")
_md = _trn.to_markdown({"engine": "x", "granularity": "word", "segments": [{"words": [{"word": "So", "start": 0, "end": 0.3}, {"word": "um,", "start": 0.4, "end": 0.7}, {"word": "yes.", "start": 0.8, "end": 1.1}]}]})
expect("um" not in _md.lower().replace("transcript", "").replace("summary", "") and "So yes." in _md, f"the readable transcript leaves fillers out: {_md}")

# a filler cut that stops just short of a pause cut is stretched over the blip between them
_bl = {"version": 1, "source": {"duration": 100}, "keep": [{"start": 0, "end": 39.5}, {"start": 39.6, "end": 100}], "cuts": [{"start": 39.5, "end": 39.6, "kind": "pause", "reason": "p"}]}
_bl2 = {"version": 1, "source": {"duration": 100}, "keep": [{"start": 0, "end": 40.4}, {"start": 40.9, "end": 100}], "cuts": [{"start": 40.4, "end": 40.9, "kind": "pause", "reason": "p"}]}
_blc, _blr = _af.apply(_bl2, {"fillers": [{"at": "00:00:39", "word": "uh,", "cut": [39.7, 40.35], "safe": True}]})
expect(all(k["end"] - k["start"] >= 0.1 for k in _blc["keep"]) and _blc["keep"][0]["end"] == 39.7 and _blc["keep"][1]["start"] == 40.9, f"no blip under 0.1 s is left between a filler cut and a pause cut: {_blc['keep']}")
# a cut list whose filler cut starts a few ms before the transcript's end of the word before it still validates (it was checked by ear)
_vl2 = validate({"version": 1, "source": {"duration": 60}, "keep": [{"start": 0, "end": 39.67}, {"start": 40.32, "end": 60}], "cuts": [{"start": 39.67, "end": 40.32, "kind": "filler", "reason": "filler sound (\"uh\") at 00:00:39"}]},
                {"segments": [{"words": [{"word": "for,", "start": 39.0, "end": 39.73}, {"word": "requirements", "start": 40.9, "end": 41.5}]}]})
expect(not _vl2[0], f"a filler cut may start inside the word's transcript time: {_vl2[0]}")

# align_fillers: which gap a written filler belongs to, and what is cut in it
import align_fillers as _af
_segs = _af.segments([{"word": "w%d" % i, "start": i * 1.0, "end": i * 1.0 + 0.5} for i in range(80)])
expect(len(_segs) >= 3 and sum(len(x) for x in _segs) == 80, "words are split into several stretches, none lost")
_lv = _vl.Levels({"db": [-60.0] * 200 + [-20.0] * 30 + [-60.0] * 200, "threshold_db": -40.0, "t0": 0.0, "step": 0.02})   # sound from 4.0 s to 4.6 s
_al = [{"word": "so", "start": 3.0, "end": 3.4, "filler": False, "ws": 3.0, "we": 3.4},
       {"word": "um,", "start": 4.1, "end": 4.3, "filler": True, "ws": 3.9, "we": 4.1},   # the recogniser's time for the filler is 0.2 s off
       {"word": "the", "start": 5.5, "end": 5.7, "filler": False, "ws": 5.5, "we": 5.7}]
_c = _af.sound_cuts(_al, _lv, -24.0, 0.05, 0.04, 0.12, 3.0)
expect(len(_c) == 1 and _c[0]["written"] and _c[0]["cut"][0] <= 4.05 and _c[0]["cut"][1] >= 4.55, f"the whole sound in the gap is cut even though the filler's time is off: {_c}")
expect(_c[0]["cut"][0] > 3.4 and _c[0]["cut"][1] < 5.5, "the cut stays clear of the words on both sides")
_al2 = [_al[0], _al[2]]
_c2 = _af.sound_cuts(_al2, _lv, -24.0, 0.05, 0.04, 0.12, 3.0)
expect(len(_c2) == 1 and not _c2[0]["written"] and _c2[0]["cut"][0] >= 3.5 and _c2[0]["cut"][1] <= 5.4, f"a sound in a long pause (1.5 s here) with no filler written is cut, well clear of the words: {_c2}")
_al3 = [{"word": "so", "start": 3.0, "end": 3.95, "filler": False, "ws": 3.0, "we": 3.95}, {"word": "the", "start": 4.5, "end": 4.9, "filler": False, "ws": 4.5, "we": 4.9}]
expect(_af.sound_cuts(_al3, _lv, -24.0, 0.05, 0.04, 0.12, 3.0) == [], "a sound in a short gap (0.55 s) with no filler written is left alone")

# align_fillers: repeated words and restarted phrases
_R = lambda ws: [{"word": w, "start": i * 0.3, "end": i * 0.3 + 0.25} for i, w in enumerate(ws)]
_rc = _af.restart_cuts(_R("so there, there is a certain, there are a certain guidelines you need".split()))
expect(len(_rc) == 1 and _rc[0]["kind"] == "restart" and _rc[0]["text"] == "there there is a certain", f"a repeat and a restart in a row become one cut that keeps the last try: {_rc}")
expect(_rc[0]["cut"][1] <= 6 * 0.3 and _rc[0]["cut"][0] >= 0.3 - 0.01, f"the cut stops before the kept word starts and does not reach the word before: {_rc}")
_rc2 = _af.restart_cuts(_R("it is very, very good in the system, in the cloud that, that works".split()))
expect([c["text"] for c in _rc2] == ["that"], f"a repeat said on purpose (very, very) and a phrase that only begins the same (in the system, in the cloud) are left alone: {_rc2}")

# analyse: the level windows' step must not drift (printed times have 4 decimals; a median of rounded differences made it 0.0167, late by 0.12 s a minute)
import analyse as _an
_wst, _wev = _an.window_step([round(i / 60.0, 4) for i in range(14581)])
expect(_wev and abs(_wst - 1 / 60.0) * 14580 < 0.01, f"window_step stays within 10 ms over a 4-minute recording: {_wst}")

# align_fillers: parallel phrases and lists are not restarts (they lost real words in a demo run)
for _txt in ("it can also look at tickets and pickup tickets and process them. it can look at trades and validate them",
             "somebody who has the domain knowledge, somebody who has the product knowledge and somebody who has the eye towards the target",
             "even if the human is not in the loop. and of course, human in the loop is always recommended"):
    _rp = _af.restart_cuts(_R(_txt.split()))
    expect(not _rp, f"a list of parallel clauses or a phrase said again later is not a false start: {_txt!r} -> {_rp}")
_rp2 = _af.restart_cuts(_R("somebody who has has the domain knowledge".split()))
expect([c["text"] for c in _rp2] == ["has"], f"an immediate repeat inside a clause is still cut: {_rp2}")
import apply_fillers as _apf
_an = {"fillers": [{"at": "00:00:05", "word": "x", "text": "x", "restart": "restart", "safe": True, "cut": [5.0, 5.5], "start": 5.0, "end": 5.5},
                   {"at": "00:00:07", "word": "um", "safe": True, "cut": [7.0, 7.3], "start": 7.0, "end": 7.3}]}
expect(_apf.keep_at(_an, {"00:00:05", "00:00:07"}) == ["00:00:05"] and not _an["fillers"][0]["safe"] and _an["fillers"][1]["safe"],
       "keep-at leaves a chosen repeat or false-start cut in and never touches a filler sound")
_c3, _rep3 = _apf.apply({"keep": [{"start": 0, "end": 20}], "cuts": []}, {"fillers": [dict(_an["fillers"][1]), {"at": "00:00:12", "word": "a b", "text": "a b", "restart": "restart", "safe": True, "cut": [12.0, 12.5], "start": 12.0, "end": 12.5}]})
expect(_rep3["restarts"] == [{"at": "00:00:12", "removed": "a b", "kind": "restart"}], f"apply_fillers lists the words each repeat or false start removes: {_rep3}")

# align_fillers: a written filler whose sound comes in two bursts (a dip or quiet between) is cut as one stretch, not only at the first burst
_st = 0.0167
def _tl(parts):
    out = []
    for dur, lvl in parts:
        out += [lvl] * int(round(dur / _st))
    return out
_lv3 = _vl.Levels({"db": _tl([(0.5, -60.0), (0.3, -20.0), (0.2, -60.0), (0.3, -22.0), (0.5, -62.0), (0.2, -24.0), (0.1, -60.0), (0.4, -18.0), (0.5, -60.0)]), "threshold_db": -40.0, "t0": 0.0, "step": _st})
_al7 = [{"word": "to,", "start": 0.5, "end": 0.8, "filler": False, "ws": 0.5, "we": 0.8},
        {"word": "uh,", "start": 1.0, "end": 2.0, "filler": True, "ws": 1.0, "we": 2.0},
        {"word": "building", "start": 2.1, "end": 2.5, "filler": False, "ws": 2.1, "we": 2.5}]
_c7 = [c for c in _af.sound_cuts(_al7, _lv3, -20.0, 0.05, 0.04, 0.12, 3.0) if c["word"] == "uh,"]
expect(len(_c7) == 1 and _c7[0]["cut"][0] <= 1.1 and 1.75 <= _c7[0]["cut"][1] <= 2.1, f"both bursts of a two-part filler are cut, the cut stopping before the next word: {_c7}")

# align_fillers: a burst of sound just before a word the recogniser started early is cut; a far-off alignment is not trusted
_lv4 = _vl.Levels({"db": _tl([(0.5, -60.0), (0.3, -20.0), (0.2, -60.0), (0.3, -22.0), (0.1, -62.0), (0.5, -18.0), (0.5, -60.0)]), "threshold_db": -40.0, "t0": 0.0, "step": _st})
_al8 = [{"word": "different", "start": 0.5, "end": 0.8, "filler": False, "ws": 0.5, "we": 0.8},
        {"word": "perspective", "start": 1.42, "end": 1.9, "filler": False, "ws": 1.0, "we": 1.9}]
_c8 = [c for c in _af.sound_cuts(_al8, _lv4, -20.0, 0.05, 0.04, 0.12, 3.0) if "before the word" in c["word"]]
expect(len(_c8) == 1 and 0.95 <= _c8[0]["cut"][0] <= 1.1 and _c8[0]["cut"][1] <= 1.4, f"a burst before a word that the alignment starts later is cut: {_c8}")
_al9 = [dict(_al8[0]), dict(_al8[1], start=4.0, end=4.5)]
expect(not [c for c in _af.sound_cuts(_al9, _lv4, -20.0, 0.05, 0.04, 0.12, 3.0) if "before the word" in c["word"]], "an alignment far from the recogniser's time is not trusted")

# align_fillers: a filler hidden inside a stretched word
_db = [-60.0] * 100 + [-20.0] * 9 + [-70.0] * 17 + [-22.0] * 28 + [-60.0] * 40   # word, quiet 0.28 s, then a 0.47 s burst; 2.0 s step 0.02
_lv2 = _vl.Levels({"db": _db, "threshold_db": -40.0, "t0": 0.0, "step": 0.0167})
_t0 = 100 * 0.0167
_al5 = [{"word": "and", "start": _t0 - 1.0, "end": _t0 - 0.8, "filler": False, "ws": _t0 - 1.0, "we": _t0 - 0.8},
        {"word": "we", "start": _t0, "end": _t0 + 1.2, "filler": False, "ws": _t0, "we": _t0 + 1.2},
        {"word": "when", "start": _t0 + 1.2, "end": _t0 + 1.5, "filler": False, "ws": _t0 + 1.2, "we": _t0 + 1.5}]
_c5 = _af.sound_cuts(_al5, _lv2, -24.0, 0.05, 0.04, 0.12, 3.0)
expect(any("stretched" in c["word"] and _t0 + 0.1 < c["cut"][0] < _t0 + 0.3 and c["cut"][1] > _t0 + 0.8 for c in _c5), f"a separate burst inside a stretched short word is cut: {_c5}")
_al6 = [dict(_al5[0]), dict(_al5[1], end=_t0 + 0.4, we=_t0 + 0.4), dict(_al5[2], start=_t0 + 0.4, ws=_t0 + 0.4)]
expect(not any("stretched" in c["word"] for c in _af.sound_cuts(_al6, _lv2, -24.0, 0.05, 0.04, 0.12, 3.0)), "a word of normal length is not searched")

if problems:
    print("FAIL")
    for p in problems:
        print(" -", p)
    sys.exit(1)
print("OK: video-editor script checks passed")
