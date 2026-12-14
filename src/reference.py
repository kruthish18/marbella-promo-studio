"""Step 2: study a reference short video and write a style guide.

ffmpeg measures the pacing and grabs key frames, faster-whisper writes the
transcript, and Gemini describes the structure.
"""
import json
import re
import subprocess
from pathlib import Path

import imageio_ffmpeg
import yt_dlp
from google.genai import types
from pydantic import BaseModel

from .captions import whisper
from .gemini import ask_json, has_key

FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()  # ffmpeg binary that ships with pip

DEFAULT_STYLE = {
    "hook_type": "short question or bold statement",
    "tone": "energetic and clear",
    "cta_style": "short, direct command",
    "avg_shot_seconds": 2.5,
}


class Beat(BaseModel):
    start: float
    end: float
    purpose: str
    technique: str


class StyleGuide(BaseModel):
    hook_type: str
    beats: list[Beat]
    tone: str
    cta_style: str
    visual_style: str


PROMPT = """Study this short video so we can reuse its STRUCTURE for a different product.
You get measured pacing, a timed transcript and key frames.
Describe the hook type, the beats (with times), the tone, the CTA style and the visual style.
Describe techniques only. Do not quote the video's words or repeat its claims.

Pacing: {pacing}

Transcript:
{transcript}
"""


def fetch(ref, folder):
    """Return a local file. Downloads it first if ref is a URL."""
    if not ref.startswith("http"):
        if not Path(ref).is_file():
            raise SystemExit(f"Reference video not found: {ref}")
        return Path(ref)
    folder.mkdir(parents=True, exist_ok=True)
    options = {
        "format": "bv*[height<=720]+ba/b[height<=720]/bv*+ba/b",
        "merge_output_format": "mp4",
        "outtmpl": str(folder / "%(id)s.%(ext)s"),
        "ffmpeg_location": FFMPEG,
        "noplaylist": True,
        "quiet": True,
        "js_runtimes": {"deno": {}, "node": {}},  # YouTube needs one of these
    }
    with yt_dlp.YoutubeDL(options) as downloader:
        info = downloader.extract_info(ref, download=True)
    return Path(info["requested_downloads"][0]["filepath"])


def measure(video):
    """Return (pacing numbers, has_audio). A "cut" is a big change between two frames."""
    log = subprocess.run(
        [FFMPEG, "-hide_banner", "-i", str(video), "-an",
         "-vf", "select='gt(scene,0.3)',showinfo", "-f", "null", "-"],
        capture_output=True, text=True, errors="replace").stderr
    found = re.search(r"Duration: (\d+):(\d+):([\d.]+)", log)
    if not found:
        raise SystemExit(f"ffmpeg could not read {video}")
    hours, minutes, seconds = found.groups()
    duration = int(hours) * 3600 + int(minutes) * 60 + float(seconds)
    cuts = len(re.findall(r"pts_time:", log))
    pacing = {
        "duration_seconds": round(duration, 1),
        "cuts": cuts,
        "cuts_per_second": round(cuts / duration, 2),
        "avg_shot_seconds": round(duration / (cuts + 1), 2),
    }
    return pacing, "Audio:" in log


def key_frames(video, duration, folder):
    """Two frames from the hook, then six spread over the whole video."""
    folder.mkdir(parents=True, exist_ok=True)
    times = sorted(t for t in [0.1, 1.5] + [duration * (i + 0.5) / 6 for i in range(6)]
                   if t < duration)
    frames = []
    for i, t in enumerate(times):
        path = folder / f"frame{i}.jpg"
        subprocess.run(
            [FFMPEG, "-loglevel", "error", "-y", "-ss", f"{t:.2f}", "-i", str(video),
             "-frames:v", "1", "-vf", "scale=360:-2", str(path)], check=True)
        if path.exists():
            frames.append((t, path))
    return frames


def transcribe(video):
    segments, _ = whisper().transcribe(str(video), vad_filter=True)
    return "\n".join(f"[{s.start:.1f}-{s.end:.1f}] {s.text.strip()}" for s in segments)


def analyze_reference(ref, reference_dir, output_dir):
    video = fetch(ref, reference_dir)
    cache = output_dir / f"style_{video.stem}.json"
    if cache.exists():
        print(f"  using cached {cache.name}")
        return json.loads(cache.read_text(encoding="utf-8"))

    pacing, has_audio = measure(video)
    if not has_key():
        print("  no GEMINI_API_KEY: copying the pacing only, not the hook or tone")
        return {**DEFAULT_STYLE, **pacing}

    transcript = (transcribe(video) if has_audio else "") or "(no speech)"
    contents = [PROMPT.format(pacing=json.dumps(pacing), transcript=transcript)]
    for t, path in key_frames(video, pacing["duration_seconds"], output_dir / "tmp" / video.stem):
        contents += [f"Frame at {t:.1f}s:",
                     types.Part.from_bytes(data=path.read_bytes(), mime_type="image/jpeg")]

    style = {"source": video.name, **ask_json(contents, StyleGuide), **pacing}
    output_dir.mkdir(parents=True, exist_ok=True)
    cache.write_text(json.dumps(style, ensure_ascii=False, indent=2), encoding="utf-8")
    return style
