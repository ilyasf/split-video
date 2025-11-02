split_video
===========

Small utility to split large video files into multiple playable parts that are each below a specified size limit using ffmpeg (stream copy).

Requirements
- ffmpeg and ffprobe installed and available on PATH.
- Python 3.6+

Usage

Run the script with the input file and optional --max-size (default 1G):

```bash
python3 process.py video/video2.mp4 --max-size 1G
```

This will produce files named like `video2_1.mp4`, `video2_2.mp4`, ... in the same directory as the input.

Options
- --max-size: Maximum size per part. Accepts values like `1G`, `700M`, `1024` (bytes).
- --out: Optional output pattern using {i}, {base}, {ext} placeholders, for example: `{base}_{i}{ext}`.

Notes
- The script performs stream-copy splitting (no re-encoding) for speed and quality preservation. Some container/codec combinations may only permit splitting at keyframes; the script will attempt to create playable files but exact per-part sizes are approximated by duration splitting.
- If precise byte-for-byte partitioning is required, re-encoding or remuxing might be necessary.

License

This project is dedicated to the public domain under CC0 1.0. See the `LICENSE` file.
