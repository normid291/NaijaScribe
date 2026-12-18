"""
LLM cleanup + content stage.

This is the *agent* part of NaijaScribe and the part judges score under
"Building with AI agents". It takes the raw Tok234 transcript (lower-case, no
punctuation, misspelled names/numbers, shaky tone marks) and returns:

  * cleaned, punctuated, correctly-cased text in the source language
  * a faithful English translation (always) + a translation into the requested
    target language (any language, including English -> local)
  * platform-specific social captions + hashtags (TikTok, Instagram, YouTube,
    X, WhatsApp Status)
  * a 7-day, platform-aware posting plan (JSON)

Keep a note of the prompts you try and what the model gets wrong — that goes in
docs/BUILD_LOG.md.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field

from . import config

SYSTEM = """You are NaijaScribe, an assistant that helps Nigerian creators.
You receive an automatic speech transcript in a Nigerian language. The
transcript has NO punctuation and NO capital letters, and the speech recogniser
often misspells names, numbers and tone marks.

Do not invent content. Only fix what is clearly an error of transcription.
If you are unsure of a word, keep it as close to the original as possible.
Correct a mangled proper noun (a public figure, place or brand) when the
surrounding context makes the intended word clear.
Preserve code-switching: if the speaker mixes English and another language,
keep the mix — do not translate the English part."""

# Ask for strict JSON so we can parse reliably.
USER_TEMPLATE = """Language: {lang_line}
Target translation language: {target_language} ({target_code})

Raw transcript:
\"\"\"{raw}\"\"\"

Return ONLY valid JSON with this exact shape:
{{
  "cleaned": "<the transcript, punctuated and correctly cased, with tone marks restored where you are confident>",
  "detected_language": "<one of: Yoruba, Hausa, Igbo, Nigerian Pidgin, Nigerian English, English>",
  "english": "<a faithful English translation (if the source is English, the cleaned English text)>",
  "translation": "<faithful translation into {target_language}; if {target_language} is English this is the same as 'english'>",
  "translation_language": "{target_language}",
  "translations": {{
    "en": "<faithful English translation>",
    "ha": "<faithful Hausa translation>",
    "yo": "<faithful Yoruba translation>",
    "ig": "<faithful Igbo translation>",
    "pcm": "<faithful Nigerian Pidgin translation>"
  }},
  "caption": "<a 1-2 sentence social-media caption in the same language as the transcript, emoji optional>",
  "hashtags": ["<#tag1>", "<#tag2>", "<#tag3>"],
  "captions": {{
    "tiktok": {{"caption": "<short punchy hook-first caption for TikTok, same language as transcript>", "hashtags": ["<#tag>", "<#tag>", "<#tag>"]}},
    "instagram": {{"caption": "<engaging Instagram caption, 1-2 sentences, emoji optional>", "hashtags": ["<#tag>", "<#tag>", "<#tag>", "<#tag>"]}},
    "youtube": {{"caption": "<YouTube Shorts title/description line, clear and searchable>", "hashtags": ["<#tag>", "<#tag>", "<#tag>"]}},
    "x": {{"caption": "<X/Twitter post, at most 240 characters including hashtags>", "hashtags": ["<#tag>", "<#tag>"]}},
    "whatsapp": {{"caption": "<short WhatsApp Status / broadcast caption that reads naturally in chat>", "hashtags": ["<#tag>", "<#tag>"]}}
  }},
  "calendar": [
    {{"day": "Mon", "platform": "<TikTok|Instagram|YouTube|X|WhatsApp>", "format": "<short video|carousel|story|text post|voice note>", "post": "<what to post that day, grounded in this transcript>"}},
    {{"day": "Tue", "platform": "<...>", "format": "<...>", "post": "<...>"}},
    {{"day": "Wed", "platform": "<...>", "format": "<...>", "post": "<...>"}},
    {{"day": "Thu", "platform": "<...>", "format": "<...>", "post": "<...>"}},
    {{"day": "Fri", "platform": "<...>", "format": "<...>", "post": "<...>"}},
    {{"day": "Sat", "platform": "<...>", "format": "<...>", "post": "<...>"}},
    {{"day": "Sun", "platform": "<...>", "format": "<...>", "post": "<...>"}}
  ]
}}

Rules:
- Use the speaker's language for captions/hashtags unless the content is English.
- Each platform caption must fit that platform's style and length, and must be
  genuinely different from the other platforms (do not paste the same sentence
  everywhere — vary the hook, wording and structure).
- For Nupe, give your best effort; keep names and loanwords untranslated. If a
  word has no confident Nupe equivalent, keep it in the source language."""

PLATFORMS = ("tiktok", "instagram", "youtube", "x", "whatsapp")
PLATFORM_LABELS = {
    "tiktok": "TikTok",
    "instagram": "Instagram",
    "youtube": "YouTube Shorts",
    "x": "X (Twitter)",
    "whatsapp": "WhatsApp Status",
}


@dataclass
class Result:
    raw: str
    cleaned: str = ""
    detected_language: str = ""
    english: str = ""
    translation: str = ""
    translation_language: str = "English"
    translations: dict = field(default_factory=dict)
    caption: str = ""
    hashtags: list[str] = field(default_factory=list)
    platforms: dict = field(default_factory=dict)
    calendar: list[dict] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "raw": self.raw,
            "cleaned": self.cleaned,
            "detected_language": self.detected_language,
            "english": self.english,
            "translation": self.translation,
            "translation_language": self.translation_language,
            "translations": self.translations,
            "caption": self.caption,
            "hashtags": self.hashtags,
            "platforms": self.platforms,
            "calendar": self.calendar,
        }


def _client():
    from openai import OpenAI

    if not config.LLM_API_KEY:
        raise RuntimeError(
            "LLM_API_KEY is not set. Copy .env.example to .env and add your key, "
            "or run with --mock."
        )
    # Retry transient connection errors (hackathon Wi-Fi can drop DNS).
    return OpenAI(
        api_key=config.LLM_API_KEY,
        base_url=config.LLM_BASE_URL,
        max_retries=4,
        timeout=60.0,
    )


def _mock(raw: str, lang: str, target_lang: str = "en") -> Result:
    """Offline fallback — canned output so the demo never shows an empty screen."""
    target_name = config.TRANSLATION_TARGETS.get(target_lang, "English")
    en = ("Please remind me to call Mum by six o'clock. "
          "We'll do the market run tomorrow morning.")
    platforms = {
        "tiktok": {
            "caption": "POV: you need to call Mama by 6 — reminder set! 🛒",
            "hashtags": ["#NaijaTikTok", "#Pidgin", "#Relatable"],
        },
        "instagram": {
            "caption": "Morning plans don set! Market run tomorrow — no excuse. 🛒✨",
            "hashtags": ["#NaijaScribe", "#IlorinCreators", "#NaijaCreator", "#Pidgin"],
        },
        "youtube": {
            "caption": "Morning reminder: call Mama by six + market run tomorrow | Pidgin Shorts",
            "hashtags": ["#Shorts", "#Pidgin", "#NaijaCreator"],
        },
        "x": {
            "caption": "Reminder: call Mama by 6. Market run tomorrow morning. 🛒 #NaijaScribe #Pidgin",
            "hashtags": ["#NaijaScribe", "#Pidgin"],
        },
        "whatsapp": {
            "caption": "Abeg no forget — call Mama by six o'clock, market run tomorrow morning.",
            "hashtags": ["#NaijaScribe", "#Ilorin"],
        },
    }
    calendar = [
        {"day": "Mon", "platform": "TikTok", "format": "short video",
         "post": "Hook: 'POV: you need to call Mama by 6' — voice note + on-screen captions"},
        {"day": "Tue", "platform": "Instagram", "format": "carousel",
         "post": "Slides breaking down the morning reminder (dual-language captions)"},
        {"day": "Wed", "platform": "X", "format": "text post",
         "post": "Poll: what time do you usually call family? Quote the clip"},
        {"day": "Thu", "platform": "WhatsApp", "format": "voice note",
         "post": "Short status/broadcast to followers with the cleaned captions"},
        {"day": "Fri", "platform": "YouTube", "format": "short video",
         "post": "Full clip with dual subtitles — locked in for the market run"},
        {"day": "Sat", "platform": "TikTok", "format": "short video",
         "post": "Best reaction / follow-up from market day"},
        {"day": "Sun", "platform": "Instagram", "format": "story",
         "post": "Recap + next week's teaser"},
    ]
    translations = {
        "en": en,
        "ha": f"[mock Hausa translation] {en}",
        "yo": f"[mock Yoruba translation] {en}",
        "ig": f"[mock Igbo translation] {en}",
        "pcm": "Abeg, remind me make I call Mama by six o'clock. "
               "We go do the market run tomorrow morning.",
    }
    if target_lang != "en":
        translations[target_lang] = f"[mock {target_name} translation] {en}"
    return Result(
        raw=raw,
        cleaned="Abeg, remind me make I call Mama by six o'clock. "
                "We go do the market run tomorrow morning.",
        detected_language="Nigerian Pidgin",
        english=en,
        translation=(en if target_lang == "en"
                     else f"[mock {target_name} translation] {en}"),
        translation_language=target_name,
        translations=translations,
        caption=platforms["instagram"]["caption"],
        hashtags=platforms["instagram"]["hashtags"],
        platforms=platforms,
        calendar=calendar,
    )


def cleanup_result(raw: str, lang: str = "yo", mock: bool = False,
                   target_lang: str = "en") -> Result:
    """Run the LLM cleanup stage. Returns a structured Result."""
    if mock or not config.LLM_API_KEY:
        return _mock(raw, lang, target_lang)

    if lang in config.LANGUAGE_NAMES:
        lang_line = f"{config.LANGUAGE_NAMES[lang]} ({lang})"
    else:
        # auto-detect: the ASR language tag is unreliable (e.g. Hausa -> en)
        lang_line = ("unknown — detect from the transcript "
                     "(Yoruba, Hausa, Igbo, Nigerian Pidgin or Nigerian English)")
    target_name = config.TRANSLATION_TARGETS.get(target_lang, "English")
    user = USER_TEMPLATE.format(
        lang_line=lang_line,
        raw=raw,
        target_language=target_name,
        target_code=target_lang,
    )

    resp = _client().chat.completions.create(
        model=config.LLM_MODEL,
        messages=[
            {"role": "system", "content": SYSTEM},
            {"role": "user", "content": user},
        ],
        temperature=0.3,
        response_format={"type": "json_object"},
    )
    data = json.loads(resp.choices[0].message.content)

    raw_platforms = data.get("captions") or {}
    platforms: dict = {}
    for key in PLATFORMS:
        item = raw_platforms.get(key)
        if isinstance(item, dict):
            platforms[key] = {
                "caption": str(item.get("caption", "")).strip(),
                "hashtags": list(item.get("hashtags") or []),
            }
        elif isinstance(item, str):
            platforms[key] = {"caption": item.strip(), "hashtags": []}

    english = data.get("english", "")
    translation = data.get("translation", "") or (
        english if target_lang == "en" else ""
    )
    raw_translations = data.get("translations") or {}
    translations = {}
    if isinstance(raw_translations, dict):
        translations = {str(k): str(v).strip() for k, v in raw_translations.items() if v}
    if english:
        translations.setdefault("en", english)
    if translation:
        translations[target_lang] = translation
    return Result(
        raw=raw,
        cleaned=data.get("cleaned", ""),
        detected_language=data.get("detected_language", ""),
        english=english,
        translation=translation,
        translation_language=data.get("translation_language", target_name),
        translations=translations,
        caption=data.get("caption", "") or platforms.get("instagram", {}).get("caption", ""),
        hashtags=data.get("hashtags", []) or platforms.get("instagram", {}).get("hashtags", []),
        platforms=platforms,
        calendar=data.get("calendar", []),
    )
