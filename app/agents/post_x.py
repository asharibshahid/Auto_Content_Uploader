from __future__ import annotations
from pathlib import Path
from loguru import logger
from app.utils import make_driver, ensure_dirs, jitter, click_any, find_any
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC

def post_all_x(jobs: list[dict], sessions_dir: str):
    session_path = Path(sessions_dir) / "x"
    ensure_dirs(session_path)
    d = make_driver(session_path)
    try:
        d.get("https://twitter.com/home")
        WebDriverWait(d, 25).until(EC.presence_of_element_located((By.TAG_NAME, "body")))
        jitter()

        for job in jobs:
            vp = job.get("ready_path") or job.get("download_path")
            if not vp:
                continue

            # Open composer
            click_any(d, [
                ("XPATH", "//a[@aria-label='Post']"),
                ("XPATH", "//div[@data-testid='SideNav_NewTweet_Button']"),
            ], timeout=10)

            # Compose box
            box = find_any(d, [("XPATH","//div[@data-testid='tweetTextarea_0']")], timeout=20)
            if not box:
                logger.error("X: compose box not found"); continue
            cap = job.get("assets",{})
            text = f"{cap.get('caption_en','')}\n{cap.get('caption_ru','')}\n\n{' '.join(cap.get('hashtags',[]))}"
            if len(text) > 270:
                text = text[:270] + "…"
            box.click(); jitter()
            box.send_keys(text)
            jitter()

            # Upload video
            file_input = find_any(d, [
                ("XPATH","//input[@data-testid='fileInput']"),
                ("CSS_SELECTOR","input[type='file'][data-testid='fileInput']"),
            ], timeout=20)
            if not file_input:
                # click media icon then try again
                click_any(d, [("XPATH","//div[@data-testid='fileInputButton']")], timeout=10)
                file_input = find_any(d, [("XPATH","//input[@data-testid='fileInput']")], timeout=15)
            if not file_input:
                logger.error("X: file input not found"); continue

            file_input.send_keys(str(Path(vp).resolve()))
            logger.info(f"X: selected file {vp}")
            jitter(4,7)

            # Post
            posted = click_any(d, [("XPATH","//div[@data-testid='tweetButtonInline']")], timeout=20)
            if posted:
                logger.info("X: Tweet posted")
                jitter(3,4)
            else:
                logger.error("X: Post button not found")

    finally:
        d.quit()
