from __future__ import annotations
import os, random, time
from pathlib import Path
from typing import Callable, Optional, List
from dotenv import load_dotenv
from loguru import logger
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service
import yaml

load_dotenv()

def ensure_dirs(*dirs: str | Path) -> None:
    for d in dirs:
        Path(d).mkdir(parents=True, exist_ok=True)

CFG = yaml.safe_load(Path("configs/posting.yml").read_text(encoding="utf-8"))

def jitter(a=1.2, b=2.8):  # human-like pauses
    time.sleep(random.uniform(a, b))

def make_driver(session_dir: Path):
    session_dir = Path(session_dir)
    session_dir.mkdir(parents=True, exist_ok=True)

    opts = Options()
    # UI English rakho taa-ke selectors stable rahen
    opts.add_argument("--lang=en-US,en;q=0.9")
    opts.add_argument("--start-maximized")
    opts.add_argument("--disable-blink-features=AutomationControlled")
    opts.add_argument("--no-first-run")
    opts.add_argument("--no-default-browser-check")
    opts.add_argument("--disable-extensions")           # ⬅️ important
    opts.add_argument("--disable-gpu")
    opts.add_argument("--disable-dev-shm-usage")
    opts.add_argument("--no-sandbox")
    # ❌ remote-debugging-port ko ab hata do (conflicts avoid)
    # opts.add_argument("--remote-debugging-port=9222")  # remove this

    # NAYA: sirf user_data_dir set karo; profile_directory mat bhejo
    cprof = CFG.get("chrome_profile", {})
    udir = cprof.get("user_data_dir")
    if udir:
        opts.add_argument(f"--user-data-dir={udir}")
        logger.info(f"Using clean Chrome profile: {udir}")


    # 👇 yeh tumhari REAL Chrome profile use karega (Pak / Profile 14)


    # (optional) chrome.exe ka path; agar default jagah pe nahi to yahan set karo
    chrome_binary = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
    if Path(chrome_binary).exists():
        opts.binary_location = chrome_binary

    # Windows pe yeh teen flags kabhi kabhi connection errors ko quiet kar dete hain
    

    # ✅ Pure Selenium (Selenium Manager auto driver resolve karega)
    # ✅ Pure Selenium (Selenium Manager auto driver resolve karega)
    driver = webdriver.Chrome(options=opts)
    driver.set_window_size(1366, 768)
    return driver

def click_any(driver, selectors, timeout=15) -> bool:
    for how, sel in selectors:
        try:
            # FIX: element_to_be_clickable (not elementToBeClickable)
            el = WebDriverWait(driver, timeout).until(
                EC.element_to_be_clickable((getattr(By, how), sel))
            )
            el.click()
            jitter()
            return True
        except Exception:
            continue
    return False

def find_any(driver, selectors: List[tuple[str, str]], timeout=15):
    for how, sel in selectors:
        try:
            el = WebDriverWait(driver, timeout).until(EC.presence_of_element_located((getattr(By, how), sel)))
            return el
        except Exception:
            continue
    return None
