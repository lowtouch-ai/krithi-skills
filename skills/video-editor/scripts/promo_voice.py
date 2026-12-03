#!/usr/bin/env python3
"""Make the voiceover for a promo with HeyGen's own command-line tool (`heygen`), from the approved script.

Usage:
  promo_voice.py status
  promo_voice.py voices [--query "warm narrator"] [--gender female|male] [--language en] [--limit 10]
  promo_voice.py speak --text-file voice.txt --out voice.wav [--voice-id ID] [--model heygen-voice-1-turbo] [--language en]

status   says whether `heygen` is installed and signed in, which account and plan, and the credits left.
voices   searches HeyGen's public voices (a name, gender, accent, tags and a preview link for each).
speak    sends the script to HeyGen and saves the audio. THE SCRIPT LEAVES THE MACHINE: the agent asks the user first.
         It refuses a script over 10,000 characters, never overwrites a file, and reports the credits before and after.

The default voice, model and language are in brand.json under "voice". Nothing is signed in or installed here: the user
installs `heygen` and signs in (`heygen auth login --oauth`, which uses the plan's credits). Prints JSON; exit 0 on success.
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

MAX_CHARS = 10000
DEFAULT_VOICE = {"voice_id": "83548de556df48ba8c09c42a57c51d85", "model": "heygen-voice-1-turbo", "language": "en"}


def find_heygen():
    """Path of the `heygen` tool, or None. The installer puts it in ~/.local/bin, which is not always on PATH."""
    p = shutil.which("heygen")
    if p:
        return p
    alt = Path.home() / ".local" / "bin" / "heygen"
    return str(alt) if alt.is_file() and os.access(alt, os.X_OK) else None


def run_heygen(args, timeout=300):
    """(data, error): the JSON `heygen` printed, or a short message."""
    exe = find_heygen()
    if not exe:
        return None, "heygen is not installed"
    try:
        r = subprocess.run([exe, *args], capture_output=True, text=True, timeout=timeout)
    except (OSError, subprocess.SubprocessError) as e:
        return None, f"could not run heygen: {e}"
    text = (r.stdout or "").strip() or (r.stderr or "").strip()
    try:
        data = json.loads(text)
    except ValueError:
        return None, text[-300:] or f"heygen exited with {r.returncode}"
    if isinstance(data, dict) and data.get("error"):
        e = data["error"]
        msg = e.get("message") or e.get("code") or "error" if isinstance(e, dict) else str(e)
        return None, f"{msg}" + (f" ({e.get('code')})" if isinstance(e, dict) and e.get("code") and e.get("code") != msg else "")
    return data, None


def credits_left(data):
    """Total credits left from `heygen user me get`, or None."""
    try:
        c = data["data"]["subscription"]["credits"]
        return sum(int(v.get("remaining", 0)) for v in c.values() if isinstance(v, dict) and "remaining" in v)
    except (KeyError, TypeError, ValueError):
        return None


def status():
    exe = find_heygen()
    out = {"installed": bool(exe), "signed_in": False}
    if not exe:
        out["fix"] = ("install HeyGen's tool: read https://static.heygen.ai/cli/install.sh, then run it "
                      "(curl -fsSL https://static.heygen.ai/cli/install.sh | bash); Linux and macOS only, use WSL on Windows")
        return out
    me, err = run_heygen(["user", "me", "get"], 60)
    if err:
        out["fix"] = "sign in with the team account: heygen auth login --oauth   (it opens a browser)"
        out["detail"] = err
        return out
    d = me.get("data", {})
    out.update({"signed_in": True, "account": d.get("email"), "plan": (d.get("subscription") or {}).get("plan"),
                "billing_type": d.get("billing_type"), "credits_left": credits_left(me)})
    return out


def voices(args):
    cmd = ["model", "audio", "voices", "list", "--type", "public", "--limit", str(args.limit)]
    for flag, val in (("--query", args.query), ("--gender", args.gender), ("--language", args.language)):
        if val:
            cmd += [flag, val]
    data, err = run_heygen(cmd, 60)
    if err:
        return {"ok": False, "error": err}
    items = data.get("data") or []
    note = None
    if not items and args.query and len(args.query.split()) > 1:  # HeyGen matches the whole phrase: a longer phrase often finds nothing, so try each word
        seen = {}
        for word in args.query.split():
            if len(word) < 3:
                continue
            d2, e2 = run_heygen([*cmd[:cmd.index("--query") + 1], word, *cmd[cmd.index("--query") + 2:]], 60)
            for v in (d2 or {}).get("data") or []:
                seen.setdefault(v.get("voice_id"), v)
        items = list(seen.values())[:args.limit]
        note = f"nothing matched \"{args.query}\" as a phrase; showing voices that match any one of its words"
        data = {**(data or {}), "has_more": False}
    return {"ok": True, **({"note": note} if note else {}), "voices": [{"name": v.get("name"), "voice_id": v.get("voice_id"), "gender": v.get("gender"),
                                    "locale": v.get("locale"), "tags": v.get("tags"), "preview": v.get("preview_audio_url")} for v in items],
            "more": bool(data.get("has_more"))}


def brand_voice(brand_path):
    try:
        b = json.loads(Path(brand_path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        b = {}
    return {**DEFAULT_VOICE, **(b.get("voice") or {})}


def speak(args):
    out = Path(args.out)
    if out.exists():
        return {"ok": False, "error": f"{out} already exists; use a new file name (earlier voices are kept)"}
    try:
        text = Path(args.text_file).read_text(encoding="utf-8").strip()
    except OSError as e:
        return {"ok": False, "error": f"cannot read the script: {e}"}
    text = " ".join(text.split())
    if not text:
        return {"ok": False, "error": "the script is empty"}
    if len(text) > MAX_CHARS:
        return {"ok": False, "error": f"the script is {len(text)} characters; HeyGen takes at most {MAX_CHARS} in one request (split it)"}
    st = status()
    if not st.get("signed_in"):
        return {"ok": False, "error": "heygen is not ready", "status": st}
    cfg = brand_voice(args.brand)
    voice_id, model, lang = args.voice_id or cfg["voice_id"], args.model or cfg["model"], args.language or cfg["language"]
    before = st.get("credits_left")
    data, err = run_heygen(["model", "audio", "tts", "create", "--text", text, "--voice-id", voice_id, "--model", model, "--language", lang], 300)
    if err:
        return {"ok": False, "error": err, "nothing_charged_known": False}
    d = data.get("data") or {}
    url = d.get("audio_url")
    if not url or not url.startswith("https://"):
        return {"ok": False, "error": "HeyGen returned no audio link"}
    out.parent.mkdir(parents=True, exist_ok=True)
    try:
        with urllib.request.urlopen(url, timeout=120) as r, open(out, "wb") as f:
            shutil.copyfileobj(r, f)
    except OSError as e:
        return {"ok": False, "error": f"could not download the audio: {e}", "audio_url": url}
    after = status().get("credits_left")
    return {"ok": True, "audio": str(out), "seconds": round(float(d.get("duration") or 0), 1), "characters": len(text), "voice_id": voice_id,
            "model": model, "credits_before": before, "credits_after": after,
            "credits_used": (before - after) if isinstance(before, int) and isinstance(after, int) else None}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("status")
    v = sub.add_parser("voices")
    v.add_argument("--query")
    v.add_argument("--gender", choices=["female", "male"])
    v.add_argument("--language", default="en")
    v.add_argument("--limit", type=int, default=10)
    s = sub.add_parser("speak")
    s.add_argument("--text-file", required=True)
    s.add_argument("--out", required=True)
    s.add_argument("--voice-id")
    s.add_argument("--model")
    s.add_argument("--language")
    s.add_argument("--brand", default=str(Path(__file__).resolve().parent.parent / "assets" / "brand" / "brand.json"))
    a = ap.parse_args()
    res = status() if a.cmd == "status" else voices(a) if a.cmd == "voices" else speak(a)
    if a.cmd == "status":
        res = {"ok": bool(res.get("signed_in")), **res}
    print(json.dumps(res, indent=2))
    return 0 if res.get("ok") else 1


if __name__ == "__main__":
    sys.exit(main())
