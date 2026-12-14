"""Step 3: Gemini turns event facts + style guide into a voiceover script."""
import json
import re

from pydantic import BaseModel, Field

from .gemini import ask_json


class Script(BaseModel):
    hook: str
    selling_points: list[str] = Field(min_length=3, max_length=3)
    cta: str


LANGUAGES = {
    "en": {
        "name": "English",
        "hook": "at most 9 words",
        "total": "55 to 65 words for the whole script",
    },
    "zh": {
        "name": "Simplified Chinese (Mandarin). Use short clauses separated by punctuation, "
                "at most 14 characters per clause",
        "hook": "at most 14 characters",
        "total": "90 to 115 Chinese characters for the whole script",
    },
}

PROMPT = """You write the voiceover for a 20-30 second vertical promo video.

STYLE GUIDE, taken from a successful short video. Follow its structure, hook type,
tone and CTA style. Never copy its words, topic or claims.
{style}

EVENT FACTS. These are the only facts you may use.
{facts}

Rules:
- Write in {language}.
- hook: one line, about 3 seconds ({hook}).
- selling_points: exactly 3, one short sentence each.
- cta: {cta}
- Length: {total}.
- Every claim must come from EVENT FACTS. If a fact is not listed, leave it out.
- Do not add benefits, feelings, seasons, outcomes, deadlines, discounts or scarcity
  that are not written there.
- Write dates and prices with digits. No emojis, no hashtags.
"""


def write_script(event, style, lang):
    facts = {k: v for k, v in event.items() if k != "images"}
    if event.get("register_by"):
        cta = f'say to register by {event["register_by"]}.'
    else:
        action = event.get("cta_label") or "Register now"
        cta = (f'ask viewers to act, using the idea of "{action}". '
               "No registration deadline is known, so do not state one.")
    rules = LANGUAGES[lang]
    prompt = PROMPT.format(
        style=json.dumps(style, ensure_ascii=False, indent=1),
        facts=json.dumps(facts, ensure_ascii=False, indent=1),
        language=rules["name"], hook=rules["hook"], total=rules["total"], cta=cta)
    return ask_json([prompt], Script)


def script_lines(script):
    return [script["hook"], *script["selling_points"], script["cta"]]


def unknown_numbers(script, event):
    """Numbers in the script that are not in the event facts (possible made-up claims)."""
    facts = {k: v for k, v in event.items() if k != "images"}
    known = set(re.findall(r"\d+", json.dumps(facts, ensure_ascii=False).replace(",", "")))
    said = re.findall(r"\d+", " ".join(script_lines(script)).replace(",", ""))
    return sorted(set(said) - known)
