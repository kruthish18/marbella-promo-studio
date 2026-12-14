"""Step 5: time the captions with faster-whisper word timestamps.

The caption TEXT comes from our script, so names and prices are never misheard.
Whisper only tells us WHEN each part is spoken.
"""
import os
import re
from difflib import SequenceMatcher
from functools import lru_cache

import numpy as np
from faster_whisper import WhisperModel


@lru_cache
def whisper():
    """Load the local model once. It downloads on first use."""
    return WhisperModel(os.getenv("WHISPER_MODEL", "base"), device="cpu", compute_type="int8")


def _width(text):
    """Latin letters are about half as wide as Chinese characters."""
    return sum(0.5 if c.isascii() else 1 for c in text)


def _balance(words, joiner, limit, size):
    """Split words near the middle until every piece is short enough."""
    text = joiner.join(words).strip()
    if size(text) <= limit or len(words) < 2:
        return [text]
    middle = min(range(1, len(words)),
                 key=lambda i: abs(size(joiner.join(words[:i])) - size(text) / 2))
    return (_balance(words[:middle], joiner, limit, size)
            + _balance(words[middle:], joiner, limit, size))


def split_text(text, lang):
    """Cut a script line into caption-sized chunks, at punctuation when possible."""
    if lang == "en":
        phrases = re.split(r"(?<=[.!?,;:])(?<!Dr\.)\s+", text)
        return [chunk for p in phrases if p for chunk in _balance(p.split(), " ", 26, len)]

    # Chinese has no spaces, so join short phrases and avoid cutting inside them.
    lines = [""]
    for phrase in re.split(r"(?<=[。！？，；：、!?])|(?<=,)(?!\d)", text):
        sentence_ended = lines[-1].endswith(tuple("。！？!?"))
        if lines[-1] and (sentence_ended or _width(lines[-1] + phrase) > 13):
            lines.append("")
        lines[-1] += phrase
    return [chunk for line in lines if line
            for chunk in _balance(re.findall(r"[A-Za-z0-9$.,:'\-–]+\s*|.", line), "", 13, _width)]


def _letters(text):
    return "".join(c for c in text.lower() if c.isalnum())


def _heard_letters(audio_path, lang):
    """Yield (letter, start_time) for everything Whisper hears."""
    hint = "以下是普通话的句子。" if lang == "zh" else None
    segments, _ = whisper().transcribe(
        str(audio_path), language=lang, word_timestamps=True, initial_prompt=hint)
    for segment in segments:
        for word in segment.words:
            letters = _letters(word.word)
            step = (word.end - word.start) / max(len(letters), 1)
            for i, letter in enumerate(letters):
                yield letter, word.start + i * step


def make_captions(text, audio_path, lang, duration):
    """Return [{"text", "start", "end"}] for one voiceover file."""
    chunks = [c for c in split_text(text, lang) if _letters(c)]
    script = "".join(_letters(c) for c in chunks)
    heard = list(_heard_letters(audio_path, lang))

    # Match script letters to heard letters, then estimate the ones that did not match.
    matcher = SequenceMatcher(None, script, "".join(h[0] for h in heard), autojunk=False)
    matched = {a + i: heard[b + i][1]
               for a, b, size in matcher.get_matching_blocks() for i in range(size)}
    times = np.interp(np.arange(len(script)),
                      [-1, *matched, len(script)], [0, *matched.values(), duration])

    starts, position = [], 0
    for chunk in chunks:
        starts.append(float(times[position]))
        position += len(_letters(chunk))
    starts[0] = 0.0
    return [{"text": chunk, "start": start, "end": end}
            for chunk, start, end in zip(chunks, starts, starts[1:] + [duration])]
