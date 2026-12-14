# marbella-promo-studio

Makes a 20–30 second vertical promo video for an event, in English or Chinese. All tools are free.

Unofficial demo, not affiliated with Marbella AI.

## Workflow

1. Read the event file.
2. Study a reference video: hook, pacing, tone, call to action.
3. Write the script from the event facts (Gemini).
4. Record the voice (edge-tts).
5. Time the captions (faster-whisper).
6. Put photos, voice and captions together (moviepy).
7. Save the video, script and style guide to `output/`.

## Run

Needs Python 3.11+.

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env    # add your free key from aistudio.google.com/apikey
```

```bash
# with a reference video (file or link)
python main.py --event events/dinner.json --ref reference/x.mp4 --lang en

# without a Gemini key, using a saved script
python main.py --event events/dinner.json --lang zh --script events/scripts/dinner_zh.json
```

Add `--music file.mp3` for quiet background music.

## Photos

Events are in `events/*.json`. Each lists its own photos.

```bash
python library.py search "robot arm"
python library.py add robotics "File:Name.jpg"
```

- Library photos are public domain or CC0, from Wikimedia Commons. Sources: [credits.json](events/library/credits.json).
- They are labelled "Illustrative photo" in the video.
- No photo is shown twice. About 12 per event is enough.
- Marbella's own photos go in `events/images/`. They are not in git.

## Demo

| Event | English | 中文 |
| --- | --- | --- |
| AI & Robotics Winter Camp | [Watch](output/robotics_en.mp4) | [观看](output/robotics_zh.mp4) |
| Marbella AI Frontier Dinner | [Watch](output/dinner_en.mp4) | [观看](output/dinner_zh.mp4) |
| Future Medicine & AI Lab Winter Camp | [Watch](output/medicine_en.mp4) | [观看](output/medicine_zh.mp4) |

## Good to know

- Dates, prices and links on screen come straight from the event file.
- `edge-tts` is unofficial. Check licensing before commercial use.
- For YouTube links, install Node 22+ or Deno.
