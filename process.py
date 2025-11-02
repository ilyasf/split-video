#!/usr/bin/env python3
"""
Split a large video into N parts so each part is below a maximum size (e.g. 1GB).

Approach:
- Use os.path.getsize to get total bytes.
- Use ffprobe to get total duration (seconds).
- Compute number of parts = ceil(total_bytes / max_bytes).
- Compute each part duration proportional to its target bytes (equal distribution here).
- Run ffmpeg with precise seeking (-ss after -i) and -c copy to avoid re-encoding.
- If a produced part slightly exceeds the size limit, retry with a small duration shrink.

Requirements: ffmpeg and ffprobe must be installed and on PATH.

Example:
  python3 process.py video/video2.mp4 --max-size 1G

"""

import argparse
import math
import shlex
import subprocess
import sys
from pathlib import Path


def human(n):
    for unit in ["B", "KB", "MB", "GB", "TB"]:
        if abs(n) < 1024.0:
            return f"{n:.2f} {unit}"
        n /= 1024.0
    return f"{n:.2f} PB"


def run(cmd):
    p = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    if p.returncode != 0:
        raise RuntimeError(f"Command failed: {' '.join(map(shlex.quote, cmd))}\nstdout:{p.stdout}\nstderr:{p.stderr}")
    return p.stdout.strip()


def get_duration(path: Path) -> float:
    cmd = ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", str(path)]
    out = run(cmd)
    try:
        return float(out)
    except Exception as e:
        raise RuntimeError(f"Unable to parse duration from ffprobe output: {out}") from e


def split_file(inp: Path, max_bytes: int, out_pattern: str = None, max_retries: int = 6):
    total_bytes = inp.stat().st_size
    if total_bytes == 0:
        raise RuntimeError("Input file size is 0 bytes")

    parts = max(1, math.ceil(total_bytes / max_bytes))
    if parts == 1:
        out = inp.with_name(inp.stem + "_1" + inp.suffix)
        print(f"File below limit, copying to {out}")
        run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-i", str(inp), "-c", "copy", "-y", str(out)])
        return [out]

    duration = get_duration(inp)
    per_part_duration = duration / parts

    outs = []
    produced_duration = 0.0

    base = inp.stem
    suffix = inp.suffix

    for i in range(parts):
        idx = i + 1
        start = produced_duration
        if idx == parts:
            dur = duration - produced_duration
        else:
            dur = per_part_duration

        out_name = inp.with_name(f"{base}_{idx}{suffix}") if out_pattern is None else Path(out_pattern.format(i=idx, base=base, ext=suffix))

        attempt = 0
        cur_dur = dur
        while True:
            attempt += 1
            cmd = [
                "ffmpeg",
                "-hide_banner",
                "-loglevel",
                "error",
                "-i",
                str(inp),
                "-ss",
                f"{start:.3f}",
                "-t",
                f"{cur_dur:.3f}",
                "-c",
                "copy",
                "-avoid_negative_ts",
                "1",
                "-y",
                str(out_name),
            ]
            try:
                run(cmd)
            except RuntimeError as e:
                if attempt == 1:
                    print(f"ffmpeg copy failed on accurate seek, retrying with input seek for part {idx}: {e}")
                    cmd2 = [
                        "ffmpeg",
                        "-hide_banner",
                        "-loglevel",
                        "error",
                        "-ss",
                        f"{start:.3f}",
                        "-i",
                        str(inp),
                        "-t",
                        f"{cur_dur:.3f}",
                        "-c",
                        "copy",
                        "-y",
                        str(out_name),
                    ]
                    run(cmd2)
                else:
                    raise

            out_size = out_name.stat().st_size
            print(f"Created {out_name} — {human(out_size)} (target <= {human(max_bytes)})")

            if out_size <= max_bytes:
                outs.append(out_name)
                produced_duration += cur_dur
                break

            if attempt >= max_retries:
                raise RuntimeError(f"Unable to make part {idx} <= {human(max_bytes)} after {max_retries} attempts; last size {human(out_size)}")

            factor = max_bytes / out_size
            factor *= 0.98
            new_dur = max(0.5, cur_dur * factor)
            print(f"Part {idx} is too large ({human(out_size)}). Reducing duration {cur_dur:.3f}s -> {new_dur:.3f}s and retrying...")
            cur_dur = new_dur

    return outs


def parse_size(s: str) -> int:
    s = s.strip().upper()
    if s.endswith("B") and not s.endswith("KB") and not s.endswith("MB") and not s.endswith("GB"):
        s = s[:-1]
    multipliers = {"K": 1024, "M": 1024 ** 2, "G": 1024 ** 3}
    if s[-1] in multipliers:
        return int(float(s[:-1]) * multipliers[s[-1]])
    return int(float(s))


def main():
    ap = argparse.ArgumentParser(description="Split a video file into parts under a size limit")
    ap.add_argument("input", help="input video file")
    ap.add_argument("--max-size", default="1G", help="maximum bytes per part, e.g. 1G, 700M (default 1G)")
    ap.add_argument("--out", default=None, help="optional output pattern, use {i} and {base} and {ext} e.g. {base}_{i}{ext}")
    args = ap.parse_args()

    inp = Path(args.input)
    if not inp.exists():
        print(f"Input not found: {inp}")
        sys.exit(2)

    max_bytes = parse_size(args.max_size)

    print(f"Input: {inp} ({human(inp.stat().st_size)})")
    print("Probing duration with ffprobe...")
    dur = get_duration(inp)
    print(f"Duration: {dur:.3f}s")

    out_pattern = None
    if args.out:
        out_pattern = args.out

    outs = split_file(inp, max_bytes, out_pattern=out_pattern)

    print("\nSplit complete. Outputs:")
    for o in outs:
        print(f" - {o} ({human(o.stat().st_size)})")


if __name__ == "__main__":
    main()
