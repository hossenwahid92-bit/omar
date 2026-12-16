#!/usr/bin/env python3
"""Trickster-style voice changer (needs only Python 3 and ffmpeg)."""
import argparse, json, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
EXTS = {".wav", ".mp3", ".m4a", ".aac", ".ogg", ".opus", ".flac", ".mp4"}
SR = 48000

def build_filter(c):
    f = c["formant"]                       # tone / throat size
    pitch = 2 ** (c["pitch"] / 12)         # semitones -> ratio
    chain = [
        f"aresample={SR}",
        f"asetrate={round(SR * f)}",       # moves pitch and formant together
        f"aresample={SR}",
        # correct pitch and duration while keeping the new formant
        f"rubberband=pitch={pitch / f:.5f}:tempo={c['speed'] / f:.5f}"
        ":formant=preserved:pitchq=quality",
    ]
    chain += [
        "highpass=f=100",
        f"equalizer=f=3000:t=q:w=1:g={c['brightness']}",
    ]
    # vibrato stays after the EQ filters: placed before them it can corrupt the audio
    if c["wobble_depth"] > 0:
        # pad with silence, then cut it off, to remove vibrato's start-up click
        chain += ["adelay=100:all=1",
                  f"vibrato=f={c['wobble_rate']}:d={c['wobble_depth']}",
                  "atrim=start=0.1", "asetpts=PTS-STARTPTS"]
    chain.append("alimiter=limit=0.95:level=false")
    return ",".join(chain)

def main():
    p = argparse.ArgumentParser(description="Trickster voice changer")
    p.add_argument("--input", default=ROOT / "input", type=Path)
    p.add_argument("--output", default=ROOT / "output", type=Path)
    p.add_argument("--preset", default="trickster")
    for name in ("pitch", "speed", "formant", "brightness", "wobble_rate", "wobble_depth"):
        p.add_argument("--" + name.replace("_", "-"), type=float)
    a = p.parse_args()

    presets = json.loads((ROOT / "presets.json").read_text(encoding="utf-8"))
    if a.preset not in presets:
        sys.exit(f"Unknown preset. Choose from: {', '.join(presets)}")
    cfg = presets[a.preset]
    cfg.update({k: v for k, v in vars(a).items() if k in cfg and v is not None})

    files = [a.input] if a.input.is_file() else sorted(
        x for x in a.input.glob("*") if x.suffix.lower() in EXTS)
    if not files:
        sys.exit(f"No audio files found in {a.input}")
    a.output.mkdir(parents=True, exist_ok=True)
    for src in files:
        dst = a.output / f"{src.stem}_{a.preset}.wav"
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(src),
                        "-vn", "-ac", "1", "-af", build_filter(cfg), str(dst)], check=True)
        print(f"{src.name} -> {dst}")

if __name__ == "__main__":
    main()
