#!/usr/bin/env python3
"""Check a promo script before it goes to the voice: how long it will run, and what a voice may stumble on.

Usage: promo_script.py SCRIPT.txt [--seconds 45] [--out voice.txt]

SCRIPT.txt is what is spoken, as plain sentences. Lines that start with # or are inside [square brackets] are notes
and are left out. The estimate uses about 2.5 spoken words a second (measured on the team's promo: 131 words, 52 s); a
real voice varies by 15% or so, so the real length is known only once the voice file exists. --out writes the cleaned text,
one sentence a line, ready to paste into the voice tool. Prints JSON.
"""
import argparse
import json
import re
import sys
from pathlib import Path

WORDS_PER_SECOND = 2.5
MAX_SENTENCE_WORDS = 20
TOLERANCE = 0.15


def clean(text):
    keep = []
    for line in text.splitlines():
        line = re.sub(r"\[[^\]]*\]", "", line).strip()
        if line and not line.startswith("#"):
            keep.append(line)
    return " ".join(keep)


def sentences(text):
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+", text) if s.strip()]


def risky(text):
    """Tokens a voice often reads wrongly: digits, symbols, web addresses, and capital-letter abbreviations."""
    out = []
    for tok in re.findall(r"\S+", text):
        core = tok.strip(".,;:!?()\"'")
        if not core:
            continue
        if re.search(r"\d|[&/@%+=]|www\.|\.com|\.ai|\.io", core) or (len(core) >= 3 and core.isupper() and core.isalpha()):
            if core not in out:
                out.append(core)
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("script")
    ap.add_argument("--seconds", type=float, help="the length aimed for")
    ap.add_argument("--out")
    a = ap.parse_args()
    try:
        text = clean(Path(a.script).read_text(encoding="utf-8"))
    except OSError as e:
        print(json.dumps({"ok": False, "error": f"cannot read the script: {e}"}))
        return 1
    sents = sentences(text)
    counts = [len(s.split()) for s in sents]
    words = sum(counts)
    if not words:
        print(json.dumps({"ok": False, "error": "the script has no spoken words"}))
        return 1
    est = words / WORDS_PER_SECOND
    warnings = []
    for s, n in zip(sents, counts):
        if n > MAX_SENTENCE_WORDS:
            warnings.append(f"{n} words in one sentence (\"{s[:40]}...\"); split it, short sentences caption and pace better")
    if a.seconds and abs(est - a.seconds) > TOLERANCE * a.seconds:
        warnings.append(f"about {est:.0f} s spoken against {a.seconds:.0f} s aimed for; {('cut roughly %d words' % (abs(est - a.seconds) * WORDS_PER_SECOND)) if est > a.seconds else ('add roughly %d words of new facts from the brief, or accept the shorter length; do not pad with repeats' % (abs(est - a.seconds) * WORDS_PER_SECOND))}")
    r = risky(text)
    if r:
        warnings.append("check how the voice says: " + ", ".join(r[:12]) + ("..." if len(r) > 12 else "") + " (spell a term out as it is said if it comes out wrong)")
    if a.out:
        Path(a.out).write_text("\n".join(sents) + "\n", encoding="utf-8")
    print(json.dumps({"ok": True, "words": words, "sentences": len(sents), "estimated_seconds": round(est, 1),
                      "longest_sentence_words": max(counts), "warnings": warnings, **({"voice_text": a.out} if a.out else {})}, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
