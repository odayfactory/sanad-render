"""Sanad render service: Arabic motion-text 9:16 clips, ffmpeg + libass.

POST /render  {"lines": ["...","..."], "title": "...", "seconds": 12}
Header: x-render-key: <RENDER_KEY>
Returns: video/mp4
"""
import os
import subprocess
import tempfile
import time
from pathlib import Path

from flask import Flask, jsonify, request, send_file

app = Flask(__name__)
KEY = os.environ.get("RENDER_KEY", "")
FONT = os.environ.get("RENDER_FONT", "Noto Naskh Arabic")

ASS_HEAD = """[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920
WrapStyle: 0

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Main,{font},104,&H00FFFFFF,&H00FFFFFF,&H00000000,&H80000000,0,0,0,0,100,100,0,0,1,4,2,5,90,90,320,1
Style: Title,{font},118,&H0000D7FF,&H0000D7FF,&H00000000,&H80000000,-1,0,0,0,100,100,0,0,1,4,2,5,90,90,220,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""


def ts(sec: float) -> str:
    h = int(sec // 3600)
    m = int((sec % 3600) // 60)
    s = sec % 60
    return f"{h}:{m:02d}:{s:05.2f}"


def build_ass(lines, title, total):
    out = [ASS_HEAD.format(font=FONT)]
    if title:
        out.append(f"Dialogue: 0,{ts(0)},{ts(total)},Title,,0,0,0,,{title}\n")
    step = total / max(1, len(lines))
    for i, line in enumerate(lines):
        start = i * step
        end = min(total, start + step + 0.4)
        out.append(f"Dialogue: 1,{ts(start)},{ts(end)},Main,,0,0,0,,{line}\n")
    return "".join(out)


@app.get("/health")
def health():
    return jsonify(ok=True, ffmpeg=subprocess.run(["ffmpeg", "-version"], capture_output=True).returncode == 0)


@app.post("/render")
def render():
    if KEY and request.headers.get("x-render-key") != KEY:
        return jsonify(error="unauthorized"), 401
    body = request.get_json(silent=True) or {}
    lines = [str(x).strip() for x in (body.get("lines") or []) if str(x).strip()][:6]
    if not lines:
        return jsonify(error="no lines"), 400
    title = str(body.get("title") or "").strip()[:80]
    total = float(body.get("seconds") or max(8, len(lines) * 3))
    total = max(6.0, min(30.0, total))

    with tempfile.TemporaryDirectory() as td:
        ass = Path(td) / "sub.ass"
        ass.write_text(build_ass(lines, title, total), encoding="utf-8")
        mp4 = Path(td) / "out.mp4"
        cmd = [
            "ffmpeg", "-y", "-loglevel", "error",
            "-f", "lavfi", "-i", f"color=c=0x0B1020:s=1080x1920:d={total}:r=24",
            "-vf", f"ass={ass}",
            "-c:v", "libx264", "-preset", "ultrafast", "-crf", "28", "-r", "24",
            "-pix_fmt", "yuv420p", "-movflags", "+faststart",
            str(mp4),
        ]
        t0 = time.time()
        proc = subprocess.run(cmd, capture_output=True)
        if proc.returncode != 0:
            return jsonify(error="ffmpeg failed", detail=proc.stderr.decode()[-800:]), 500
        took = round(time.time() - t0, 1)
        data = mp4.read_bytes()
    resp = send_file(
        __import__("io").BytesIO(data),
        mimetype="video/mp4",
        as_attachment=True,
        download_name="clip.mp4",
    )
    resp.headers["x-render-seconds"] = str(took)
    return resp


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", "7860")))
