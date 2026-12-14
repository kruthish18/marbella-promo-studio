"""Step 4: turn each script line into an mp3 with edge-tts (free)."""
import asyncio
import math

import edge_tts
from moviepy import AudioFileClip

VOICES = {"en": "en-US-AriaNeural", "zh": "zh-CN-XiaoxiaoNeural"}
MAX_SPEECH_SECONDS = 27.5  # leaves room for the end card inside 30 seconds


def _speak(text, lang, path, rate):
    asyncio.run(edge_tts.Communicate(text, VOICES[lang], rate=rate).save(str(path)))


def _duration(path):
    with AudioFileClip(str(path)) as clip:
        return clip.duration


def make_voiceover(lines, lang, folder):
    """Return [(mp3_path, seconds)], one per line. Speeds up if the total is too long."""
    folder.mkdir(parents=True, exist_ok=True)
    paths = [folder / f"line{i}.mp3" for i in range(len(lines))]

    def render(rate):
        for line, path in zip(lines, paths):
            _speak(line, lang, path, rate)
        return [(path, _duration(path)) for path in paths]

    audio = render("+0%")
    total = sum(seconds for _, seconds in audio)
    if total > MAX_SPEECH_SECONDS:
        speedup = math.ceil((total / MAX_SPEECH_SECONDS - 1) * 100) + 2
        print(f"  voiceover is {total:.1f}s, speaking {speedup}% faster")
        audio = render(f"+{speedup}%")
    return audio
