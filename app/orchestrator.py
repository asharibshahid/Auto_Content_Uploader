from pathlib import Path
import yaml
from loguru import logger

from .agents.ingest_agent import load_jobs
from app.agents.download_agent import download_all
from app.agents.caption_agent import build_assets
from app.agents.normalize_agent import normalize_if_needed
from app.agents.post_instagram import post_all_instagram
from app.agents.post_tiktok import post_all_tiktok
from app.agents.post_youtube import post_all_youtube
from app.agents.post_x import post_all_x

CFG = yaml.safe_load(Path("configs/posting.yml").read_text(encoding="utf-8"))


def main():
    logger.info("=== Burst Orchestrator: START ===")
    jobs = load_jobs("links.txt")

    logger.info("→ Downloading")
    jobs = jobs[:3]
    logger.info(f"→ Limiting to {len(jobs)} jobs for test")

    jobs = download_all(jobs, CFG["paths"]["downloads"])

    # keep only files that exist
    from pathlib import Path as _P
    jobs = [j for j in jobs if j.get("download_path") and _P(j["download_path"]).is_file()]
    logger.info(f"→ Download OK: {len(jobs)} files")

    if not jobs:
        logger.error("No videos downloaded. Exiting.")
        return

    logger.info("→ Captions/Hashtags")
    jobs = build_assets(
        jobs,
        CFG["captions"]["niche"],
        max_tags=CFG["captions"]["max_hashtags"],
        fast_local=CFG.get("captions_fast_local", False)
    )

    logger.info("→ Normalize (if configured)")
    jobs = normalize_if_needed(
        jobs,
        ready_dir=CFG["paths"]["ready"],
        enforce_vertical=CFG["video"]["enforce_vertical"],
        max_sec=CFG["video"]["max_duration_sec"]
    )

    logger.info("→ Post: Instagram")
    if CFG["platforms"]["instagram"]:
        post_all_instagram(jobs, CFG["paths"]["sessions"])

    logger.info("→ Post: TikTok")
    if CFG["platforms"]["tiktok"]:
        post_all_tiktok(jobs, CFG["paths"]["sessions"])

    logger.info("→ Post: YouTube")
    if CFG["platforms"]["youtube"]:
        post_all_youtube(jobs, CFG["paths"]["sessions"])

    logger.info("→ Post: X")
    if CFG["platforms"]["x"]:
        post_all_x(jobs, CFG["paths"]["sessions"])

    logger.info("=== Burst Orchestrator: DONE ===")
if __name__ == "__main__":
    main()
