#!/usr/bin/env python3
"""Compare finished videos with the source: resolution, video bitrate, pixel rate, audio, length.

python3 check_quality.py --source source.json out1.mp4 [out2.mp4 ...] [--min-ratio 0.98]

Prints JSON. A file passes when its video bitrate per pixel-per-second is at least
`min-ratio` times the source's (default 0.98, a 2% tolerance: the output carries at least as many bits for
each pixel as the recording did), its codec is H.264 and its audio bitrate is at least 128 kbps.
A short is cropped from a wider picture, so its bitrate is compared per output pixel too.
Nothing is modified.
"""
import argparse, json, subprocess, sys


def probe(path):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries",
                        "stream=codec_type,codec_name,width,height,r_frame_rate,bit_rate:format=duration,size,bit_rate",
                        "-of", "json", path], capture_output=True, text=True)
    d = json.loads(r.stdout or "{}")
    v = next((s for s in d.get("streams", []) if s.get("codec_type") == "video"), {})
    a = next((s for s in d.get("streams", []) if s.get("codec_type") == "audio"), {})
    f = d.get("format", {})
    dur = float(f.get("duration") or 0)
    size = int(f.get("size") or 0)
    total_bps = int(f.get("bit_rate") or (size * 8 / dur if dur else 0))
    abps = int(a.get("bit_rate") or 0)
    vbps = int(v.get("bit_rate") or max(total_bps - abps, 0))
    num, _, den = (v.get("r_frame_rate") or "30/1").partition("/")
    fps = float(num) / float(den or 1) if num else 30.0
    w, h = int(v.get("width") or 0), int(v.get("height") or 0)
    return {"width": w, "height": h, "fps": fps, "video_bps": vbps, "audio_bps": abps,
            "codec": v.get("codec_name"), "seconds": dur, "pixels_per_s": w * h * fps,
            "bits_per_pixel": vbps / (w * h * fps) if w and h and fps else 0}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", required=True, help="source.json from probe.py, or a video file")
    ap.add_argument("--min-ratio", type=float, default=0.98)
    ap.add_argument("files", nargs="+")
    a = ap.parse_args()
    src_path = a.source
    if src_path.endswith(".json"):
        src_path = json.load(open(src_path))["clips"][0]["path"]
    src = probe(src_path)
    out, ok = [], True
    for f in a.files:
        p = probe(f)
        ratio = p["bits_per_pixel"] / src["bits_per_pixel"] if src["bits_per_pixel"] else 0
        problems = []
        if ratio < a.min_ratio:
            problems.append("video bitrate per pixel is %.0f%% of the source's" % (ratio * 100))
        if p["codec"] != "h264":
            problems.append("codec is %s, not h264" % p["codec"])
        if p["audio_bps"] and p["audio_bps"] < 128000:
            problems.append("audio under 128 kbps")
        ok = ok and not problems
        out.append({"file": f, "size": "%dx%d" % (p["width"], p["height"]),
                    "video_mbps": round(p["video_bps"] / 1e6, 2),
                    "bits_per_pixel_vs_source": round(ratio, 2),
                    "audio_kbps": round(p["audio_bps"] / 1000), "seconds": round(p["seconds"], 1),
                    "pass": not problems, "problems": problems})
    print(json.dumps({"ok": ok, "source": {"size": "%dx%d" % (src["width"], src["height"]),
                                            "video_mbps": round(src["video_bps"] / 1e6, 2),
                                            "audio_kbps": round(src["audio_bps"] / 1000)},
                      "outputs": out}, indent=1))
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
