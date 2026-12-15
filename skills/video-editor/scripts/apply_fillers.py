#!/usr/bin/env python3
"""Cut the filler sounds ("um", "uh") out of a long-form cut list.

Usage: apply_fillers.py CUTLIST.json --analysis analysis.json [--keep] [--keep-at 00:03:25,00:03:59]

The analysis (analyse.py) lists every filler with the span to cut and whether the audio backs it up (`safe`). This takes the
safe ones out of the cut list's `keep` ranges and adds a `cuts` entry for each (kind "filler", with the word and the time), so
they show in the cut summary the user approves and the chapters and the length are worked out with them removed.
Run it after the cut list is written and before validate_cutlist.py. Running it twice changes nothing. A copy of the list as it
was is saved next to it (CUTLIST.before_fillers.json). With --keep the list is marked "fillers": "keep" and nothing is cut.
Repeated words and false starts remove real words, so they are listed in the output (`restarts`, with the words removed) for the user to
approve; `--keep-at` takes the times (as listed, hh:mm:ss) of the ones to leave in and marks them in the analysis, so a clip render keeps them too.
Fillers the audio does not back up (a breath, no clean place to cut) are left in and listed with the reason. Prints JSON.
"""
import argparse
import json
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _vlib import hms, load_json, save_json, subtract_ranges  # noqa: E402

BLIP = 0.12  # the shortest stretch that can stay between two cuts (a kept piece is at least 0.1 s)


def keep_at(analysis, times):
    """Leave the repeat or false-start cuts at these times in (the user did not approve them). Returns the ones changed."""
    done = []
    for f in analysis.get("fillers") or []:
        if f.get("restart") and f.get("at") in times and f.get("safe"):
            f["safe"], f["reason"] = False, "kept in at the user's request"
            done.append(f["at"])
    return done


def apply(cl, analysis, keep_fillers=False):
    """Returns (cutlist, report). `cl` is changed in place."""
    if keep_fillers:
        cl["fillers"] = "keep"
        return cl, {"fillers_cut": 0, "note": "the user asked to keep fillers"}
    if cl.get("fillers") == "removed":
        return cl, {"fillers_cut": 0, "note": "fillers were already removed from this cut list"}
    cands = [f for f in (analysis.get("fillers") or []) if f.get("safe") and f.get("cut")]
    pieces = []  # (start, end, filler): the part of each filler's cut that lies in kept video
    for f in cands:
        a, b = f["cut"]
        for k in cl["keep"]:
            lo, hi = max(a, k["start"]), min(b, k["end"])
            if hi - lo >= 0.05:
                pieces.append((lo, hi, f))
    # a filler cut that stops just short of a cut already there would leave a blip of under 0.1 s between them, which cannot be kept as a
    # piece of its own; stretch it over the blip (it is the quiet padding of the neighbouring cut) so the two become one removed stretch
    numeric = [c for c in cl.get("cuts", []) if not isinstance(c["start"], str) and not isinstance(c["end"], str)]
    adj = []
    for lo, hi, f in pieces:
        for c in numeric:
            if 0 < c["start"] - hi <= BLIP:
                hi = c["start"]
            if 0 < lo - c["end"] <= BLIP:
                lo = c["end"]
        adj.append((lo, hi, f))
    pieces = adj
    before = sum(k["end"] - k["start"] for k in cl["keep"])
    cl["keep"] = subtract_ranges(cl["keep"], [(lo, hi) for lo, hi, _ in pieces])
    cl.setdefault("cuts", [])
    TOUCH = 0.02  # a filler cut that touches a cut already there becomes part of it, so one removed stretch has one cut that explains it
    for lo, hi, f in pieces:
        note = (f"{'repeated word' if f['restart'] == 'repeat' else 'false start'} (\"{f['text']}\" said again right after) at {f['at']}" if f.get("restart")
                else f"filler sound (\"{f['word'].strip(',.')}\") at {f['at']}")
        near = [c for c in cl["cuts"] if not isinstance(c["start"], str) and not isinstance(c["end"], str)
                and c["start"] <= hi + TOUCH and c["end"] >= lo - TOUCH]
        if near:
            c = near[0]
            c["start"], c["end"] = round(min(c["start"], lo), 3), round(max(c["end"], hi), 3)
            c["reason"] = f"{c['reason']}, and a {note}"
        else:
            cl["cuts"].append({"start": round(lo, 3), "end": round(hi, 3), "kind": "filler", "reason": note})
    cl["cuts"].sort(key=lambda c: c["start"] if not isinstance(c["start"], str) else 0)
    cl["fillers"] = "removed"
    after = sum(k["end"] - k["start"] for k in cl["keep"])
    left = [f for f in (analysis.get("fillers") or []) if not f.get("safe")]
    return cl, {"fillers_found": len(analysis.get("fillers") or []), "fillers_cut": len({id(f) for _, _, f in pieces}), "seconds_removed": round(before - after, 2),
                "restarts": [{"at": f["at"], "removed": f["text"], "kind": f["restart"]} for f in cands if f.get("restart")],
                "left_in": [{"at": f["at"], "word": f["word"], "why": f["reason"]} for f in left][:20], "left_in_count": len(left)}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cutlist")
    ap.add_argument("--analysis", required=True)
    ap.add_argument("--keep", action="store_true", help="the user wants the fillers kept")
    ap.add_argument("--keep-at", default="", help="comma-separated times (hh:mm:ss, as listed) of repeat/false-start cuts the user wants left in")
    a = ap.parse_args()
    try:
        cl, analysis = load_json(a.cutlist), load_json(a.analysis)
        if not isinstance(cl.get("keep"), list):
            raise ValueError("the cut list has no keep ranges")
    except (OSError, ValueError) as e:
        print(json.dumps({"ok": False, "error": str(e)}))
        return 1
    kept = []
    if a.keep_at.strip():
        kept = keep_at(analysis, {t.strip() for t in a.keep_at.split(",") if t.strip()})
        save_json(a.analysis, analysis)
    already = cl.get("fillers") in ("removed", "keep")
    if not already:
        shutil.copy(a.cutlist, str(Path(a.cutlist).with_suffix("")) + ".before_fillers.json")
    cl, rep = apply(cl, analysis, a.keep)
    save_json(a.cutlist, cl)
    print(json.dumps({"ok": True, **rep, "kept_in_at_request": kept}, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
