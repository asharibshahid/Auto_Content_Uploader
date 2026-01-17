# app/agents/normalize_agent.py
from __future__ import annotations
from pathlib import Path
from loguru import logger
import shutil, subprocess

def _ffmpeg_available() -> bool:
    return shutil.which("ffmpeg") is not None

def normalize_if_needed(jobs: list[dict], ready_dir: str, enforce_vertical=False, max_sec=60) -> list[dict]:
    rdir = Path(ready_dir); rdir.mkdir(parents=True, exist_ok=True)
    has_ffmpeg = _ffmpeg_available()
    if not has_ffmpeg:
        logger.warning("FFmpeg not found — skipping normalization. Using originals.")

    for job in jobs:
        src_str = job.get("download_path")
        if not src_str:
            logger.warning(f"Skip normalize (missing download_path) | url={job.get('url')}")
            continue

        src = Path(src_str)
        if not (src.exists() and src.is_file()):
            logger.warning(f"Skip normalize (file not found) | {src}")
            continue

        # default: ready_path = original (safe)
        job["ready_path"] = str(src)

        if not has_ffmpeg:  # no processing
            continue

        out = rdir / src.name  # always a real filename now

        try:
            cmd = ["ffmpeg","-y","-i",str(src)]
            if enforce_vertical:
                cmd = ["ffmpeg","-y","-i",str(src),
                       "-vf","scale=1080:1920:force_original_aspect_ratio=decrease,pad=1080:1920:(ow-iw)/2:(oh-ih)/2"]
            if max_sec and max_sec > 0:
                cmd += ["-t", str(max_sec)]
            cmd += ["-c:v","libx264","-preset","veryfast","-crf","23","-c:a","aac","-b:a","128k", str(out)]
            subprocess.run(cmd, check=True)
            job["ready_path"] = str(out)
            logger.info(f"Ready: {out.name}")
        except Exception as e:
            logger.warning(f"Normalize fail, using original: {src.name} | {e}")
    return jobs
