#!/usr/bin/env python3
"""QA a rendered explainer: duration, streams, audio, and a contact sheet of key frames.

Usage: python3 scripts/qa_video.py IMG_8234 ms [qa_dir]
Frames: start, every freeze card (middle), mid crossfade in and out, last play section, end card.
"""
import json, os, subprocess, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def probe(path, entries):
    return subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", entries, "-of", "json", path]).decode()


def main(name, lang, qa_dir=None):
    plan = json.load(open(f"{ROOT}/plans/{name}.json"))
    out = f"{ROOT}/output/{name}_{lang}.mp4"
    qa = qa_dir or f"{ROOT}/work/qa"
    qd = f"{qa}/{name}_{lang}"; os.makedirs(qd, exist_ok=True)
    src = os.environ.get("SRC_DIR", f"{ROOT}/source_videos") + "/" + plan["video"]
    sdur = float(json.loads(probe(src, "format=duration"))["format"]["duration"])
    info = json.loads(probe(out, "stream=codec_type,codec_name,width,height,r_frame_rate,sample_rate,channels:format=duration"))
    dur = float(info["format"]["duration"])
    fz = [s["freeze"] for s in plan["segments"] if s["freeze"]]
    expect = sdur + sum(f["dur"] for f in fz) + 6
    v = [s for s in info["streams"] if s["codec_type"] == "video"][0]
    a = [s for s in info["streams"] if s["codec_type"] == "audio"]
    vol = subprocess.run(["ffmpeg", "-hide_banner", "-t", "3", "-i", out, "-af", "volumedetect", "-vn", "-f", "null", "-"],
                         capture_output=True, text=True).stderr
    mean = [l.split(":")[1].strip() for l in vol.splitlines() if "mean_volume" in l]
    problems = []
    if abs(dur - expect) > 0.25: problems.append(f"duration {dur:.2f} vs expected {expect:.2f}")
    if (v["width"], v["height"], v["r_frame_rate"]) != (1920, 1080, "30/1"): problems.append("video format")
    if not a or a[0]["sample_rate"] != "48000" or a[0]["channels"] != 2: problems.append("audio stream")
    # timeline
    t = 0.0; times = [("start", 0.3)]
    for s in plan["segments"]:
        e = s["end"] if s["end"] is not None else sdur
        t += e - s["start"]
        if s["freeze"]:
            d = s["freeze"]["dur"]
            times += [("xfade in", t + 0.22), ("card", t + d / 2), ("xfade out", t + d - 0.22)]
            t += d
        else:
            times.append(("last play", t - (e - s["start"]) / 2))
    times.append(("end card", t + 3))
    for i, (lab, tt) in enumerate(times):
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{tt:.3f}", "-i", out, "-frames:v", "1",
                        "-vf", f"scale=960:540,drawtext=fontfile=/usr/share/fonts/opentype/inter/Inter-Bold.otf:"
                               f"text='{lab} {tt:.2f}s':x=8:y=8:fontsize=24:fontcolor=yellow:box=1:boxcolor=black",
                        f"{qd}/q{i:02d}.png"], check=True)
    cols = 3; rows = (len(times) + cols - 1) // cols
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", f"{qd}/q%02d.png", "-vf", f"tile={cols}x{rows}:padding=4",
                    "-frames:v", "1", f"{qd}/sheet.jpg"], check=True)
    print(f"{name}_{lang}: {dur:.2f}s (expect {expect:.2f}), audio mean {mean[0] if mean else 'n/a'}, "
          f"{'OK' if not problems else 'PROBLEMS: ' + '; '.join(problems)} -> {qd}/sheet.jpg")


if __name__ == "__main__":
    main(*sys.argv[1:])
