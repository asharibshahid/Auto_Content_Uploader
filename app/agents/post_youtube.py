from __future__ import annotations
from pathlib import Path
from loguru import logger
from app.utils import make_driver, ensure_dirs, jitter, click_any, find_any
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC

def post_all_youtube(jobs: list[dict], sessions_dir: str):
    session_path = Path(sessions_dir) / "youtube"
    ensure_dirs(session_path)
    d = make_driver(session_path)
    try:
        d.get("https://studio.youtube.com/")
        WebDriverWait(d, 35).until(EC.presence_of_element_located((By.TAG_NAME, "body")))
        jitter()

        for job in jobs:
            vp = job.get("ready_path") or job.get("download_path")
            if not vp:
                continue

            # CREATE → Upload videos
            clicked = click_any(d, [
                ("XPATH", "//ytcp-button[@id='create-icon' or @id='create-icon-button']"),
                ("XPATH", "//*[text()='Create' or text()='CREATE']"),
            ], timeout=10)
            click_any(d, [
                ("XPATH", "//*[text()='Upload videos' or text()='Upload video']"),
            ], timeout=10)

            # File input
            file_input = find_any(d, [
                ("CSS_SELECTOR", "input[type='file']"),
                ("XPATH", "//input[@type='file']"),
            ], timeout=30)
            if not file_input:
                # fallback direct upload URL
                d.get("https://www.youtube.com/upload")
                file_input = find_any(d, [("XPATH","//input[@type='file']")], timeout=30)
            if not file_input:
                logger.error("YouTube: file input not found"); continue
            file_input.send_keys(str(Path(vp).resolve()))
            jitter(4,6)

            cap = job.get("assets",{})
            title = (cap.get("caption_en") or "Shorts").strip()[:95]
            desc  = f"{cap.get('caption_ru','')}\n{cap.get('caption_en','')}\n\n{' '.join(cap.get('hashtags',[]))}"

            # Title field
            title_box = find_any(d, [
                ("XPATH", "//ytcp-social-suggest-compact-editor[@label='Title']//div[@id='textbox']"),
                ("XPATH", "//div[@id='title-textarea']//div[@id='textbox']"),
            ], timeout=45)
            if title_box:
                title_box.click(); jitter()
                title_box.send_keys(title)

            # Description field
            desc_box = find_any(d, [
                ("XPATH", "//ytcp-social-suggest-compact-editor[@label='Description']//div[@id='textbox']"),
                ("XPATH", "//div[@id='description-textarea']//div[@id='textbox']"),
            ], timeout=30)
            if desc_box:
                desc_box.click(); jitter()
                desc_box.send_keys(desc)

            # NEXT → NEXT (elements/checks) → Visibility → PUBLISH
            for _ in range(3):
                click_any(d, [("XPATH","//ytcp-button[@id='next-button']")], timeout=30)
                jitter(1,2)

            click_any(d, [
                ("XPATH","//*[@name='PUBLIC' or @id='privacy-visibility-public']"),
                ("XPATH","//ytcp-privacy-visibility-select//tp-yt-paper-radio-button[@name='PUBLIC']"),
            ], timeout=20)

            published = click_any(d, [("XPATH","//ytcp-button[@id='done-button' or @id='publish-button']")], timeout=30)
            if published:
                logger.info("YouTube: PUBLISH clicked, waiting…")
                jitter(5,7)
            else:
                logger.error("YouTube: publish not found")

    finally:
        d.quit()
