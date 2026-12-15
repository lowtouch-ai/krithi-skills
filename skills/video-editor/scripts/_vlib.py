"""Shared helpers for the video-editor scripts. Python 3.8+, standard library only.

Time is always seconds (float) on the SOURCE timeline unless a name says "out" (final video).
"""
import json
import re
import signal
from pathlib import Path

TOL = 0.05  # seconds of slack when comparing boundaries

try:  # piping a script into head or less should end quietly, not print a BrokenPipeError
    signal.signal(signal.SIGPIPE, signal.SIG_DFL)
except (AttributeError, ValueError, OSError):
    pass


def load_json(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def save_json(path, data):
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(p.suffix + ".tmp")
    tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    tmp.replace(p)


def hms(t, ms=False):
    """Format seconds as hh:mm:ss (or hh:mm:ss,mmm for SRT when ms=True)."""
    t = max(0.0, float(t))
    total_ms = int(round(t * 1000))
    h, rem = divmod(total_ms, 3600000)
    m, rem = divmod(rem, 60000)
    s, milli = divmod(rem, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{milli:03d}" if ms else f"{h:02d}:{m:02d}:{s:02d}"


def fmt_clock(t, long_video=False):
    """mm:ss (or h:mm:ss for long videos), rounded DOWN to the second, so a chapter never starts after its topic."""
    t = int(max(0.0, float(t)) + 1e-6)
    h, rem = divmod(t, 3600)
    m, s = divmod(rem, 60)
    return f"{h}:{m:02d}:{s:02d}" if (long_video or h) else f"{m:02d}:{s:02d}"


def parse_time(v):
    """Accept seconds (number or numeric string), mm:ss or hh:mm:ss."""
    if isinstance(v, (int, float)):
        return float(v)
    s = str(v).strip()
    if re.fullmatch(r"\d+(\.\d+)?", s):
        return float(s)
    parts = s.split(":")
    if len(parts) in (2, 3) and all(re.fullmatch(r"\d+(\.\d+)?", p) for p in parts):
        secs = 0.0
        for p in parts:
            secs = secs * 60 + float(p)
        return secs
    raise ValueError(f"cannot read time {v!r}")


def kept_before(keep, t):
    """Output-timeline position for source time t, given sorted non-overlapping keep ranges.

    A time inside a cut maps to the output position where that cut was removed.
    """
    out = 0.0
    for k in keep:
        if t >= k["end"]:
            out += k["end"] - k["start"]
        elif t > k["start"]:
            return out + (t - k["start"])
        else:
            break
    return out


def in_keep(keep, t):
    return any(k["start"] - 1e-9 <= t <= k["end"] + 1e-9 for k in keep)


def output_duration(keep):
    return sum(k["end"] - k["start"] for k in keep)


FILLER_RE = re.compile(r"^(?:um+|uh+|uhm+|umm+|er+|erm+|hmm+|mm+)$", re.I)  # "um", "uh", "er", "hmm": sounds, not words ("ah" and "oh" can be real words)


def is_filler(text):
    return bool(FILLER_RE.match(re.sub(r"[^A-Za-z]", "", str(text))))


def words_of(transcript, fillers=False):
    """Flat list of {word,start,end,speaker?} from transcript.json (segments[].words[]).

    Filler sounds ("um", "uh") are left out unless `fillers` is true: captions, sentences, clip choices and the checks on a cut
    all work on the words a viewer reads. Only the analysis (which cuts the fillers) asks for them."""
    out = []
    for seg in transcript.get("segments", []):
        for w in seg.get("words", []) or []:
            if "start" in w and "end" in w:
                if not fillers and is_filler(w.get("word", "")):
                    continue
                item = {"word": str(w.get("word", "")).strip(), "start": float(w["start"]), "end": float(w["end"])}
                spk = w.get("speaker") or seg.get("speaker")
                if spk:
                    item["speaker"] = spk
                out.append(item)
    return out


def fillers_of(transcript):
    """The filler sounds in a transcript: [{word, start, end}] in time order."""
    out = [w for w in words_of(transcript, fillers=True) if is_filler(w["word"])]
    return sorted(out, key=lambda w: w["start"])


def ok(**kw):
    return {"ok": True, **kw}


def fail(error, **kw):
    return {"ok": False, "error": error, **kw}


# ---- copy checks for generated text (titles, captions, chapter titles); see references/copy-style.md ----
BANNED_PHRASES = [
    "unlock", "supercharge", "elevate", "empower", "game-changer", "game changer", "revolutionary", "seamless",
    "robust", "cutting-edge", "dive deep", "deep dive", "delve", "leverage", "harness", "in today's",
    "excited to announce", "not just", "not only", "testament to", "tapestry",
]


def copy_problems(text):
    """Return a list of copy-style problems in a title or caption (empty list = clean)."""
    problems = []
    if "\u2014" in text:
        problems.append("contains an em dash; use a comma, period or parentheses")
    low = text.lower()
    for ph in BANNED_PHRASES:
        if re.search(r"(?<![a-z])" + re.escape(ph), low):
            problems.append(f"uses '{ph}' (banned hype or template phrase)")
    return problems


def merge_fragments(words):
    """Join tokens that Whisper split from the word before them: '-based', '.ai', "'s". Keeps times consistent."""
    out = []
    for w in words:
        t = w["word"]
        glue = bool(out) and (t.startswith("-") and len(t) > 1 and t[1].isalpha()
                              or t.startswith(".") and len(t) > 1 and t[1].isalpha()
                              or t.startswith("'") and len(t) > 1)
        if glue and w["start"] - out[-1]["end"] < 0.5:
            out[-1] = {**out[-1], "word": out[-1]["word"] + t, "end": w["end"]}
        else:
            out.append(dict(w))
    return out


class Levels:
    """Fine-grained audio levels saved next to analysis.json, used to put cuts on real silence.

    Windows carry their real times (ffmpeg's window length is not a round number): either `t0` and `step`
    for evenly spaced windows, or an explicit `t` list.
    """

    def __init__(self, data):
        self.db = data["db"]
        self.thr = float(data["threshold_db"])  # below this a window counts as quiet
        if "t" in data:
            self.t = data["t"]
            diffs = sorted(b - a for a, b in zip(self.t, self.t[1:])) or [0.02]
            self.step = diffs[len(diffs) // 2]
        else:
            self.step = float(data["step"])
            self.t = None
            self.t0 = float(data.get("t0", 0.0))
        self.need = max(3, int(0.1 / self.step + 0.999))  # windows that make up a 100 ms quiet run

    @classmethod
    def load(cls, path):
        try:
            return cls(load_json(path))
        except (OSError, ValueError, KeyError):
            return None

    def _time(self, i):
        return self.t[i] if self.t is not None else self.t0 + i * self.step

    def _i(self, t):
        if self.t is not None:
            import bisect
            i = bisect.bisect_right(self.t, t) - 1
        else:
            i = int((t - self.t0) / self.step)
        return min(max(i, 0), len(self.db) - 1)

    def loud(self, t):
        return self.db[self._i(t)] >= self.thr

    def quiet_run(self, i):
        n = self.need
        return i >= 0 and i + n <= len(self.db) and all(v < self.thr for v in self.db[i:i + n])

    def next_quiet(self, t, limit):
        """Start time of the first 100 ms run of quiet windows at or after t (and before limit), or None."""
        i, end = self._i(t), self._i(limit)
        while i <= end:
            if self.quiet_run(i):
                return self._time(i)
            i += 1
        return None

    def prev_quiet(self, t, limit):
        """End time of the last 100 ms run of quiet windows ending at or before t (and after limit), or None."""
        i, lo = self._i(t), self._i(limit)
        while i >= lo:
            if self.quiet_run(i - self.need + 1):
                return self._time(i) + self.step
            i -= 1
        return None

    def onset_near(self, t, radius=0.3):
        """Time the sound really starts after a pause, nearest to `t` (within `radius`), or None.

        A word that follows a quiet stretch starts at the first loud window after it. Whisper's word start can be a
        fraction of a second off, so a keyword card uses this to land on the sound; words that run on from the
        previous one have no onset and return None."""
        i, lo, hi = self._i(t), self._i(t - radius), self._i(t + radius)
        best = None
        for j in range(max(lo, self.need), hi + 1):
            if self.db[j] >= self.thr and self.quiet_run(j - self.need):
                ti = self._time(j)
                if best is None or abs(ti - t) < abs(best - t):
                    best = ti
        return best

    def dip(self, t0, t1):
        """(time, dB) of the quietest window between t0 and t1: where speech dips between two sounds, so a cut there clips neither."""
        i, j = self._i(t0), self._i(t1)
        if j < i:
            i, j = j, i
        k = min(range(i, j + 1), key=lambda n: self.db[n])
        return self._time(k) + self.step / 2.0, self.db[k]

    def mean_db(self, t0, t1):
        i, j = self._i(t0), max(self._i(t1), self._i(t0))
        seg = self.db[i:j + 1]
        return sum(seg) / len(seg) if seg else -120.0

    def longest_quiet_run(self, g0, g1, min_len=0.2):
        """(start, end) of the longest unbroken quiet stretch inside [g0, g1], or None. A loud burst in the middle
        of a gap (a missed word, a breath) splits it, and only the longest quiet part is returned."""
        i, end = self._i(g0), self._i(g1)
        best, run_start = None, None
        for j in range(i, end + 1):
            q = self.db[j] < self.thr
            if q and run_start is None:
                run_start = j
            if (not q or j == end) and run_start is not None:
                last = j if q else j - 1
                a_, b_ = self._time(run_start), self._time(last) + self.step
                if b_ - a_ >= min_len and (best is None or b_ - a_ > best[1] - best[0]):
                    best = (a_, b_)
                run_start = None
        return best


def _core(word):
    """Lower-case word without punctuation at its ends, for matching."""
    return re.sub(r"^[^\w]+|[^\w]+$", "", word.lower())


def apply_corrections(words, corrections):
    """Replace known mishearings in a word list: {"chat bots": "chatbots", "lotage": "lowtouch"}.

    Matches whole words (any case, ignoring punctuation at the ends), longest phrase first. Punctuation around the matched
    words is kept. Times stay with the words; when the replacement has a different number of words they are spread
    evenly over the original span. Returns (new_words, log) where log lists every change.
    """
    pats = sorted(((p.lower().split(), r.split()) for p, r in corrections.items() if p.strip()), key=lambda x: -len(x[0]))
    out, log, i = [], [], 0
    while i < len(words):
        hit = None
        for ptoks, rtoks in pats:
            n = len(ptoks)
            if i + n <= len(words) and [_core(w["word"]) for w in words[i:i + n]] == [_core(t) for t in ptoks]:
                hit = (n, rtoks)
                break
        if not hit:
            out.append(dict(words[i]))
            i += 1
            continue
        n, rtoks = hit
        span = words[i:i + n]
        lead = re.match(r"^[^\w]*", span[0]["word"]).group(0)
        trail = re.search(r"[^\w]*$", span[-1]["word"]).group(0)
        new = []
        for k, t in enumerate(rtoks):
            if len(rtoks) == n:
                base = span[k]
            else:
                a, b = span[0]["start"], span[-1]["end"]
                step = (b - a) / len(rtoks)
                base = {**span[0], "start": round(a + k * step, 3), "end": round(a + (k + 1) * step, 3)}
            new.append({**base, "word": (lead if k == 0 else "") + t + (trail if k == len(rtoks) - 1 else "")})
        log.append({"at": round(span[0]["start"], 2), "from": " ".join(w["word"] for w in span), "to": " ".join(w["word"] for w in new)})
        out.extend(new)
        i += n
    return out, log


def _loud_runs(fine, g0, g1, thr, merge=0.10):
    """Stretches of sound (windows at or above `thr` dB) between g0 and g1, as [start, end]; gaps under `merge` seconds are bridged."""
    i, j = fine._i(g0), fine._i(g1)
    out = []
    for k in range(i, j + 1):
        t0, t1 = fine._time(k), fine._time(k) + fine.step
        if t1 <= g0 + 1e-6 or t0 >= g1 - 1e-6:
            continue  # a window that only touches the gap (the index lookup can land one early)
        t0, t1 = max(t0, g0), min(t1, g1)
        if fine.db[k] >= thr:
            if out and t0 - out[-1][1] <= merge:
                out[-1][1] = t1
            else:
                out.append([t0, t1])
    return out


def filler_cuts(transcript, fine, speech_db, min_len=0.15, max_len=1.2, edge=0.08, pad=0.03, dip_depth=6.0):
    """Where to cut each filler sound ("um", "uh") out: [{at, word, cut:[a, b], seconds, level_db, safe, reason}].

    Whisper knows THAT a filler was said between two words but its time for the filler can be off by a fraction of a second, so the
    token's own time is not trusted. The filler is found in the audio: between the end of the word before and the start of the word
    after, the burst of sound (as loud as speech, within 14 dB of it) that no word accounts for. That burst is cut, with a little
    quiet on either side (or at a clear dip of the voice where it runs on into a word), and the 15 ms fade at the join hides the cut. A filler is left alone (`safe` false, with the reason) when:
    there is no such burst (asking Whisper to keep fillers makes it invent some in pauses), the burst runs on into both neighbouring
    words with no quiet between (nothing to cut at), it is too short or too long to be a filler (a longer one may be a word the
    transcript missed), or it is only the first moments of the next word."""
    import bisect
    lex = sorted(words_of(transcript), key=lambda w: w["start"])
    starts = [w["start"] for w in lex]
    thr = None if speech_db is None else speech_db - 14.0
    out, used = [], set()
    for f in fillers_of(transcript):
        i = bisect.bisect_right(starts, f["start"])
        prev = lex[i - 1] if i else None
        nxt = lex[i] if i < len(lex) else None
        g0 = prev["end"] if prev else max(0.0, f["start"] - 1.0)
        g1 = nxt["start"] if nxt else f["end"] + 1.0
        item = {"at": hms(f["start"]), "word": f["word"], "start": round(f["start"], 3), "end": round(f["end"], 3),
                "cut": None, "seconds": 0.0, "level_db": None, "safe": False, "reason": ""}
        out.append(item)
        if fine is None or thr is None:
            item["reason"] = "no audio levels to check it against"
            continue
        item["gap"] = [round(g0, 3), round(g1, 3)]
        if g1 - g0 < min_len:
            item["reason"] = "no room between the neighbouring words"
            continue
        runs = []
        for a, b in _loud_runs(fine, g0, g1, thr):
            touches_end = nxt is not None and b >= g1 - edge
            if touches_end and b - a < 0.30 and a > g0 + edge:
                continue  # the first moments of the next word, which the transcript starts late
            if b - a >= min_len:
                runs.append((a, b))
        if not runs:
            item["reason"] = "no sound between the words that is as loud as speech: a filler that was not really said (a breath, or noise)"
            continue
        if len(runs) > 1:  # several bursts: the one nearest where the transcript puts the filler
            mid = (f["start"] + f["end"]) / 2
            runs.sort(key=lambda r: abs((r[0] + r[1]) / 2 - mid))
        a, b = runs[0]
        item["burst"] = [round(a, 3), round(b, 3)]
        if not min_len <= b - a <= max_len:
            item["reason"] = "the sound is %.2f s, not the length of a filler%s" % (b - a, " (a longer one may be a word the transcript missed)" if b - a > max_len else "")
            continue
        lv = sorted(fine.db[fine._i(a):fine._i(b) + 1])
        mid = lv[len(lv) // 2] if lv else thr
        # Each end of the cut must fall in quiet or at a clear dip of the voice. A word's tail often runs straight into a filler, and its
        # end time in the transcript is early: cutting there would slice the word, so a filler with no dip before or after it is left in.
        if prev is not None and a <= g0 + edge:
            ta, da = fine.dip(g0 + 0.04, min(a + 0.35, b - min_len))
            ca = ta if da <= mid - dip_depth else None
        else:
            ca = max(g0, a - pad)
        if nxt is not None and b >= g1 - edge:
            tb, db_ = fine.dip(max(b - 0.35, a + min_len), g1 - 0.02)
            cb = tb if db_ <= mid - dip_depth else None
        else:
            cb = min(g1, b + pad)
        if ca is None or cb is None or cb - ca < min_len:
            item["reason"] = "the voice runs straight on into the word %s it, with no dip or quiet to cut at (cutting there would slice the word)" % ("before" if ca is None else "after")
            continue
        key = (round(a, 2), round(b, 2))
        if key in used:
            item["reason"] = "the same sound as the filler before it"
            continue
        used.add(key)
        item.update({"cut": [round(ca, 3), round(cb, 3)], "seconds": round(cb - ca, 3), "level_db": round(fine.mean_db(a, b), 1), "safe": True})
    return out


def subtract_ranges(keep, cuts, min_piece=0.1):
    """Kept ranges [{start, end}] minus the cut ranges [(a, b)]; pieces shorter than `min_piece` are dropped."""
    out = []
    for k in keep:
        pos = k["start"]
        for c0, c1 in sorted(cuts):
            if c1 <= pos or c0 >= k["end"]:
                continue
            if c0 - pos >= min_piece:
                out.append({"start": pos, "end": c0})
            pos = max(pos, c1)
        if k["end"] - pos >= min_piece:
            out.append({"start": pos, "end": k["end"]})
    return out


def clip_keep(clip, analysis):
    """Kept ranges of a clip: its span minus the dead-air pauses and the filler sounds inside it (source seconds).
    Fillers are cut unless the clip says "remove_fillers": false."""
    s, e = clip["start"], clip["end"]
    cuts = []
    if clip.get("trim_pauses", True) and analysis:
        for c in analysis.get("candidates", []):
            if c.get("keep_suggested") or c.get("kind") in ("lead_in", "tail_out"):
                continue
            c0, c1 = c["cut"]
            if c1 > s and c0 < e:
                cuts.append((max(c0, s), min(c1, e)))
    if clip.get("remove_fillers", True) and analysis:
        for f in analysis.get("fillers", []):
            if f.get("safe") and f.get("cut"):
                c0, c1 = f["cut"]
                if c0 >= s and c1 <= e:
                    cuts.append((c0, c1))
    keep, pos = [], s
    for c0, c1 in sorted(cuts):
        if c0 - pos >= 0.1:
            keep.append({"start": pos, "end": c0})
        pos = max(pos, c1)
    if e - pos >= 0.1:
        keep.append({"start": pos, "end": e})
    return keep


def unreliable_spans(words, min_run=3, tiny=0.05, low_p=0.4, low_run=6, before=1, after=1):
    """Index ranges (first, last) of words whose timing or confidence says Whisper lost the thread.

    1. A run of at least `min_run` words with almost no duration (start close to end): the timing collapsed, which is
       how Whisper's invented phrases show up (17 words squeezed into one instant).
    2. A run of at least `low_run` words that are all low confidence (probability under `low_p`).
    Each range is widened by `before` words and `after` words (timing errors usually start a few words before the
    collapse, so a repair widens further back). Returns merged, sorted ranges.
    """
    n, found = len(words), []
    i = 0
    while i < n:
        j = i
        while j < n and words[j]["end"] - words[j]["start"] < tiny:
            j += 1
        if j - i >= min_run:
            found.append((i, j - 1))
        i = max(j, i + 1)
    i = 0
    while i < n:
        j = i
        while j < n and words[j].get("probability") is not None and words[j]["probability"] < low_p:
            j += 1
        if j - i >= low_run:
            found.append((i, j - 1))
        i = max(j, i + 1)
    found.sort()
    merged = []
    for a, b in found:
        a, b = max(0, a - before), min(n - 1, b + after)
        if merged and a <= merged[-1][1] + 1:
            merged[-1] = (merged[-1][0], max(merged[-1][1], b))
        else:
            merged.append((a, b))
    return merged



# ---------------------------------------------------------------- word timing against the sound

def sound_threshold(db, step, words, offset=0.0, margin=15.0):
    """dB level above which a frame counts as sound: the loudness of speech (the 70th percentile of frames that carry
    words) minus `margin`. db is a list of frame levels `step` seconds apart, starting at `offset`."""
    vals = []
    for w in words:
        i0, i1 = int((w["start"] - offset) / step), int((w["end"] - offset) / step) + 1
        vals.extend(db[max(0, i0):min(len(db), i1)])
    if not vals:
        return -40.0
    vals.sort()
    return vals[int(0.7 * (len(vals) - 1))] - margin


def missing_speech_spans(words, db, step, thr, offset=0.0, min_gap=0.9, min_sound=1.0, min_frac=0.30):
    """Stretches between words (and before the first, after the last) that sound like speech but have no words.

    Whisper sometimes skips speech in a long file. A gap of at least `min_gap` s in which at least `min_sound` s, and at
    least `min_frac` of the gap, is above `thr` is reported as (start, end) in the words' time base."""
    dur = len(db) * step + offset
    edges = [(offset, words[0]["start"] if words else dur)]
    edges += [(a["end"], b["start"]) for a, b in zip(words, words[1:])]
    if words:
        edges.append((words[-1]["end"], dur))
    out = []
    for g0, g1 in edges:
        if g1 - g0 < min_gap:
            continue
        i0, i1 = max(0, int((g0 - offset) / step)), min(len(db), int((g1 - offset) / step))
        if i1 <= i0:
            continue
        loud = sum(1 for v in db[i0:i1] if v > thr)
        if loud * step >= min_sound and loud / (i1 - i0) >= min_frac:
            out.append((round(g0, 3), round(g1, 3)))
    return out


def snap_to_sound(words, db, step, thr, offset=0.0, reach=0.4):
    """Pull each word's start and end onto the sound it was really spoken in. Returns (new_words, changed).

    Whisper's word times can sit well inside the silence before a word (a highlight that comes early) or after the sound
    has started (late), and can stretch a word across the pause around it. A word's start moves to the first frame of
    sound when its first stretch is silent, and, when there is a gap before it in the transcript, back to where the sound
    began; its end moves back to where the sound stopped when its last stretch is silent."""
    n = len(db)
    at = lambda t: min(max(int((t - offset) / step), 0), n - 1)
    loud = lambda t: db[at(t)] > thr
    out, changed = [], 0
    for k, w in enumerate(words):
        s_, e_ = w["start"], w["end"]
        prev_end = words[k - 1]["end"] if k else offset
        # start: silent at the start -> the first loud frame inside the word
        if not loud(s_):
            t = s_
            while t < e_ - step and not loud(t):
                t += step
            if loud(t) and t > s_ + step:
                s_ = t
        elif s_ - prev_end >= 0.15:  # sound already running at the start, with a gap before: find where it began
            t = s_
            while t > max(prev_end, s_ - reach) and loud(t - step):
                t -= step
            if s_ - t >= step * 2:
                s_ = t
        # end: silent at the end -> back to the last loud frame
        if e_ - s_ > 2 * step and not loud(e_ - step):
            t = e_
            while t > s_ + step and not loud(t - step):
                t -= step
            if loud(t - step) and e_ - t > step:
                e_ = t + 0.02
        if e_ - s_ < 0.04:
            e_ = s_ + 0.04
        if abs(s_ - w["start"]) > 1e-6 or abs(e_ - w["end"]) > 1e-6:
            changed += 1
        out.append({**w, "start": round(s_, 3), "end": round(e_, 3)})
    return out, changed
