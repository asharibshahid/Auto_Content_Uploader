from __future__ import annotations
from pathlib import Path
from loguru import logger
from app.utils import make_driver, ensure_dirs, jitter, click_any, find_any
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC

def post_all_tiktok(jobs: list[dict], sessions_dir: str):
    session_path = Path(sessions_dir) / "tiktok"
    ensure_dirs(session_path)
    d = make_driver(session_path)
    try:
        d.get("https://www.tiktok.com/upload?lang=en")
        WebDriverWait(d, 30).until(EC.presence_of_element_located((By.TAG_NAME, "body")))
        jitter()

        for job in jobs:
            vp = job.get("ready_path") or job.get("download_path")
            if not vp: 
                continue

            # file input
            file_input = find_any(d, [
                ("CSS_SELECTOR", "input[type='file']"),
                ("XPATH", "//input[@type='file']"),
            ], timeout=25)
            if not file_input:
                logger.error("TikTok: file input not found"); continue
            file_input.send_keys(str(Path(vp).resolve()))
            logger.info(f"TikTok: selected file {vp}")
            jitter(3,5)

            # Next button (right side)
            click_any(d, [
                ("XPATH", "//button[.='Next']"),
                ("XPATH", "//div[@role='button' and .='Next']"),
            ], timeout=40)

            # Caption/description text area
            cap = job.get("assets",{})
            text = f"{cap.get('caption_ru','')}\n{cap.get('caption_en','')}\n\n{' '.join(cap.get('hashtags',[]))}"
            desc = find_any(d, [
                ("CSS_SELECTOR", "div[contenteditable='true']"),
                ("XPATH", "//div[@contenteditable='true']"),
            ], timeout=25)
            if desc:
                desc.click(); jitter()
                desc.send_keys(text)

            # Post
            posted = click_any(d, [
                ("XPATH", "//button[.='Post']"),
                ("XPATH", "//div[@role='button' and .='Post']"),
            ], timeout=25)
            if posted:
                logger.info("TikTok: Post clicked, waiting…")
                jitter(5,7)
            else:
                logger.error("TikTok: Post button not found")

    finally:
        d.quit()
