#!/usr/bin/env python3
"""Check that this machine can run the video-editor skill, and say exactly what to fix.

Usage: check_env.py [--need long|shorts|all] [--motion] [--voice]   (default: all)

Reports ffmpeg/ffprobe, the libass `subtitles` filter (burned-in captions) and libx264/aac encoders,
a transcriber (faster-whisper, whisper.cpp or the openai-whisper CLI), face tracking (OpenCV) for
9:16 reframing, the bundled brand fonts, and a hardware hint. With --motion the graphics layer (Node.js 22+ and
HyperFrames) is required too, as the explainer style needs it. With --voice, HeyGen's `heygen` tool must be installed
and signed in (a promo's voiceover is made with it). Read-only; installs nothing.
Prints JSON, including `install_plan`: one ordered list of what is missing, with the command for each, so the agent can
show the user a single list, ask once, and on a yes run it. Exit 0 when everything needed is present, 1 otherwise.
"""
import argparse
import importlib.util
import json
import os
import platform
import shutil
import subprocess
import sys
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
from setup_env import venv_python  # noqa: E402


def run(cmd):
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=20)
        return r.returncode, (r.stdout or "") + (r.stderr or "")
    except (OSError, subprocess.SubprocessError):
        return 1, ""


def has_module(name):
    """True if importable in this interpreter or in the skill's virtualenv."""
    try:
        if importlib.util.find_spec(name) is not None:
            return True
    except (ImportError, ValueError):
        pass
    vpy = venv_python()
    if vpy.exists():
        code, _ = run([str(vpy), "-c", f"import {name}"])
        return code == 0
    return False


FACE_PROBE = ("import cv2,os,sys;sys.exit(0 if os.path.exists(os.path.join(cv2.data.haarcascades,"
              "'haarcascade_frontalface_default.xml')) else 1)")


def has_face_model():
    """True if OpenCV with its bundled face model is importable here or in the skill's virtualenv (OpenCV 5 has no model)."""
    for py in (sys.executable, str(venv_python())):
        if py == str(venv_python()) and not venv_python().exists():
            continue
        code, _ = run([py, "-c", FACE_PROBE])
        if code == 0:
            return True
    return False


def transcriber_status(has_faster_whisper, which):
    """(ok, detail). Only faster-whisper satisfies the check, because transcribe.py supports only that backend.
    Other Whisper tools that are installed are reported, but they cannot be used by this skill."""
    if has_faster_whisper:
        return True, "faster-whisper"
    other = [n for n, cmds in (("whisper.cpp", ("whisper-cli", "whisper-cpp")), ("openai-whisper CLI", ("whisper",)))
             if any(which(c) for c in cmds)]
    if other:
        return False, ("found " + " and ".join(other) + ", which this skill cannot use; it needs faster-whisper "
                       "(or import a transcript you already have with transcribe.py --import)")
    return False, "none found"


def install_hint(what):
    system = platform.system()
    if what == "ffmpeg":
        if system == "Darwin":
            return "brew install ffmpeg-full   (the plain 'ffmpeg' formula lacks libass, so captions fail)"
        if system == "Windows":
            return "winget install Gyan.FFmpeg   (the full build, not Essentials)"
        return "sudo apt install ffmpeg   (or your distro's package)"
    if what == "faster-whisper":
        return "python3 <skill-dir>/scripts/setup_env.py   (creates a virtualenv outside the repo; the model downloads on first use)"
    if what == "opencv":
        return "python3 <skill-dir>/scripts/setup_env.py   (installs OpenCV into the same virtualenv)"
    return ""


def find_heygen_path():
    from promo_voice import find_heygen
    return find_heygen() or "not found"


def node_hint():
    system = platform.system()
    if system == "Darwin":
        return "brew install node"
    if system == "Windows":
        return "winget install OpenJS.NodeJS.LTS"
    return None  # on Linux a distro's package is often older than 22, so there is no one command to run for the user


def install_plan(checks, need, motion=False):
    """The steps that would make every blocking check pass, in the order to run them.

    Each step: item, why, size, command, and `who`: "skill" (the agent runs it after the user agrees) or "user" (no safe
    one-line command exists for this system: show the instruction). `may_need_admin` is true when the command can ask for an
    administrator password, which the agent cannot type: then show the command and let the user run it, and carry on after."""
    py = "python" if platform.system() == "Windows" else "python3"
    scripts = Path(__file__).resolve().parent
    bad = {c["name"] for c in checks if c["required"] and not c["ok"]}
    plan = []
    if bad & {"ffmpeg", "ffprobe", "libass (subtitles filter)", "libx264", "aac"}:
        plan.append({"item": "ffmpeg (with libass and libx264)", "why": "cuts, captions and every render", "size": "about 100 MB",
                     "command": install_hint("ffmpeg").split("   (")[0], "who": "skill", "may_need_admin": platform.system() != "Darwin"})
    if "Node.js 22 or newer" in bad:
        cmd = node_hint()
        plan.append({"item": "Node.js 22 or newer", "why": "runs HyperFrames, the graphics layer", "size": "about 100 MB",
                     "command": cmd or "install Node.js 22 or newer from https://nodejs.org (a Linux distro package is often older)",
                     "who": "skill" if cmd else "user", "may_need_admin": platform.system() == "Windows"})
    if bad & {"transcriber", "OpenCV (face tracking)"}:
        flag = " --no-shorts" if need == "long" else ""
        plan.append({"item": "Python packages (speech recognition" + ("" if need == "long" else ", face tracking") + ")",
                     "why": "transcription" + ("" if need == "long" else " and keeping the speaker in frame"), "size": "about 1 GB, plus a 0.5 GB speech model on first use",
                     "command": f"{py} {scripts / 'setup_env.py'}{flag}", "who": "skill"})
    if "heygen (voiceover)" in bad:
        plan.append({"item": "HeyGen's command-line tool (heygen)", "why": "makes the promo's voiceover", "size": "about 20 MB",
                     "command": "read https://static.heygen.ai/cli/install.sh, then run: curl -fsSL https://static.heygen.ai/cli/install.sh | bash   (Linux and macOS; on Windows use WSL)",
                     "who": "user"})
    if "heygen signed in" in bad:
        plan.append({"item": "Sign in to HeyGen with the team account", "why": "the voice is paid from the plan's credits", "size": "none",
                     "command": "heygen auth login --oauth   (opens a browser)", "who": "user", "needs": "heygen installed" if "heygen (voiceover)" in bad else None})
    if "motion graphics" in bad:
        plan.append({"item": "HyperFrames graphics layer", "why": "animated scenes and cards", "size": "about 300 MB",
                     "command": f"{py} {scripts / 'render_motion.py'} --setup", "who": "skill", "needs": "Node.js 22 or newer"})
    return plan


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--need", choices=["long", "shorts", "all"], default="all")
    ap.add_argument("--voice", action="store_true", help="HeyGen's `heygen` tool is needed too (to make a promo's voiceover)")
    ap.add_argument("--motion", action="store_true", help="the graphics layer is needed too (the explainer style, or motion cards)")
    a = ap.parse_args()

    checks = []

    def add(name, ok, detail="", fix="", required=True):
        checks.append({"name": name, "ok": bool(ok), "detail": detail, "fix": "" if ok else fix, "required": required})

    add("python>=3.8", sys.version_info >= (3, 8), platform.python_version(), "install Python 3.8 or newer")

    ffmpeg, ffprobe = shutil.which("ffmpeg"), shutil.which("ffprobe")
    add("ffmpeg", ffmpeg, ffmpeg or "not found on PATH", install_hint("ffmpeg"))
    add("ffprobe", ffprobe, ffprobe or "not found on PATH", install_hint("ffmpeg"))
    if ffmpeg:
        _, ver = run([ffmpeg, "-version"])
        _, filters = run([ffmpeg, "-hide_banner", "-filters"])
        _, encoders = run([ffmpeg, "-hide_banner", "-encoders"])
        add("ffmpeg version", True, ver.splitlines()[0] if ver else "unknown")
        add("libass (subtitles filter)", " subtitles " in filters,
            "burned-in captions", "this ffmpeg build lacks libass. " + install_hint("ffmpeg"))
        add("libx264", "libx264" in encoders, "H.264 video", "this ffmpeg build lacks libx264. " + install_hint("ffmpeg"))
        add("aac", " aac " in encoders, "AAC audio", "this ffmpeg build lacks aac. " + install_hint("ffmpeg"))

    ok_t, detail_t = transcriber_status(has_module("faster_whisper"), shutil.which)
    add("transcriber", ok_t, detail_t, install_hint("faster-whisper"))

    cv = has_face_model()
    add("OpenCV (face tracking)", cv, "9:16 reframing" if cv else "needed for 9:16 reframing (OpenCV 4 with its face model; OpenCV 5 does not work)",
        install_hint("opencv"), required=a.need in ("shorts", "all"))

    from render_motion import node_major, status as motion_status  # optional layer: blocks only with --motion
    ms = motion_status()
    nm = node_major()
    add("Node.js 22 or newer", nm is not None and nm >= 22, f"Node.js {nm}" if nm else "not found",
        node_hint() or "install Node.js 22 or newer from nodejs.org", required=a.motion)
    add("motion graphics" if a.motion else "motion graphics (optional)", ms["ready"],
        ms["detail"] if ms["ready"] else ("not installed" if a.motion else "not installed: built-in ffmpeg cards are used"),
        ms["fix"], required=a.motion)

    if a.voice:
        from promo_voice import status as voice_status
        vs = voice_status()
        add("heygen (voiceover)", vs["installed"], find_heygen_path(), "install HeyGen's tool (Linux and macOS; use WSL on Windows)")
        add("heygen signed in", vs.get("signed_in"), f"{vs.get('account')} ({vs.get('plan')}, {vs.get('credits_left')} credits)" if vs.get("signed_in") else "not signed in",
            "heygen auth login --oauth", required=True)

    fonts = SKILL_DIR / "assets" / "brand" / "fonts"
    missing = [f for f in ("Poppins-Regular.ttf", "Poppins-Bold.ttf") if not (fonts / f).is_file()]
    add("brand fonts", not missing, str(fonts), "bundled fonts missing: " + ", ".join(missing))

    hw = {"cpus": os.cpu_count(), "gpu": bool(shutil.which("nvidia-smi")), "os": platform.system()}
    for c in checks:
        if c["name"] == "OpenCV (face tracking)" and a.need == "long":
            c["required"] = False
    blocking = [c for c in checks if c["required"] and not c["ok"]]
    note = None
    if not hw["gpu"]:
        note = "No NVIDIA GPU found: transcription runs on CPU. Use the 'small' model for speed or 'large-v3' for quality."
    print(json.dumps({"ok": not blocking, "need": a.need, "checks": checks, "hardware": hw, "note": note,
                      "fix_first": [c["fix"] for c in blocking],
                      "install_plan": install_plan(checks, a.need, a.motion)}, indent=2))
    return 0 if not blocking else 1


if __name__ == "__main__":
    sys.exit(main())
