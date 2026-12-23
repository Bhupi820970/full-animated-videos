"""End-to-end 16:9 Full HD long-form animated explainer video pipeline."""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

from .audio_mix import build_mixed_audio
from .captions import generate_ass_captions
from .voiceover import generate_voiceovers

ROOT = Path(__file__).resolve().parent.parent


def _load_story(story_file: str) -> dict:
    p = Path(story_file)
    if not p.is_absolute():
        p = ROOT / p
    story = json.loads(p.read_text(encoding="utf-8"))
    if not story.get("scenes"):
        raise ValueError(f"Story {p} has no scenes.")
    story.setdefault("voice", "en-US-AndrewNeural")
    story.setdefault("environment", "neural_nebula")
    return story


def _find_rendered_mp4(media_dir: Path) -> Path:
    candidates = sorted(
        (p for p in media_dir.rglob("FullAnimatedVideoScene.mp4") if "partial_movie_files" not in str(p)),
        key=lambda p: p.stat().st_mtime,
        reverse=True,
    )
    if not candidates:
        raise FileNotFoundError(f"Could not find FullAnimatedVideoScene.mp4 under {media_dir}")
    return candidates[0]


def run_pipeline(
    story_file: str | None = None,
    output_dir: Path | None = None,
    quality: str = "high",
    record_history: bool = True,
) -> dict:
    out_dir = output_dir or (ROOT / "output")
    work_dir = out_dir / "work"
    media_dir = work_dir / "manim_media"
    out_dir.mkdir(parents=True, exist_ok=True)
    work_dir.mkdir(parents=True, exist_ok=True)

    if not story_file:
        samples = sorted((ROOT / "sample_stories").glob("*.json"))
        if not samples:
            raise FileNotFoundError("No story file specified and sample_stories/ is empty.")
        story_file = str(samples[0])

    story = _load_story(story_file)
    story_json = work_dir / "story.json"
    story_json.write_text(json.dumps(story, indent=2), encoding="utf-8")
    print(f"[pipeline] Story: {story['title']} ({len(story['scenes'])} scenes, env={story['environment']})")

    print("[pipeline] Generating single-voice narration...")
    timings, total_duration = generate_voiceovers(story, work_dir)
    timings_json = work_dir / "timings.json"
    print(f"[pipeline] Total narration duration: {total_duration:.2f}s")

    print("[pipeline] Mixing voiceover with procedural ambient score...")
    mixed_audio = build_mixed_audio(timings, total_duration, work_dir)

    ass_path = work_dir / "captions.ass"
    generate_ass_captions(timings, ass_path, highlight_hex="#FBBF24")

    env = os.environ.copy()
    env["STORY_JSON_PATH"] = str(story_json.resolve())
    env["TIMINGS_JSON_PATH"] = str(timings_json.resolve())

    if quality == "low":
        manim_flags = ["-ql", "--resolution", "960,540", "--fps", "24"]
    else:
        manim_flags = ["-qh", "--resolution", "1920,1080", "--fps", "30"]

    print(f"[pipeline] Rendering 16:9 multi-environment Manim video ({quality})...")
    subprocess.run(
        [
            sys.executable,
            "-m",
            "manim",
            "render",
            *manim_flags,
            "--disable_caching",
            "--media_dir",
            str(media_dir.resolve()),
            str((ROOT / "src" / "visual_engine.py").resolve()),
            "FullAnimatedVideoScene",
        ],
        env=env,
        check=True,
    )
    raw_video = _find_rendered_mp4(media_dir)

    final_video = out_dir / "video.mp4"
    escaped_ass = str(ass_path.resolve()).replace("\\", "/").replace(":", "\\:")
    print("[pipeline] Compositing final 16:9 MP4 with audio & subtitles...")
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-loglevel",
            "error",
            "-i",
            str(raw_video),
            "-i",
            str(mixed_audio),
            "-vf",
            f"ass='{escaped_ass}'",
            "-map",
            "0:v:0",
            "-map",
            "1:a:0",
            "-c:v",
            "libx264",
            "-preset",
            "medium",
            "-crf",
            "21",
            "-pix_fmt",
            "yuv420p",
            "-c:a",
            "aac",
            "-b:a",
            "192k",
            "-shortest",
            "-movflags",
            "+faststart",
            str(final_video),
        ],
        check=True,
    )

    metadata = {
        "id": story["id"],
        "title": story["title"],
        "description": story["description"],
        "tags": story.get("tags", []),
        "category": story.get("category", "Science & Technology"),
        "environment": story["environment"],
        "duration_seconds": total_duration,
        "video_path": str(final_video.resolve()),
    }
    (out_dir / "metadata.json").write_text(json.dumps(metadata, indent=2), encoding="utf-8")

    # Also copy to short.mp4 alias so shared job runners find it effortlessly
    named_copy = out_dir / f"{story['id']}.mp4"
    if named_copy != final_video:
        shutil.copy2(final_video, named_copy)

    if record_history:
        hp = ROOT / "history" / "topics.json"
        hp.parent.mkdir(parents=True, exist_ok=True)
        hdata = json.loads(hp.read_text(encoding="utf-8")) if hp.exists() else {"used_topics": []}
        used = hdata.setdefault("used_topics", [])
        if not any(isinstance(i, dict) and i.get("id") == story["id"] for i in used):
            used.append({"id": story["id"], "title": story["title"], "category": metadata["category"], "environment": metadata["environment"]})
        hp.write_text(json.dumps(hdata, indent=2), encoding="utf-8")

    size_mb = final_video.stat().st_size / (1024 * 1024)
    print(f"[pipeline] DONE! {final_video} ({size_mb:.2f} MB, {total_duration:.2f}s)")
    return metadata


def main() -> None:
    parser = argparse.ArgumentParser(description="Build a 16:9 animated explainer video.")
    parser.add_argument("--story", default=None)
    parser.add_argument("--quality", choices=["high", "low"], default="high")
    parser.add_argument("--no-record", action="store_true")
    args = parser.parse_args()
    run_pipeline(story_file=args.story, quality=args.quality, record_history=not args.no_record)


if __name__ == "__main__":
    main()
