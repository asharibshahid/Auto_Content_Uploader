from pathlib import Path
from loguru import logger

# app/agents/ingest_agent.py
def load_jobs(links_file: str) -> list[dict]:
    lines = [l.strip() for l in Path(links_file).read_text(encoding="utf-8").splitlines() if l.strip()]
    jobs = []
    for l in lines:
        if "/reel/" in l or "/p/" in l:  # keep p if you want videos in post type too
            jobs.append({"url": l})
    logger.info(f"Loaded {len(jobs)} jobs from links.txt")
    return jobs
