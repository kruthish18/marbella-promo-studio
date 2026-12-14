"""Make a promo video for one event.

python main.py --event events/robotics.json --ref reference/x.mp4 --lang en
"""
import argparse
import json
from pathlib import Path

from dotenv import load_dotenv

from src.captions import make_captions
from src.event import load_event
from src.reference import DEFAULT_STYLE, analyze_reference
from src.script_writer import script_lines, unknown_numbers, write_script
from src.video import build_video
from src.voiceover import make_voiceover

ROOT = Path(__file__).resolve().parent
OUTPUT = ROOT / "output"


def save_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def parse_args():
    parser = argparse.ArgumentParser(description="Make a vertical promo video for one event.")
    parser.add_argument("--event", required=True, help="event JSON file")
    parser.add_argument("--ref", help="reference short video: a file or a URL")
    parser.add_argument("--lang", choices=["en", "zh"], default="en")
    parser.add_argument("--script", help="use this script JSON instead of asking Gemini")
    parser.add_argument("--music", help="background music file (played quietly)")
    return parser.parse_args()


def main():
    args = parse_args()
    load_dotenv(ROOT / ".env")
    name = f"{Path(args.event).stem}_{args.lang}"

    print("1/6 Loading event")
    event = load_event(args.event, args.lang)

    print("2/6 Studying the reference video")
    style = DEFAULT_STYLE
    if args.ref:
        style = analyze_reference(args.ref, ROOT / "reference", OUTPUT)
    save_json(OUTPUT / f"{name}_style.json", style)

    print("3/6 Writing the script")
    if args.script:
        script = json.loads(Path(args.script).read_text(encoding="utf-8"))
    else:
        script = write_script(event, style, args.lang)
    save_json(OUTPUT / f"{name}_script.json", script)
    if extra := unknown_numbers(script, event):
        print(f"  CHECK THE SCRIPT: these numbers are not in the event file: {', '.join(extra)}")

    print("4/6 Recording the voiceover")
    lines = script_lines(script)
    audio = make_voiceover(lines, args.lang, OUTPUT / "tmp" / name)

    print("5/6 Timing the captions")
    segments = [
        {"audio": path, "duration": seconds,
         "captions": make_captions(line, path, args.lang, seconds)}
        for line, (path, seconds) in zip(lines, audio)
    ]

    print("6/6 Building the video")
    shot_seconds = min(4.0, max(1.2, style["avg_shot_seconds"]))
    out = OUTPUT / f"{name}.mp4"
    total = build_video(event, segments, out, args.lang, shot_seconds, args.music)
    print(f"Done: {out} ({total:.1f}s)")
    if not 20 <= total <= 30:
        print("  Note: aim for 20-30s. Edit the script JSON and rerun with --script.")


if __name__ == "__main__":
    main()
