# app/agents/download_agent.py
from __future__ import annotations
from pathlib import Path
from loguru import logger
import re, time
import yt_dlp

# OPTIONAL: agar tum configs/ig_cookies.txt bana do (extension se),
# to yeh auto use ho jayega. Nahi hoga to bina cookies try karega.

def _infer_id(url: str) -> str | None:
    m = re.search(r"/(reel|p)/([A-Za-z0-9_\-]+)/?", url)
    return m.group(2) if m else None

# app/agents/download_agent.py (sirf cookies section)
from pathlib import Path
import yt_dlp, yaml

CFG = yaml.safe_load(Path("configs/posting.yml").read_text(encoding="utf-8"))
COOKIES_TXT = Path("configs/ig_cookies.txt")  # optional

def _ydl(download_dir: Path):
    ydl_opts = {
        "outtmpl": str(download_dir / "%(id)s.%(ext)s"),
        "noplaylist": True,
        "quiet": True,
        "retries": 2,
        "overwrites": False,
        "format": "mp4/bestvideo+bestaudio/best",
    }
    if COOKIES_TXT.exists():
        ydl_opts["cookiefile"] = str(COOKIES_TXT)
    else:
        prof = CFG.get("chrome_profile", {}).get("profile_directory")
        if prof:
            # same Chrome profile ki cookies
            ydl_opts["cookiesfrombrowser"] = ("chrome", prof)
    return yt_dlp.YoutubeDL(ydl_opts)



def _selenium_fallback_download(url: str, download_dir: Path) -> str | None:
    """
    sssinstagram.com se Selenium ke through direct download.
    Chrome ko isi folder me download karne ko bolte hain (no manual move).
    """
    try:
        import undetected_chromedriver as uc
        from selenium.webdriver.common.by import By
        from selenium.webdriver.common.keys import Keys
        from selenium.webdriver.support.ui import WebDriverWait
        from selenium.webdriver.support import expected_conditions as EC

        opts = uc.ChromeOptions()
        prefs = {
            "download.default_directory": str(download_dir.resolve()),
            "download.prompt_for_download": False,
            "safebrowsing.enabled": True
        }
        opts.add_experimental_option("prefs", prefs)
        opts.add_argument("--start-maximized")
        opts.add_argument("--disable-blink-features=AutomationControlled")

        d = uc.Chrome(options=opts, use_subprocess=True)
        d.set_window_size(1366, 768)
        try:
            d.get("https://sssinstagram.com/")
            WebDriverWait(d, 20).until(EC.presence_of_element_located((By.TAG_NAME, "body")))
            time.sleep(1.0)
            box = WebDriverWait(d, 15).until(EC.presence_of_element_located((By.CSS_SELECTOR, "input#url")))
            box.clear(); box.send_keys(url); box.send_keys(Keys.ENTER)
            time.sleep(3)
            # koi bhi download button
            btns = d.find_elements(By.XPATH, "//a[contains(@href,'download') or contains(.,'Download')]")
            if not btns:
                return None
            btns[0].click()
            # download complete ka thoda wait
            time.sleep(7)
            # latest mp4 detect
            mp4s = sorted(download_dir.glob("*.mp4"), key=lambda p: p.stat().st_mtime, reverse=True)
            return str(mp4s[0]) if mp4s else None
        finally:
            d.quit()
    except Exception as e:
        logger.warning(f"Selenium fallback failed: {e}")
        return None

def download_all(jobs: list[dict], downloads_path: str, *_args, **_kwargs) -> list[dict]:
    dl_dir = Path(downloads_path); dl_dir.mkdir(parents=True, exist_ok=True)
    existing = {p.stem for p in dl_dir.glob("*.mp4")}  # dedupe by id

    with _ydl(dl_dir) as ydl:
        for job in jobs:
            url = job["url"].strip()
            igid = _infer_id(url)
            # dedupe
            if igid and igid in existing:
                job["download_path"] = str(dl_dir / f"{igid}.mp4")
                logger.info(f"Skip (exists): {url} → {igid}.mp4")
                continue

            # 1) Try yt-dlp (with cookies.txt if present, otherwise public only)
            try:
                info = ydl.extract_info(url, download=True)
                if not info:
                    raise RuntimeError("empty_info")
                dur = info.get("duration")
                if dur in (None, 0):
                    raise RuntimeError("no_video_in_post")

                out = dl_dir / f"{info['id']}.{info.get('ext','mp4')}"
                job["download_path"] = str(out)
                logger.info(f"Downloaded: {url} → {out.name}")
                continue
            except Exception as e:
                msg = str(e)
                # Chrome cookie DB issue? Private? Region? → go Selenium fallback
                if ("Could not copy Chrome cookie database" in msg) or ("login" in msg.lower()) or ("private" in msg.lower()):
                    logger.warning(f"yt-dlp cookie issue/private → trying Selenium fallback: {url}")
                    path = _selenium_fallback_download(url, dl_dir)
                    if path:
                        job["download_path"] = path
                        logger.info(f"Downloaded (fallback): {url} → {Path(path).name}")
                        continue
                # image post ya koi aur masla
                job["error"] = msg
                logger.error(f"Download failed: {url} | {msg}")

    # Note: jo fail huay woh skip ho jayenge next steps me; baqi post ho jayenge.
    return jobs
