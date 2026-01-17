from __future__ import annotations
from pathlib import Path
from loguru import logger
import yaml
import time

from app.utils import (
    make_driver,
    ensure_dirs,
    jitter,
    click_any,
    find_any,
)

from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC


logger.info("🚀 IG Agent (FAST + RELIABLE SHARE)…")

ACC = yaml.safe_load(Path("configs/accounts.yml").read_text(encoding="utf-8"))


# ================== TIMING TUNING ==================
# we keep jitter but smaller so speed goes up

def short_pause(min_s=0.3, max_s=0.6):
    jitter(min_s, max_s)


def mid_pause(min_s=0.7, max_s=1.2):
    jitter(min_s, max_s)


# ================== HELPERS ==================

def _force_goto(d, url, tries=4):
    for i in range(tries):
        try:
            d.get(url)
            time.sleep(0.4)

            cur = (d.current_url or "").lower().strip()

            if cur.startswith("chrome://") or "newtab" in cur or cur == "":
                d.execute_script("window.location.replace(arguments[0]);", url)
                time.sleep(0.4)
                cur = (d.current_url or "").lower().strip()

            if cur.startswith("chrome://") or "newtab" in cur or cur == "":
                d.switch_to.new_window("tab")
                d.get(url)
                time.sleep(0.4)

            WebDriverWait(d, 15).until(
                EC.presence_of_element_located((By.TAG_NAME, "body"))
            )
            return True
        except Exception as e:
            print(f"[nav retry {i+1}/{tries}] {e}")
            time.sleep(0.6)
    return False


def _wait_body(d, timeout=15):
    WebDriverWait(d, timeout).until(
        EC.presence_of_element_located((By.TAG_NAME, "body"))
    )


def _dismiss_popups_after_login(d):
    popups_xpaths = [
        "//button[normalize-space()='Not now']",
        "//div[@role='button' and normalize-space()='Not now']",
        "//button[normalize-space()='Not Now']",
        "//div[@role='button' and normalize-space()='Not Now']",
    ]

    for _ in range(2):
        clicked = click_any(d, [("XPATH", xp) for xp in popups_xpaths], timeout=2)
        if clicked:
            short_pause()
        else:
            break


def _ensure_ig_logged_in(d):
    logger.info("🔐 Ensuring Instagram login state")
    _force_goto(d, "https://www.instagram.com/?hl=en")
    _wait_body(d, timeout=15)

    try:
        user_input = WebDriverWait(d, 4).until(
            EC.presence_of_element_located((By.NAME, "username"))
        )
        pwd_input = d.find_element(By.NAME, "password")

        user_input.clear()
        user_input.send_keys(ACC["instagram"]["username"])
        pwd_input.clear()
        pwd_input.send_keys(ACC["instagram"]["password"])

        d.find_element(By.XPATH, "//button[@type='submit']").click()

        WebDriverWait(d, 20).until(
            EC.presence_of_element_located(
                (
                    By.XPATH,
                    "//nav | //div[@role='navigation'] | //a[@href='/explore/']",
                )
            )
        )
        logger.info("✅ Logged in (fresh login flow)")
    except Exception:
        logger.info("ℹ️ Login form not shown, assuming already logged in")

    _dismiss_popups_after_login(d)

    _force_goto(d, "https://www.instagram.com/")
    _wait_body(d, timeout=15)
    _dismiss_popups_after_login(d)

    logger.info("🏠 Home feed should be loaded")


def _open_creator_via_sidebar(d):
    """
    Click the left sidebar 'Create' (plus icon).
    """
    logger.info("➕ Opening creator via sidebar…")

    try:
        d.execute_script("window.scrollTo(0,0);")
        time.sleep(0.2)
    except Exception:
        pass

    sidebar_variants = [
        # text "Create"
        ("XPATH", "//span[normalize-space()='Create']/ancestor::*[@role='button' or self::button or self::a]"),
        ("XPATH", "//div[normalize-space()='Create' and @role='button']"),
        ("XPATH", "//*[@role='button' and .//span[normalize-space()='Create']]"),
        ("XPATH", "//a[.//span[normalize-space()='Create']]"),

        # aria-label
        ("XPATH", "//*[@role='button' and (contains(@aria-label,'Create') or contains(@aria-label,'New post'))]"),
        ("XPATH", "//button[contains(@aria-label,'Create') or contains(@aria-label,'New post')]"),
        ("XPATH", "//a[contains(@aria-label,'Create') or contains(@aria-label,'New post')]"),

        # svg fallback
        ("XPATH", "//*[local-name()='svg' and contains(@aria-label,'New post')]/ancestor::*[@role='button' or self::button or self::a]"),
    ]

    ok = click_any(d, sidebar_variants, timeout=6)
    if ok:
        short_pause()
        return True

    logger.error("❌ Could not click sidebar Create button")
    return False


def _wait_media_uploader_ready(d, timeout=15):
    try:
        WebDriverWait(d, timeout).until(
            EC.any_of(
                EC.presence_of_element_located(
                    (By.XPATH, "//input[@type='file' and contains(@accept,'image')]")
                ),
                EC.presence_of_element_located(
                    (By.XPATH, "//input[@type='file' and contains(@accept,'video')]")
                ),
                EC.presence_of_element_located(
                    (
                        By.XPATH,
                        "//*[normalize-space()='Select from computer' or normalize-space()='Select from Computer']",
                    )
                ),
                EC.element_to_be_clickable(
                    (By.XPATH, "//button[normalize-space()='Next']")
                ),
            )
        )
    except Exception:
        pass


def _find_file_input(d):
    logger.info("📁 Searching for file input...")

    file_input = find_any(
        d,
        [
            ("XPATH", "//input[@type='file' and contains(@accept,'video')]"),
            ("XPATH", "//input[@type='file' and contains(@accept,'image')]"),
            ("CSS_SELECTOR", "input[type='file']"),
        ],
        timeout=4,
    )
    if file_input:
        return file_input

    click_any(
        d,
        [
            ("XPATH", "//button[normalize-space()='Select from computer']"),
            ("XPATH", "//div[@role='button' and normalize-space()='Select from computer']"),
            ("XPATH", "//span[normalize-space()='Select from computer']/ancestor::*[@role='button' or self::button]"),
            ("XPATH", "//button[normalize-space()='Select from Computer']"),
        ],
        timeout=2,
    )

    file_input = find_any(
        d,
        [
            ("XPATH", "//input[@type='file' and contains(@accept,'video')]"),
            ("XPATH", "//input[@type='file' and contains(@accept,'image')]"),
            ("CSS_SELECTOR", "input[type='file']"),
        ],
        timeout=6,
    )
    return file_input


def _wait_upload_progress(d, timeout=40):
    try:
        WebDriverWait(d, timeout).until(
            EC.any_of(
                EC.element_to_be_clickable(
                    (By.XPATH, "//button[normalize-space()='Next']")
                ),
                EC.presence_of_element_located(
                    (
                        By.XPATH,
                        "//*[contains(.,'Filters') or contains(.,'Filter') or contains(.,'Edit')]",
                    )
                ),
            )
        )
    except Exception:
        logger.warning("⚠️ Upload readiness wait timed out")


def _click_next(d, times=2):
    next_variants = [
        ("XPATH", "//button[normalize-space()='Next']"),
        ("XPATH", "//div[@role='button' and normalize-space()='Next']"),
        ("XPATH", "//span[normalize-space()='Next']/ancestor::*[@role='button' or self::button]"),
    ]
    for _ in range(times):
        ok = click_any(d, next_variants, timeout=10)
        if ok:
            short_pause()
        else:
            return False
    return True


def _fill_caption(d, job):
    logger.info("📝 Filling caption")

    cap_ru = job.get("assets", {}).get("caption_ru", "")
    cap_en = job.get("assets", {}).get("caption_en", "")
    tags = " ".join(job.get("assets", {}).get("hashtags", []))
    full_caption = f"{cap_ru}\n{cap_en}\n\n{tags}".strip()

    if not full_caption:
        logger.info("ℹ️ No caption provided in job, skipping caption fill")
        return

    caption_box = find_any(
        d,
        [
            ("XPATH", "//textarea"),
            ("XPATH", "//div[@role='dialog']//textarea"),
            ("CSS_SELECTOR", "textarea[aria-label]"),
            ("XPATH", "//div[@aria-label='Write a caption...']"),
            ("XPATH", "//label//textarea"),
        ],
        timeout=15,
    )

    if not caption_box:
        logger.warning("⚠️ Caption box not found")
        return

    try:
        caption_box.clear()
    except Exception:
        pass

    try:
        caption_box.send_keys(full_caption)
        logger.info("✅ Caption added by typing")
    except Exception:
        try:
            d.execute_script(
                "arguments[0].innerText = arguments[1];",
                caption_box,
                full_caption,
            )
            logger.info("✅ Caption injected via JS")
        except Exception:
            logger.warning("⚠️ Could not type caption")

    short_pause()


def _click_share(d):
    """
    Your screenshot shows:
    header: "Create new post" ... "Share" (top-right)
    That "Share" might be <div role='button'>, <span role='button'>, <a>, etc.
    We'll:
    1. Find that element with text 'Share'
    2. Scroll into view
    3. Try normal click
    4. If fail, JS click

    Then we'll wait for dialog to disappear.
    """
    logger.info("📤 Attempting to publish (Share/Post)")

    share_xpath_candidates = [
        # Top-right header Share link (your screenshot)
        "//div[@role='dialog']//div[normalize-space()='Share']",
        "//div[@role='dialog']//*[normalize-space()='Share' and (@role='button' or self::button or self::div or self::span or self::a)]",
        "//button[normalize-space()='Share']",
        "//div[@role='button' and normalize-space()='Share']",
        "//span[normalize-space()='Share']/ancestor::*[@role='button' or self::button or self::div or self::a]",
        # fallback Post
        "//div[@role='dialog']//div[normalize-space()='Post']",
        "//div[@role='dialog']//*[normalize-space()='Post' and (@role='button' or self::button or self::div or self::span or self::a)]",
    ]

    share_el = find_any(
        d,
        [("XPATH", xp) for xp in share_xpath_candidates],
        timeout=6,
    )

    if not share_el:
        logger.error("❌ Could not locate Share/Post button in modal")
        return False

    # scroll into view
    try:
        d.execute_script("arguments[0].scrollIntoView({block:'center'});", share_el)
        time.sleep(0.2)
    except Exception:
        pass

    # first try normal click
    clicked_normally = False
    try:
        share_el.click()
        clicked_normally = True
    except Exception:
        clicked_normally = False

    # fallback JS click
    if not clicked_normally:
        try:
            d.execute_script("arguments[0].click();", share_el)
            clicked_normally = True
        except Exception:
            clicked_normally = False

    if not clicked_normally:
        logger.error("❌ Could not click Share/Post even with JS")
        return False

    logger.info("✅ Share/Post clicked, waiting for upload to finish…")

    # Wait until dialog closes or becomes invisible
    try:
        WebDriverWait(d, 40).until(
            EC.invisibility_of_element_located(
                (By.XPATH, "//div[@role='dialog' and .//div[normalize-space()='Create new post']]")
            )
        )
        logger.info("🎉 Upload appears successful (dialog closed)")
    except Exception:
        logger.info("ℹ️ Dialog maybe still visible, continue anyway")

    mid_pause()
    return True


def _reset_to_home(d):
    _force_goto(d, "https://www.instagram.com/")
    _wait_body(d, 15)
    _dismiss_popups_after_login(d)
    mid_pause()


# ================== MAIN ==================

def post_all_instagram(jobs: list[dict], sessions_dir: str):
    """
    jobs: list of posts to upload.
    job["ready_path"] or job["download_path"] should be the media file.
    job["assets"] may contain caption_ru, caption_en, hashtags[].
    """

    session_path = Path(sessions_dir) / "instagram"
    ensure_dirs(session_path)

    d = make_driver(session_path)
    print("✅ Driver created, navigating to Instagram…")

    try:
        _ensure_ig_logged_in(d)
        print("✅ Logged into Instagram / feed ready")

        for job in jobs:
            vp = job.get("ready_path") or job.get("download_path")
            if not vp or not Path(vp).is_file():
                logger.warning(f"🚫 File not found: {vp}")
                continue

            logger.info(f"📂 Processing job media: {vp}")

            # go home so sidebar is visible
            _force_goto(d, "https://www.instagram.com/")
            _wait_body(d, 15)

            # open Create modal from sidebar
            if not _open_creator_via_sidebar(d):
                logger.error("❌ Could not open creator via sidebar, skipping job")
                continue

            _wait_media_uploader_ready(d, timeout=15)

            file_input = _find_file_input(d)
            if not file_input:
                logger.error("❌ File input not found, cannot upload media for this job")
                _reset_to_home(d)
                continue

            file_input.send_keys(str(Path(vp).resolve()))
            logger.info(f"📤 File sent to uploader: {vp}")

            _wait_upload_progress(d, timeout=40)

            # optional reel tab ignore for now (faster)

            # next -> next
            _click_next(d, times=2)

            # caption
            _fill_caption(d, job)

            # share
            _click_share(d)

            # return home
            _reset_to_home(d)

        logger.info("✅ All jobs attempted. Finishing cleanly.")

    except Exception as e:
        logger.error(f"❌ Fatal error in Instagram posting flow: {e}")
    finally:
        d.quit()
        logger.info("✅ Instagram agent finished (driver closed)")
