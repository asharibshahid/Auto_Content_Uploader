from __future__ import annotations
from pathlib import Path
from loguru import logger
import os, random, json

# --- Local fast captions (no network) ---
GENERIC = ["#viral","#reels","#trending","#explore","#shorts","#fyp","#content","#creator","#motivation","#growth"]
NICHE   = ["#islamic","#deen","#quran","#sabr","#tawakkul","#reminder","#ummah","#faith","#hope","#mindset"]

def _local_caps(niche:list[str], max_tags:int):
    ru_hooks = [
        "Sun lo—ye 30 sec soch badal denge. 👀",
        "Sach bolo, yeh point miss hua to regret hoga.",
        "Aaj seekh lo, kal kaam ayega."
    ]
    en_hooks = [
        "Stop scrolling—30s that hit hard.",
        "No fluff. Just value.",
        "This will make you think."
    ]
    ru = random.choice(ru_hooks) + " Aap kya sochte ho?"
    en = random.choice(en_hooks) + " What do you think?"
    tags = list(dict.fromkeys( random.sample(GENERIC, min(10,len(GENERIC))) + random.sample(NICHE, min(10,len(NICHE))) ))
    return ru, en, tags[:max_tags]

def build_assets(jobs: list[dict], niche: list[str], max_tags: int = 20, fast_local: bool | None = None) -> list[dict]:
    # config flag via orchestrator
    use_local = bool(fast_local or os.getenv("CAPTIONS_FAST_LOCAL") == "1")
    model = None
    if not use_local:
        try:
            import google.generativeai as genai
            genai.configure(api_key=os.getenv("GEMINI_API_KEY"))
            model = genai.GenerativeModel("gemini-2.5-flash")
        except Exception as e:
            logger.warning(f"Gemini init failed → using local captions. ({e})")
            use_local = True

    for job in jobs:
        if "download_path" not in job:
            continue

        if use_local:
            ru,en,tags = _local_caps(niche, max_tags)
            job["assets"] = {"caption_ru": ru, "caption_en": en, "hashtags": tags}
            continue

        # Network mode with timeout + hard fallback
        try:
            prompt = (
                "Return JSON with keys: caption_ru, caption_en, hashtags (20).\n"
                "caption_ru: Roman Urdu 110–160 chars, hook+CTA, light emoji.\n"
                "caption_en: English 110–160 chars, hook+CTA.\n"
                f"hashtags: 20 mix trending+evergreen in niche: {', '.join(niche)}.\n"
                "Keep platform-safe. No misquotes."
            )
            # 8s timeout
            resp = model.generate_content(prompt, request_options={"timeout": 8})
            text = resp.text or "{}"
            import re
            m = re.search(r"\{.*\}", text, re.S)
            data = json.loads(m.group(0)) if m else {}
            ru = data.get("caption_ru"); en = data.get("caption_en"); tags = data.get("hashtags") or []
            if not ru or not en:
                raise ValueError("parse_fail")
            if not tags:
                _,_,tags = _local_caps(niche, max_tags)
            job["assets"] = {"caption_ru": ru, "caption_en": en, "hashtags": tags[:max_tags]}
        except Exception as e:
            logger.warning(f"Gemini timeout/parse → local captions. ({e})")
            ru,en,tags = _local_caps(niche, max_tags)
            job["assets"] = {"caption_ru": ru, "caption_en": en, "hashtags": tags}
    return jobs
