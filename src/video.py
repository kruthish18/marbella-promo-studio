"""Step 6: images + voiceover + captions + end card -> 1080x1920 mp4."""
import os
import re
from pathlib import Path

import numpy as np
from moviepy import AudioFileClip, CompositeAudioClip, VideoClip, afx
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont, ImageOps

W, H, FPS = 1080, 1920, 30
CANVAS = (int(W * 1.2), int(H * 1.2))  # drawn 20% bigger so zooming stays sharp
ZOOM = 0.08
ACCENT = (64, 224, 208)
GAP = 0.1  # pause between script lines

FONTS = {  # (file, face number inside the file): macOS, Linux, Windows
    "en": [
        ("/System/Library/Fonts/Supplemental/Arial Bold.ttf", 0),
        ("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 0),
        ("C:/Windows/Fonts/arialbd.ttf", 0),
    ],
    "zh": [
        ("/System/Library/Fonts/Hiragino Sans GB.ttc", 2),  # bold, Simplified
        ("/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc", 2),
        ("C:/Windows/Fonts/msyhbd.ttc", 0),
    ],
}


def load_font(size, lang):
    for path, face in [(os.getenv("FONT_PATH"), 0), *FONTS[lang]]:
        if path and Path(path).exists():
            return ImageFont.truetype(path, size, index=face)
    raise SystemExit("No font found. Set FONT_PATH in .env to a .ttf or .ttc file.")


# ---------- text ----------

def wrap(text, font, max_width):
    """English wraps between words. Chinese wraps between any two characters."""
    lines, line = [], ""
    for token in re.findall(r"[A-Za-z0-9$&'.,:+\-–—!?]+|\s+|.", text):
        too_wide = font.getlength(line + token) > max_width
        if line and too_wide and not token.isspace() and token not in "，。！？、：；/":
            lines.append(line.strip())
            line = token
        else:
            line += token
    return lines + [line.strip()] if line.strip() else lines


def draw_text(draw, text, y, size, lang, fill="white", stroke=0):
    """Draw centred, wrapped text starting at y. Returns the y below it."""
    font = load_font(size, lang)
    for line in wrap(text, font, W - 140):
        draw.text((W / 2, y), line, font=font, fill=fill, anchor="ma",
                  stroke_width=stroke, stroke_fill="black")
        y += int(size * 1.25)
    return y


def blank_layer():
    return Image.new("RGBA", (W, H), (0, 0, 0, 0))


def header_layer(event, lang):
    """Title and date at the top of the video."""
    layer = blank_layer()
    shade = Image.linear_gradient("L").rotate(180).resize((W, 640))  # dark -> clear
    layer.paste((0, 0, 0, 255), (0, 0), shade.point(lambda p: int(p * 0.8)))
    draw = ImageDraw.Draw(layer)
    y = draw_text(draw, event["title"], 190, 70, lang, stroke=3)
    y = draw_text(draw, event["date"], y + 16, 48, lang, fill=ACCENT, stroke=3)
    draw_text(draw, event["location"], y, 42, lang, stroke=3)
    return layer


def end_card_layer(event, lang):
    """Full screen card with the facts and the call to action."""
    layer = Image.new("RGBA", (W, H), (4, 16, 28, 205))
    draw = ImageDraw.Draw(layer)
    y = draw_text(draw, event["title"], 300, 72, lang)
    y = draw_text(draw, event["date"], y + 50, 52, lang, fill=ACCENT)
    y = draw_text(draw, event["time"], y + 8, 46, lang)
    y = draw_text(draw, event["location"], y + 8, 46, lang)
    y = draw_text(draw, event["price"], y + 40, 54, lang)
    y = draw_text(draw, event["audience"], y + 8, 42, lang)

    label = event.get("cta_label") or ("立即报名" if lang == "zh" else "Register now")
    font = load_font(60, lang)
    half = font.getlength(label) / 2 + 70
    draw.rounded_rectangle((W / 2 - half, y + 60, W / 2 + half, y + 190), radius=65, fill=ACCENT)
    draw.text((W / 2, y + 125), label, font=font, fill=(4, 16, 28), anchor="mm")

    url = event["register_url"].removeprefix("https://")
    draw_text(draw, url, y + 230, 34, lang)
    return layer


def caption_layer(text, y, lang):
    layer = blank_layer()
    draw_text(ImageDraw.Draw(layer), text, y, 66, lang, stroke=7)
    return layer


# ---------- images ----------

def tag_layer(lang):
    """Shown on library photos, so nobody takes them for pictures of the real event."""
    layer = blank_layer()
    label = "示意图" if lang == "zh" else "Illustrative photo"
    draw_text(ImageDraw.Draw(layer), label, 520, 40, lang, stroke=4)
    return layer


def make_view(path):
    """Turn one photo into one 9:16 background."""
    image = ImageOps.exif_transpose(Image.open(path)).convert("RGB")
    if image.width / image.height < 0.75 or image.height >= 1500:  # tall or big: fill the screen
        return ImageOps.fit(image, CANVAS, Image.LANCZOS)

    # small photo: show all of it on a blurred copy of itself
    backdrop = ImageOps.fit(image, CANVAS).filter(ImageFilter.GaussianBlur(45))
    view = ImageEnhance.Brightness(backdrop).enhance(0.45)
    front = ImageOps.contain(image, (CANVAS[0], int(CANVAS[1] * 0.6)), Image.LANCZOS)
    view.paste(front, ((CANVAS[0] - front.width) // 2, (CANVAS[1] - front.height) // 2))
    return view


def plan_shots(starts, total, shot_seconds, photo_count):
    """Return [(start, end)] with one photo per shot, so no photo is shown twice.
    Cuts follow the script lines. If photos run short, shots just last longer."""
    bounds = starts + [total]
    lengths = [end - start for start, end in zip(bounds, bounds[1:])]
    counts = [max(1, round(length / shot_seconds)) for length in lengths]
    if len(counts) > photo_count:  # fewer photos than script lines
        bounds, lengths, counts = [0, total], [total], [photo_count]
    while sum(counts) > photo_count:  # drop a cut from the line with the quickest cuts
        i = min((i for i, count in enumerate(counts) if count > 1),
                key=lambda i: lengths[i] / counts[i])
        counts[i] -= 1
    return [(start + n * length / count, start + (n + 1) * length / count)
            for start, length, count in zip(bounds, lengths, counts)
            for n in range(count)]


def ken_burns(view, progress, zoom_in):
    """Slow zoom: crop a shrinking (or growing) box and scale it to the frame."""
    zoom = 1 + ZOOM * (progress if zoom_in else 1 - progress)
    w, h = view.width / zoom, view.height / zoom
    x, y = (view.width - w) / 2, (view.height - h) / 2
    return view.resize((W, H), Image.BILINEAR, box=(x, y, x + w, y + h))


# ---------- video ----------

def build_video(event, segments, out_path, lang, shot_seconds=2.5, music=None):
    """segments: [{"audio": path, "duration": s, "captions": [{"text","start","end"}]}]
    Caption times are relative to their segment. The last segment is the CTA."""
    starts, clock = [], 0.0
    for seg in segments:
        starts.append(clock)
        clock += seg["duration"] + GAP
    # Hold the end card for 1.5s, or up to 4s if the video would be under 20s.
    total = max(clock + 1.5, min(clock + 4, 20))
    card_start = starts[-1]

    # Cut the video into short shots. The reference video decides how short.
    shots = plan_shots(starts, total, shot_seconds, len(event["images"]))
    photos = event["images"][:len(shots)]
    views = [make_view(photo) for photo in photos]
    from_library = [photo.parent.parent.name == "library" for photo in photos]

    captions = []  # (start, end, layer)
    for index, (seg, offset) in enumerate(zip(segments, starts)):
        y = 1610 if index == len(segments) - 1 else 1420
        for cap in seg["captions"]:
            captions.append((offset + cap["start"], offset + cap["end"],
                             caption_layer(cap["text"], y, lang)))

    header = header_layer(event, lang)
    tag = tag_layer(lang)
    end_card = end_card_layer(event, lang)

    def make_frame(t):
        index = next((i for i, (a, b) in enumerate(shots) if a <= t < b), len(shots) - 1)
        start, end = shots[index]
        frame = ken_burns(views[index], (t - start) / (end - start), zoom_in=index % 2 == 0)
        if from_library[index] and t < card_start:
            frame.paste(tag, (0, 0), tag)
        overlay = end_card if t >= card_start else header
        frame.paste(overlay, (0, 0), overlay)
        for cap_start, cap_end, layer in captions:
            if cap_start <= t < cap_end:
                frame.paste(layer, (0, 0), layer)
                break
        return np.asarray(frame)

    louder = [afx.MultiplyVolume(1.6)]  # edge-tts is quiet; this stays below clipping
    tracks = [AudioFileClip(str(s["audio"])).with_effects(louder).with_start(at)
              for s, at in zip(segments, starts)]
    if music:
        effects = [afx.AudioLoop(duration=total), afx.MultiplyVolume(0.08)]
        tracks.append(AudioFileClip(str(music)).with_effects(effects))
    audio = CompositeAudioClip(tracks).with_duration(total)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    VideoClip(make_frame, duration=total).with_audio(audio).write_videofile(
        str(out_path), fps=FPS, codec="libx264", audio_codec="aac",
        temp_audiofile_path=str(out_path.parent), logger=None)
    return total
