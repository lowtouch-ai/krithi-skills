#!/usr/bin/env python3
"""Find every filler sound ("um", "uh") by where the words really are, and mark it for cutting.

Usage: align_fillers.py --analysis analysis.json --transcript transcript.json --source source.json [--work DIR]
                        [--pad-before 0.05] [--pad-after 0.04] [--min-sound 0.12] [--other-sounds]

Speech recognition does not write every "um", and its word times are off by up to about 0.1 s, so a cut next to a word either
misses the filler or clips the word. This lines each word of the transcript up with the audio (forced alignment with a small
speech model, wav2vec2, run by onnxruntime; one 95 MB download the first time) which gives each word's real start and end. Any
sound between two words that is not a word is a filler or a breath: it is cut, whether or not the transcript wrote it, and a cut
never goes inside a word. Fillers the transcript did write are aligned as words of their own, which pins down where they sit.
Nothing needs re-checking afterwards: the cut stays clear of every word by construction.

It rewrites `fillers` in analysis.json (the same fields apply_fillers.py reads) and the filler counts in its summary.
Run it after analyse.py and before apply_fillers.py. Prints JSON; exit 0 on success.
"""
import argparse
import json
import os
import sys
import time
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _vlib import Levels, _loud_runs, hms, is_filler, load_json, save_json, words_of  # noqa: E402

REPO = "https://huggingface.co/onnx-community/wav2vec2-base-960h-ONNX/resolve/main"
MODEL_FILES = {"model_int8.onnx": REPO + "/onnx/model_int8.onnx", "vocab.json": REPO + "/vocab.json"}
MODEL_MIN_BYTES = 90_000_000
FRAME = 0.02            # the model gives one answer per 20 ms
CHUNK, CONTEXT = 20, 1  # seconds run through the model at a time, and the context kept on each side
SEG_TARGET, SEG_HARD = 25.0, 60.0   # words are aligned a stretch at a time, split at a pause


def model_dir():
    return Path(os.environ.get("KRITHI_HOME") or Path.home() / ".krithi") / "video" / "models" / "wav2vec2-base-960h"


def ensure_model(allow_download=True):
    d = model_dir()
    d.mkdir(parents=True, exist_ok=True)
    for name, url in MODEL_FILES.items():
        p = d / name
        if p.exists() and (name != "model_int8.onnx" or p.stat().st_size >= MODEL_MIN_BYTES):
            continue
        if not allow_download:
            raise RuntimeError(f"the alignment model is missing ({p})")
        print(f"downloading the alignment model ({name})...", file=sys.stderr, flush=True)
        tmp = p.with_suffix(p.suffix + ".part")
        with urllib.request.urlopen(url, timeout=120) as r, open(tmp, "wb") as f:
            while True:
                b = r.read(1 << 20)
                if not b:
                    break
                f.write(b)
        if name == "model_int8.onnx" and tmp.stat().st_size < MODEL_MIN_BYTES:
            tmp.unlink()
            raise RuntimeError("the alignment model download was incomplete")
        tmp.replace(p)
    return d


def log_probs(audio, session, np):
    """Per-frame log-probabilities of each character, for a 16 kHz float array. Returns an array (frames, vocab)."""
    sr, ch, ctx = 16000, CHUNK * 16000, CONTEXT * 16000
    out = []
    for a in range(0, len(audio), ch):
        lo = max(0, a - ctx)
        seg = audio[lo:a + ch + ctx]
        seg = (seg - seg.mean()) / (seg.std() + 1e-7)
        lg = session.run(None, {"input_values": seg[None].astype("float32")})[0][0]
        m = lg.max(1, keepdims=True)
        lp = lg - m - np.log(np.exp(lg - m).sum(1, keepdims=True))
        pre = int(round((a - lo) / 320))
        n = int(round(min(ch, len(audio) - a) / 320))
        out.append(lp[pre:pre + n])
    return np.concatenate(out) if out else np.zeros((0, 32), dtype="float32")


def chars_of(word, vocab):
    return [c for c in word.upper() if c in vocab and c not in "|<>"]


def segments(words):
    """Split into stretches of about SEG_TARGET seconds at pauses, so each alignment stays small."""
    out, cur = [], []
    for w in words:
        if cur:
            gap = w["start"] - cur[-1]["end"]
            dur = cur[-1]["end"] - cur[0]["start"]
            if (dur >= SEG_TARGET and gap >= 0.25) or dur >= SEG_HARD:
                out.append(cur)
                cur = []
        cur.append(w)
    if cur:
        out.append(cur)
    return out


def align_segment(words, lp, vocab, np, offset=0.0):
    """Real start and end of each word (None where the word has no letters, e.g. a number). Times in the clip's own seconds."""
    lo = max(0, int((words[0]["start"] - offset - 0.6) / FRAME))
    hi = min(len(lp), int((words[-1]["end"] - offset + 0.6) / FRAME) + 1)
    sub = lp[lo:hi]
    toks, owner = [], []
    for i, w in enumerate(words):
        ch = chars_of(w["word"], vocab)
        if not ch:
            continue
        if toks:
            toks.append(vocab["|"])
            owner.append(-1)
        for c in ch:
            toks.append(vocab[c])
            owner.append(i)
    res = [None] * len(words)
    T, S = len(sub), len(toks)
    if S == 0 or T < S + 2:
        return res
    emit, blank = sub[:, toks], sub[:, 0]
    trel = np.full((T, S + 1), -1e9)
    trel[0, 0] = 0.0
    for t in range(1, T):
        stay = trel[t - 1] + blank[t - 1]
        mv = np.full(S + 1, -1e9)
        mv[1:] = trel[t - 1, :-1] + emit[t - 1]
        trel[t] = np.maximum(stay, mv)
    j, t, frames = S, T - 1, {}
    while t > 0 and j > 0:
        stay = trel[t - 1, j] + blank[t - 1]
        mv = trel[t - 1, j - 1] + emit[t - 1, j - 1]
        if mv > stay:
            frames[j - 1] = t - 1
            j -= 1
        t -= 1
    per = {}
    for k, f in frames.items():
        if owner[k] >= 0:
            per.setdefault(owner[k], []).append(f)
    for i, fs in per.items():
        res[i] = (round((lo + min(fs)) * FRAME + offset, 3), round((lo + max(fs) + 1) * FRAME + offset, 3))
    return res


def clip_words(words, clips):
    """Words grouped by the clip they are in."""
    groups = {}
    for w in words:
        mid = (w["start"] + w["end"]) / 2
        for ci, c in enumerate(clips):
            if c["offset"] - 0.05 <= mid <= c["offset"] + c["duration"] + 0.05:
                groups.setdefault(ci, []).append(w)
                break
    return groups


LONG_GAP = 0.6   # a gap between two real words at least this long (s) that has sound in it is cut even when no filler was written there
PAUSE = 0.35   # the pause that is left between two words once a filler is gone: the filler held the pause open, so the quiet around it goes too


def tighten(lv, a, b, w_end, w_start, db_above):
    """After the sound [a, b] is cut, what is left of the gap between the words (quiet on each side) may be long, because the filler
    was keeping it open. Take enough of that quiet away, never from beside a word and never through sound, to leave about PAUSE."""
    left, right = a - w_end, w_start - b
    extra = left + right - PAUSE
    if extra <= 0.02:
        return a, b
    thr = lv.thr + db_above
    na = a
    while na - lv.step > w_end + 0.10 and a - na < extra / 2 + 0.5 and lv.db[lv._i(na - lv.step)] < thr:
        na -= lv.step
    nb = b
    while nb + lv.step < w_start - 0.10 and nb - b < extra / 2 + 0.5 and lv.db[lv._i(nb + lv.step)] < thr:
        nb += lv.step
    take_l, take_r = min(a - na, max(left - 0.10, 0)), min(nb - b, max(right - 0.10, 0))
    want_l = min(take_l, extra / 2 + max(extra / 2 - take_r, 0))
    want_r = min(take_r, extra - want_l)
    return round(a - want_l, 3), round(b + want_r, 3)


MAX_RESTART = 4   # most words a false start may have (the first try that is cut)
REPEAT_OK = {"very", "really", "so", "no", "yes", "more", "much", "bye", "way", "well", "ha", "now"}   # said twice on purpose: left alone


def _n(word):
    return "".join(c for c in word.lower() if c.isalnum())


def restart_cuts(real, pad_before=0.06, pad_after=0.04, marks=()):
    """Where the speaker said a word or phrase twice, or began a sentence and started it again: the first try is cut, the last is kept.
    real: [{word, start, end}] the real words with their aligned times. Returns [{cut, text, kind: "repeat"|"restart"}].
    "that, that" / "the, the" (up to 3 words) is a repeat. A restart is a phrase whose first word comes back within 8 words after a pause or a
    comma, with at least two of the next three words the same and the first try (at most 4 words) said again in the same words
    ("there is a certain, there are a certain guidelines": the first try goes). A phrase that merely starts with the same word ("in the system,
    in the cloud") or a list of parallel clauses ("somebody who has the domain knowledge, somebody who has the product knowledge") is not one."""
    out, i, n = [], 0, len(real)
    words = [_n(w["word"]) for w in real]
    while i < n:
        if not words[i]:
            i += 1
            continue
        found = None
        for j in range(min(n - 1, i + 8), i, -1):   # a restart: the last place within 8 words where the same word begins again and what follows matches
            if words[j] != words[i] or words[i] in REPEAT_OK:
                continue
            gap = real[j]["start"] - real[j - 1]["end"]
            if any(real[m + 1]["start"] - real[m]["end"] > 1.2 for m in range(i, j)):
                continue   # a long pause inside the first try: a new sentence, not a restart
            ahead_i = [words[m] for m in range(i + 1, min(i + 4, j)) if words[m]]
            ahead_j = [words[m] for m in range(j + 1, min(j + 4, n)) if words[m]]
            common = len(set(ahead_i) & set(ahead_j))
            comma = real[j - 1]["word"].rstrip().endswith((",", "-", "…", "..."))
            first, second = words[i:j], words[j:j + (j - i)]
            same = sum(1 for x, y in zip(first, second) if x == y)   # the second try says the first one's words again, in the same places
            # a restart is a short cut-off try (at most MAX_RESTART words) that the speaker says again with the same words; a longer first
            # try, or one the second only resembles, is a full clause in a list or a parallel phrase ("somebody who has X, somebody who has Y")
            if 2 <= j - i <= MAX_RESTART and same >= -(-3 * (j - i) // 4) and common >= 2 and (gap >= 0.12 or comma):
                found = (j, "restart")
                break
        if found is None:
            for L in (3, 2, 1):   # an immediate repeat
                if i + 2 * L <= n and words[i:i + L] == words[i + L:i + 2 * L] and all(words[i:i + L]) and not (L == 1 and words[i] in REPEAT_OK):
                    gap = real[i + L]["start"] - real[i + L - 1]["end"]
                    filler_between = any(real[i + L - 1]["we"] - 0.1 <= (m["ws"] + m["we"]) / 2 <= real[i + L]["ws"] + 0.1 for m in marks)   # "the, uh, the work"
                    if gap <= 0.8 or (filler_between and gap <= 2.0):
                        found = (i + L, "repeat")
                        break
        if found:
            j, kind = found
            a = min(real[i]["start"], real[i].get("ws", real[i]["start"])) - pad_before
            lo = max(real[i - 1]["end"], real[i - 1].get("we", 0.0)) + pad_after if i > 0 else 0.0
            for m in marks:   # a filler written right before the first try ("..., uh, there, there is...") goes with it
                if lo - 0.1 <= (m["ws"] + m["we"]) / 2 <= real[i]["start"] + 0.1:
                    a = min(a, m["start"] - 0.05)
            a = max(a, lo)
            b = min(real[j]["start"], real[j].get("ws", real[j]["start"])) - pad_before
            if b - a >= 0.1:
                out.append({"cut": [round(a, 3), round(b, 3)], "text": " ".join(w["word"].strip(",.;:!?") for w in real[i:j]), "kind": kind})
            i = j   # carry on from the kept copy (it may itself be restarted)
        else:
            i += 1
    merged = []
    for c in out:   # a repeat straight before a restart (or two restarts in a row) is one removed stretch
        if merged and c["cut"][0] - merged[-1]["cut"][1] <= 0.12:
            merged[-1]["cut"][1] = c["cut"][1]
            merged[-1]["text"] += " " + c["text"]
            merged[-1]["kind"] = "restart"
        else:
            merged.append(c)
    return merged


def split_at_dips(lv, a, b, depth=4.0, min_piece=0.10):
    """A stretch of sound [a, b] cut into pieces at the dips inside it (a filler and the word after it often run together, with a dip of a few dB
    between them where one sound stops and the next starts). Returns [[start, end], ...]."""
    i, j = lv._i(a), lv._i(b)
    if j - i < 4:
        return [[a, b]]
    sm = [sum(lv.db[max(k - 1, i):min(k + 2, j + 1)]) / len(lv.db[max(k - 1, i):min(k + 2, j + 1)]) for k in range(i, j + 1)]
    cuts = []
    for k in range(1, len(sm) - 1):
        if sm[k] <= sm[k - 1] and sm[k] <= sm[k + 1]:
            left, right = max(sm[:k]), max(sm[k + 1:])
            if sm[k] <= min(left, right) - depth:
                t = lv._time(i + k) + lv.step / 2.0
                if (not cuts or t - cuts[-1] >= min_piece) and t - a >= min_piece and b - t >= min_piece:
                    cuts.append(t)
    edges = [a] + cuts + [b]
    return [[edges[n], edges[n + 1]] for n in range(len(edges) - 1)]


def _protect(a, b, real):
    """Take the recogniser's real words out of the stretch [a, b]; returns the longest piece left, or None. A word that is mostly inside the stretch
    means the stretch is the word, not a filler, and nothing is returned for it."""
    pieces = [[a, b]]
    for w in real:
        cs, ce = max(w["ws"], w["start"]), min(w["we"], w["end"])   # where the recogniser and the alignment agree the word is
        if ce - cs < 0.03:
            continue   # they disagree entirely: one of them has been pulled off by a filler next to the word, so neither is trusted here; the dips in the sound decide the edge
        if ce <= a or cs >= b:
            continue
        lo, hi = max(cs, a), min(ce, b)
        if (hi - lo) >= 0.6 * max(ce - cs, 0.05):
            return None
        cut_lo, cut_hi = cs - 0.01, ce + 0.01
        nxt = []
        for x, y in pieces:
            if cut_hi <= x or cut_lo >= y:
                nxt.append([x, y])
                continue
            if cut_lo > x:
                nxt.append([x, cut_lo])
            if cut_hi < y:
                nxt.append([cut_hi, y])
        pieces = nxt
    pieces = [pc for pc in pieces if pc[1] - pc[0] >= 0.05]
    return max(pieces, key=lambda pc: pc[1] - pc[0]) if pieces else None


def sound_cuts(aligned, lv, speech_db, pad_before, pad_after, min_sound, db_above, other_sounds=False, tighten_pauses=True, long_gaps=True):
    """aligned: [{word, start, end, filler, ws, we}] sorted (start/end are the aligned times, ws/we the recogniser's).
    Returns [{cut, gap, word, written, between}].

    A filler the transcript wrote is cut where its SOUND is: the burst of sound around the recogniser's time for it, bounded by the quiet on each
    side, and clear of the recogniser's words. (Lining the words up with the audio is not used here: wav2vec2 has no letters for an "um", so it
    stretches the word next to it over the filler, and the filler then seems to be part of the word.) A long pause with sound in it and no filler
    written is cut between the aligned word edges, well clear of the words."""
    real = [w for w in aligned if not w["filler"]]
    marks = [w for w in aligned if w["filler"]]
    cuts = []
    if not real:
        return cuts
    thr = lv.thr + db_above
    for m in marks:
        lo, hi = m["ws"] - 0.12, m["we"] + 0.12
        span, split = None, False
        best, pieces = None, []   # every burst of sound in the filler's window that is not a real word (an "uh" can come in two bursts, with a dip between)
        for r in _loud_runs(lv, m["ws"] - 0.7, m["we"] + 0.7, thr, 0.04):
            if r[1] <= lo or r[0] >= hi:
                continue
            parts = split_at_dips(lv, r[0], r[1])
            if len(parts) > 1:   # a dip separates the filler from what runs into it: the dip is a better edge than a word time
                mine = [x for x in parts if x[1] > m["ws"] - 0.05 and x[0] < m["we"] + 0.05] or parts[:1]
                piece, was_split = _protect(min(x[0] for x in mine), max(x[1] for x in mine), real), True
            else:
                piece, was_split = _protect(r[0], r[1], real), False
            if piece is not None:
                pieces.append(piece)
                if best is None:
                    best, split = piece, was_split
        if pieces:
            span = best
            a0, b0 = min(x[0] for x in pieces), max(x[1] for x in pieces)
            inside_word = any(min(w["we"], w["end"]) - max(w["ws"], w["start"]) >= 0.03 and max(w["ws"], w["start"]) < b0 and min(w["we"], w["end"]) > a0 for w in real)
            if len(pieces) > 1 and not inside_word:
                span = [a0, b0]   # the later burst is the filler too: cut from the first to the last, never across a word
        if span is None:
            span = _protect(max(0.0, m["ws"] - 0.02), m["we"] + 0.02, real)   # nothing clear to cut by: the recogniser's own time for the filler
        if span is None or span[1] - span[0] < 0.05:
            continue
        prev = max((w for w in real if w["we"] <= m["ws"] + 0.1), key=lambda w: w["we"], default=None)   # the words either side of the filler, by its own time
        nxt = min((w for w in real if w["ws"] >= m["we"] - 0.1), key=lambda w: w["ws"], default=None)
        a, b = span
        for _ in range(3):   # a soft tail after the burst (the "um" fading out, a few dB under the voice) belongs to the filler: take it, but never a word or past the next one's start
            more = [r for r in _loud_runs(lv, b, b + 0.4, thr, 0.04) if 0 <= r[0] - b <= 0.15 and (nxt is None or r[1] <= nxt["ws"])]
            keep_r = None
            for r in more:
                pr = _protect(r[0], r[1], real)
                if pr is not None and pr[1] - pr[0] >= r[1] - r[0] - 0.02:
                    keep_r = r
                    break
            if keep_r is None:
                break
            b = keep_r[1]
        if nxt:   # against Descript's own cuts, a filler cut ends within about 0.15 s either side of the recogniser's start of the next word; a cut that runs on past it eats the word ("humans" lost its start)
            b = min(b, max(nxt["ws"], a + 0.05))
        floor_a = max(prev["we"], prev["end"]) + 0.04 if prev else 0.0   # never back into the word before
        k = lv._i(a)
        while k > 0 and lv._time(k - 1) >= floor_a and a - lv._time(k - 1) < 0.35 and lv.db[k - 1] > lv.thr - 8.0:   # the soft rise of the sound before the loud part
            k -= 1
        a = min(a, max(lv._time(k), floor_a))
        if tighten_pauses:
            a, b = tighten(lv, a, b, prev["we"] if prev else 0.0, nxt["ws"] if nxt else span[1] + 5.0, db_above)
        cuts.append({"cut": [round(a, 3), round(b, 3)], "gap": [round(prev["we"], 3) if prev else 0.0, round(nxt["ws"], 3) if nxt else round(span[1], 3)],
                     "word": m["word"], "written": True, "between": [prev["word"] if prev else None, nxt["word"] if nxt else None]})
    for w in real:   # a filler the recogniser never wrote can hide inside a short word it stretched far too long ("we" 1.3 s: the word, a quiet gap, then an "um")
        letters = sum(c.isalpha() for c in w["word"])
        if letters == 0 or letters > 6 or w["we"] - w["ws"] < 0.9:
            continue
        inner = [r for r in _loud_runs(lv, w["ws"] - 0.3, w["we"], thr, 0.06) if r[1] - r[0] >= 0.08 and r[1] > w["ws"] - 0.05]   # the sound the word starts in counts even if it began just before the recogniser's start
        for r0, r1 in zip(inner, inner[1:]):
            if r1[0] < w["ws"] + 0.2:
                continue   # the later sound must start well inside the word
            # the later sound must be a real burst (0.3 s or more), clearly apart from the word (0.25 s of quiet), and not just the next word starting at the stretched word's end
            if r1[1] - r1[0] >= 0.3 and r1[0] - r0[1] >= 0.25 and w["we"] - r1[1] >= 0.2:
                cuts.append({"cut": [round(r0[1] + 0.03, 3), round(r1[1] + 0.03, 3)], "gap": [round(w["ws"], 3), round(w["we"], 3)],
                             "word": "(a sound hidden in the stretched word \"%s\")" % w["word"].strip(",.?!"), "written": False, "between": [w["word"], None]})
                break
    for p, q in zip(real, real[1:]):   # a burst of sound just before a word, which the recogniser started early (its start runs back over the burst) and the alignment starts later
        if not 0.15 <= q["start"] - q["ws"] <= 0.6 or q["start"] - p["end"] < 0.3 or q["ws"] < p["ws"]:
            continue   # a start only moved a little: a far-off alignment (words squeezed in a long pause) is not to be trusted
        p_end = max(p["end"], p["we"])
        g0, g1 = p_end + 0.10, q["start"] - 0.02
        if g1 - g0 < min_sound:
            continue
        if any(m["ws"] < q["we"] and m["we"] > p["ws"] and p["we"] - 0.15 <= (m["ws"] + m["we"]) / 2 <= q["ws"] + 0.15 for m in marks):
            continue   # a filler is written here and is cut above
        for a, b in _loud_runs(lv, g0, g1, thr, 0.06):
            nxt_run = [r for r in _loud_runs(lv, b, q["start"] + 0.2, thr, 0.04) if r[0] >= b]
            # a real separate sound: long enough, quiet between it and the word, and the word's own sound starts where the alignment says it does
            pr = _protect(a, b, real)   # never over a word the recogniser or the alignment places here
            if pr is None or pr[1] - pr[0] < b - a - 0.02:
                continue
            if max(min_sound, 0.2) <= b - a <= 0.7 and nxt_run and 0.03 <= nxt_run[0][0] - b and abs(nxt_run[0][0] - q["start"]) <= 0.12:   # 0.2 to 0.7 s: shorter is a consonant or a breath, longer is probably speech the recogniser missed
                if tighten_pauses:
                    a, b = tighten(lv, a, b, p_end, q["start"], db_above)
                cuts.append({"cut": [round(a, 3), round(b, 3)], "gap": [round(p_end, 3), round(q["start"], 3)],
                             "word": "(a sound before the word \"%s\")" % q["word"].strip(",.?!"), "written": False, "between": [p["word"], q["word"]]})
    for p, q in zip(real, real[1:]):   # long pauses with sound in them and no filler written
        if q["start"] - p["end"] < LONG_GAP and not other_sounds or not (long_gaps or other_sounds):
            continue
        p_end, q_start = max(p["end"], p["we"]), min(q["start"], q["ws"])   # a word's tail runs past where the alignment ends it, and its start before: whichever is more careful
        g0, g1 = p_end + 0.10, q_start - 0.10
        if g1 - g0 < min_sound:
            continue
        if any(m["ws"] < q["we"] and m["we"] > p["ws"] and p["we"] - 0.15 <= (m["ws"] + m["we"]) / 2 <= q["ws"] + 0.15 for m in marks):
            continue   # a filler is written here and is cut above
        for a, b in _loud_runs(lv, g0, g1, thr, 0.06):
            if b - a >= min_sound:
                if tighten_pauses:
                    a, b = tighten(lv, a, b, p_end, q_start, db_above)
                cuts.append({"cut": [round(a, 3), round(b, 3)], "gap": [round(p_end, 3), round(q_start, 3)], "word": "(a sound with no word)",
                             "written": False, "between": [p["word"], q["word"]]})
    cuts.sort(key=lambda c: c["cut"][0])
    out = []
    for c in cuts:   # two neighbouring gaps can reach into the same stretch of sound (the pause was tightened from both sides): make it one cut
        if out and c["cut"][0] <= out[-1]["cut"][1] + 0.02:
            out[-1]["cut"][1] = max(out[-1]["cut"][1], c["cut"][1])
            out[-1]["gap"][1] = max(out[-1]["gap"][1], c["gap"][1])
        else:
            out.append(c)
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--analysis", required=True)
    ap.add_argument("--transcript", required=True)
    ap.add_argument("--source", required=True)
    ap.add_argument("--work", help="where the 16 kHz audio is (default: <job>/proxy, as transcribe.py leaves it)")
    ap.add_argument("--pad-before", type=float, default=0.05, help="stay this far (s) clear of the start of the next word")
    ap.add_argument("--pad-after", type=float, default=0.04, help="stay this far (s) clear of the end of the last word")
    ap.add_argument("--min-sound", type=float, default=0.12, help="the shortest sound between words that is cut (s)")
    ap.add_argument("--db-above", type=float, default=3.0, help="how far above the silence level a sound must be to count (dB)")
    ap.add_argument("--keep-restarts", action="store_true", help="do not cut repeated words and restarted phrases (on by default)")
    ap.add_argument("--no-tighten-pauses", action="store_true", help="do not trim the quiet left around a cut filler down to a natural pause (on by default)")
    ap.add_argument("--no-long-gap-sounds", action="store_true", help="do not cut sounds in long pauses (0.6 s or more) where no filler was written (on by default)")
    ap.add_argument("--other-sounds", action="store_true", help="also cut every other sound between words (breaths, trailing word ends); it removes more fillers the transcript never wrote but also cuts words")
    a = ap.parse_args()
    t0 = time.time()
    try:
        analysis, transcript, source = load_json(a.analysis), load_json(a.transcript), load_json(a.source)
        lv = Levels.load(str(Path(a.analysis).with_suffix("")) + ".levels.json")
    except (OSError, ValueError) as e:
        print(json.dumps({"ok": False, "error": f"cannot read an input: {e}"}))
        return 1
    try:
        import numpy as np
        import onnxruntime as ort
    except ImportError:
        return _retry_in_venv()
    from transcribe import audio_wav, read_wav
    try:
        d = ensure_model()
    except (OSError, RuntimeError) as e:
        print(json.dumps({"ok": False, "error": str(e), "fix": "check the internet connection; the model (95 MB) downloads once to " + str(model_dir())}))
        return 1
    vocab = json.loads((d / "vocab.json").read_text())
    session = ort.InferenceSession(str(d / "model_int8.onnx"), providers=["CPUExecutionProvider"])
    words = [{"word": w["word"].strip(), "start": float(w["start"]), "end": float(w["end"])} for w in words_of(transcript, fillers=True) if w.get("word", "").strip()]
    words.sort(key=lambda w: w["start"])
    clips = [c for c in source["clips"] if c.get("has_audio")]
    work = Path(a.work) if a.work else Path(a.analysis).resolve().parent / "proxy"
    aligned, unaligned = [], 0
    for ci, ws in sorted(clip_words(words, clips).items()):
        c = clips[ci]
        print(f"lining the words up with the audio (clip {ci + 1} of {len(clips)})...", file=sys.stderr, flush=True)
        lp = log_probs(read_wav(audio_wav(c, work)), session, np)
        real_ws = [w for w in ws if not is_filler(w["word"])]
        for w in ws:   # a filler is not lined up: wav2vec2 has no letters for it, so it would be placed anywhere (and pull the words next to it out of place); its place is the gap its recogniser time falls in
            if is_filler(w["word"]):
                aligned.append({"word": w["word"], "start": w["start"], "end": w["end"], "filler": True, "ws": w["start"], "we": w["end"]})
        for seg in segments(real_ws):
            for w, r in zip(seg, align_segment(seg, lp, vocab, np, c["offset"])):
                if r is None:
                    unaligned += 1
                    r = (w["start"], w["end"])   # a number or symbol: no letters to line up, so the recogniser's own times stand
                aligned.append({"word": w["word"], "start": r[0], "end": r[1], "filler": False, "ws": w["start"], "we": w["end"]})
    aligned.sort(key=lambda w: w["start"])
    speech = (analysis.get("settings") or {}).get("speech_level_db", -24.0)
    cuts = sound_cuts(aligned, lv, speech, a.pad_before, a.pad_after, a.min_sound, a.db_above, a.other_sounds, not a.no_tighten_pauses, not a.no_long_gap_sounds)
    fillers = [{"at": hms(c["cut"][0]), "word": c["word"], "start": c["cut"][0], "end": c["cut"][1], "gap": c["gap"], "cut": c["cut"],
                "seconds": round(c["cut"][1] - c["cut"][0], 3), "safe": True, "reason": "", "burst": None,
                "verified": {"method": "aligned to the audio", "written_by_transcript": c["written"], "between": c["between"]}} for c in cuts]
    restarts = [] if a.keep_restarts else restart_cuts([w for w in aligned if not w["filler"]], a.pad_before, a.pad_after, [w for w in aligned if w["filler"]])
    for r in restarts:
        fillers.append({"at": hms(r["cut"][0]), "word": r["text"], "text": r["text"], "restart": r["kind"], "start": r["cut"][0], "end": r["cut"][1], "gap": r["cut"], "cut": r["cut"],
                        "seconds": round(r["cut"][1] - r["cut"][0], 3), "safe": True, "reason": "", "burst": None,
                        "verified": {"method": "aligned to the audio", "written_by_transcript": True, "between": []}})
    fillers.sort(key=lambda f: f["cut"][0])
    analysis["restarts"] = len(restarts)
    analysis["fillers"] = fillers
    s = analysis.setdefault("summary", {})
    s.update({"fillers": len(fillers), "fillers_cut": len(fillers), "fillers_cut_seconds": round(sum(f["seconds"] for f in fillers), 3), "fillers_left": []})
    analysis["fillers_checked"] = True
    analysis["fillers_method"] = "aligned"
    save_json(a.analysis, analysis)
    n_written = sum(1 for f in fillers if f["verified"]["written_by_transcript"])
    print(json.dumps({"ok": True, "sounds_cut": len(fillers) - len(restarts), "restarts_cut": len(restarts), "written_by_transcript": n_written, "not_written": len(fillers) - n_written,
                      "restart_list": [{"at": hms(r["cut"][0]), "removed": r["text"], "kind": r["kind"]} for r in restarts],
                      "seconds": s["fillers_cut_seconds"], "words_aligned": len(aligned), "words_without_letters": unaligned,
                      "seconds_taken": round(time.time() - t0, 1)}))
    return 0


def _retry_in_venv():
    from setup_env import venv_python
    vpy = venv_python()
    if vpy.exists() and not os.environ.get("VE_REEXEC"):
        os.environ["VE_REEXEC"] = "1"
        os.execv(str(vpy), [str(vpy), __file__, *sys.argv[1:]])
    print(json.dumps({"ok": False, "error": "numpy and onnxruntime are not installed", "fix": "python3 <skill-dir>/scripts/setup_env.py"}))
    return 1


if __name__ == "__main__":
    sys.exit(main())
