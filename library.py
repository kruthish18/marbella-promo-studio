"""Build a photo library from Wikimedia Commons (public domain and CC0 only).

python library.py search "robot arm"
python library.py add robotics "File:Mecanum Wheel Robot with an Arm.jpg"
"""
import io
import json
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

from PIL import Image

LIBRARY = Path(__file__).resolve().parent / "events" / "library"
CREDITS = LIBRARY / "credits.json"
HEADERS = {"User-Agent": "marbella-promo-studio/0.1 (portfolio demo)"}
FREE = ("cc0", "public domain")  # no attribution rules to follow


def download(url):
    for wait in (15, 45, 90, None):
        try:
            request = urllib.request.Request(url, headers=HEADERS)
            with urllib.request.urlopen(request, timeout=60) as response:
                return response.read()
        except urllib.error.HTTPError as error:
            if error.code != 429 or wait is None:
                raise
            print(f"  Wikimedia asked us to slow down, waiting {wait}s")
            time.sleep(wait)


def commons(**params):
    params = {"action": "query", "format": "json", "prop": "imageinfo",
              "iiprop": "url|size|extmetadata", "iiurlwidth": 3840, **params}
    url = "https://commons.wikimedia.org/w/api.php?" + urllib.parse.urlencode(params)
    pages = json.loads(download(url)).get("query", {}).get("pages", {}).values()
    return sorted(pages, key=lambda page: page.get("index", 0))


def meta(info, key):
    return re.sub(r"<[^>]+>", "", info["extmetadata"].get(key, {}).get("value", "")).strip()


def search(query):
    for page in commons(generator="search", gsrnamespace=6, gsrlimit=15,
                        gsrsearch=f"{query} filetype:bitmap haslicense:unrestricted filew:>2400"):
        info = page["imageinfo"][0]
        licence = meta(info, "LicenseShortName")
        if licence.lower().startswith(FREE):
            print(f"{page['title']}\n    {info['width']}x{info['height']}, {licence}, "
                  f"{info['descriptionurl']}")


def add(topic, title):
    pages = commons(titles=title)
    if not pages or "imageinfo" not in pages[0]:
        raise SystemExit(f"Not found: {title}")
    info = pages[0]["imageinfo"][0]
    licence = meta(info, "LicenseShortName")
    if not licence.lower().startswith(FREE):
        raise SystemExit(f"Skipped: the licence is {licence or 'unknown'}, not CC0 or public domain")

    image = Image.open(io.BytesIO(download(info.get("thumburl") or info["url"]))).convert("RGB")
    image.thumbnail((3000, 1920))  # enough for a full 1080x1920 frame
    slug = re.sub(r"[^a-z0-9]+", "-", title.removeprefix("File:").rsplit(".", 1)[0].lower())
    name = slug.strip("-")[:40].strip("-")
    credits = json.loads(CREDITS.read_text(encoding="utf-8")) if CREDITS.exists() else {}
    path, number = LIBRARY / topic / f"{name}.jpg", 2
    while path.exists() and credits.get(f"{topic}/{path.name}", {}).get("title") != title:
        path, number = LIBRARY / topic / f"{name}-{number}.jpg", number + 1
    path.parent.mkdir(parents=True, exist_ok=True)
    image.save(path, quality=82)

    credits[f"{topic}/{path.name}"] = {
        "title": title, "source": info["descriptionurl"],
        "licence": licence, "author": meta(info, "Artist")}
    CREDITS.write_text(json.dumps(credits, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f'Saved. Add to your event file: "library/{topic}/{path.name}"')


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "search":
        search(sys.argv[2])
    elif len(sys.argv) == 4 and sys.argv[1] == "add":
        add(sys.argv[2], sys.argv[3])
    else:
        raise SystemExit(__doc__)
