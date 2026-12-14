"""Step 1: load and check one event JSON file."""
import json
from pathlib import Path

REQUIRED = ["title", "date", "time", "price", "audience", "location", "register_url", "images"]


def load_event(path, lang="en"):
    """Image paths are relative to the JSON file. A "zh" block overrides fields for Chinese."""
    path = Path(path)
    event = json.loads(path.read_text(encoding="utf-8"))
    chinese = event.pop("zh", {})
    if lang == "zh":
        event.update(chinese)

    missing = [key for key in REQUIRED if not event.get(key)]
    if missing:
        raise SystemExit(f"{path}: missing {', '.join(missing)}")

    images = [path.parent / name for name in dict.fromkeys(event["images"])]
    for image in images:
        if not image.exists():
            print(f"  skipping missing image: {image}")
    event["images"] = [image for image in images if image.exists()]
    if not event["images"]:
        raise SystemExit(f"{path}: none of the images exist")
    return event
