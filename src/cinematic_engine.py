"""Cinematic 16:9 3D-image + FFmpeg Ken Burns motion engine.

Generates a unique 3D stylized image for every visual shot via free Pollinations.ai
(no API key required), removes the tiny corner watermark via clean crop, upscales
to 1920x1080, and applies smooth 3D-style camera pan/zoom/micro-shake transitions.

No top headers, no "CHAPTER 1/2" text — pure full-bleed cinema + captions + SFX.
"""

from __future__ import annotations

import hashlib
import random
import subprocess
import time
import urllib.parse
from pathlib import Path
from typing import Any

import numpy as np
import requests
from PIL import Image, ImageDraw, ImageFilter

W, H = 1920, 1080
FPS = 30

STYLE_SUFFIX = (
    ", stylized 3D animation render, octane render, volumetric cinematic lighting, "
    "rich depth of field, ultra clean composition, no text, no labels, no watermark, 16:9 widescreen"
)

CAMERA_MOVES = ("zoom_in", "pan_right", "zoom_out", "pan_left", "shake_zoom", "tilt_up")


def _fallback_gradient_image(out_path: Path, seed: int) -> Path:
    """Create a rich, moody cinematic gradient frame if the image API is unreachable."""
    rng = random.Random(seed)
    palettes = [
        ((10, 14, 38), (58, 28, 113)),
        ((6, 26, 40), (14, 116, 144)),
        ((32, 12, 24), (154, 52, 18)),
        ((8, 28, 22), (16, 120, 92)),
    ]
    c1, c2 = rng.choice(palettes)
    arr = np.zeros((H, W, 3), dtype=np.uint8)
    for ch in range(3):
        arr[:, :, ch] = np.linspace(c1[ch], c2[ch], H, dtype=np.uint8)[:, None]
    img = Image.fromarray(arr)
    draw = ImageDraw.Draw(img, "RGBA")
    for _ in range(18):
        cx = rng.randint(100, W - 100)
        cy = rng.randint(100, H - 100)
        r = rng.randint(80, 260)
        draw.ellipse((cx - r, cy - r, cx + r, cy + r), fill=(255, 255, 255, rng.randint(8, 24)))
    img = img.filter(ImageFilter.GaussianBlur(radius=32))
    img.save(out_path, quality=92)
    return out_path


def _clean_crop_to_1080p(raw_path: Path, out_path: Path) -> Path:
    """Trim bottom 7% (removes tiny corner watermark) and fit cleanly to 1920x1080."""
    with Image.open(raw_path) as im:
        im = im.convert("RGB")
        iw, ih = im.size
        # Trim bottom 7% to eliminate any small corner badge
        crop_h = int(ih * 0.93)
        im = im.crop((0, 0, iw, crop_h))
        cw, ch = im.size
        target_ratio = W / H
        cur_ratio = cw / max(1, ch)
        if cur_ratio > target_ratio:
            new_w = int(ch * target_ratio)
            left = (cw - new_w) // 2
            im = im.crop((left, 0, left + new_w, ch))
        else:
            new_h = int(cw / target_ratio)
            top = (ch - new_h) // 2
            im = im.crop((0, top, cw, top + new_h))
        im = im.resize((W, H), Image.Resampling.LANCZOS)
        im.save(out_path, quality=94)
    return out_path


def fetch_shot_image(prompt: str, out_path: Path, seed: int) -> Path:
    full_prompt = prompt.strip()
    if "no text" not in full_prompt.lower():
        full_prompt += STYLE_SUFFIX
    encoded = urllib.parse.quote(full_prompt)
    raw_tmp = out_path.with_suffix(".raw.jpg")

    urls = [
        f"https://image.pollinations.ai/prompt/{encoded}?width=1280&height=720&model=flux&nologo=true&seed={seed}",
        f"https://image.pollinations.ai/prompt/{encoded}?width=1280&height=720&nologo=true&seed={seed + 7}",
    ]

    for attempt, url in enumerate(urls, start=1):
        try:
            resp = requests.get(url, timeout=45, headers={"User-Agent": "Mozilla/5.0"})
            if resp.status_code == 200 and len(resp.content) > 12000:
                raw_tmp.write_bytes(resp.content)
                _clean_crop_to_1080p(raw_tmp, out_path)
                raw_tmp.unlink(missing_ok=True)
                print(f"[cinematic] Image ready ({len(resp.content)//1024} KB): {out_path.name}")
                return out_path
            print(f"[cinematic] Attempt {attempt} returned HTTP {resp.status_code} ({len(resp.content)} B)")
        except Exception as exc:
            print(f"[cinematic] Attempt {attempt} failed: {exc}")
        time.sleep(1.5)

    raw_tmp.unlink(missing_ok=True)
    print(f"[cinematic] Using procedural gradient fallback for {out_path.name}")
    return _fallback_gradient_image(out_path, seed)


def _zoompan_filter(move: str, frames: int) -> str:
    f = max(24, frames)
    if move == "zoom_in":
        z = "min(zoom+0.0018,1.18)"
        x = "iw/2-(iw/zoom/2)"
        y = "ih/2-(ih/zoom/2)"
    elif move == "zoom_out":
        z = "if(eq(on,1),1.18,max(1.0,zoom-0.0018))"
        x = "iw/2-(iw/zoom/2)"
        y = "ih/2-(ih/zoom/2)"
    elif move == "pan_right":
        z = "1.14"
        x = f"(iw-iw/zoom)*on/{f}"
        y = "ih/2-(ih/zoom/2)"
    elif move == "pan_left":
        z = "1.14"
        x = f"(iw-iw/zoom)*(1-on/{f})"
        y = "ih/2-(ih/zoom/2)"
    elif move == "tilt_up":
        z = "1.14"
        x = "iw/2-(iw/zoom/2)"
        y = f"(ih-ih/zoom)*(1-on/{f})"
    else:
        # shake_zoom: dramatic punch-in with subtle micro-shake in first ~18 frames
        z = "min(zoom+0.0022,1.20)"
        x = "iw/2-(iw/zoom/2)+if(lt(on,18),sin(on*1.9)*14*(1-on/18),0)"
        y = "ih/2-(ih/zoom/2)+if(lt(on,18),cos(on*2.3)*10*(1-on/18),0)"

    return (
        f"scale=2200:1238:force_original_aspect_ratio=increase,crop=2200:1238,"
        f"zoompan=z='{z}':x='{x}':y='{y}':d={f}:s={W}x{H}:fps={FPS},"
        f"eq=contrast=1.05:saturation=1.10,format=yuv420p"
    )


def render_cinematic_video(
    story: dict[str, Any],
    timings: list[dict[str, Any]],
    work_dir: Path,
    out_raw_mp4: Path,
) -> tuple[Path, list[float]]:
    """Build full 1920x1080 fast-paced motion video. Returns (video_path, shot_cut_timestamps)."""
    img_dir = work_dir / "shots_img"
    clip_dir = work_dir / "shots_mp4"
    img_dir.mkdir(parents=True, exist_ok=True)
    clip_dir.mkdir(parents=True, exist_ok=True)

    shot_clips: list[Path] = []
    cut_times: list[float] = []
    shot_idx = 0
    cursor = 0.0

    for s_idx, (scene, timing) in enumerate(zip(story["scenes"], timings)):
        scene_dur = float(timing["duration"])
        # Support 1 OR multiple fast-paced image_prompts per scene!
        prompts = scene.get("image_prompts")
        if not prompts:
            single = scene.get("image_prompt") or scene.get("narration", "cinematic futuristic science scene")
            prompts = [single]
        prompts = [str(p).strip() for p in prompts if str(p).strip()]
        if not prompts:
            prompts = ["cinematic glowing science visualization"]

        per_shot_dur = scene_dur / len(prompts)
        for p_idx, prompt in enumerate(prompts):
            cut_times.append(round(cursor, 3))
            seed = int(hashlib.md5(f"{story.get('id','')}-{s_idx}-{p_idx}".encode()).hexdigest()[:7], 16) % 999999
            img_path = img_dir / f"shot_{shot_idx:03d}.jpg"
            clip_path = clip_dir / f"shot_{shot_idx:03d}.mp4"

            fetch_shot_image(prompt, img_path, seed=seed)

            frames = max(24, int(round(per_shot_dur * FPS)))
            move = scene.get("camera") if (len(prompts) == 1 and scene.get("camera") in CAMERA_MOVES) else CAMERA_MOVES[shot_idx % len(CAMERA_MOVES)]
            vf = _zoompan_filter(move, frames)

            subprocess.run(
                [
                    "ffmpeg", "-y", "-loglevel", "error",
                    "-loop", "1", "-i", str(img_path),
                    "-vf", vf,
                    "-t", f"{per_shot_dur:.3f}",
                    "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
                    "-r", str(FPS), "-pix_fmt", "yuv420p",
                    str(clip_path),
                ],
                check=True,
            )
            shot_clips.append(clip_path)
            shot_idx += 1
            cursor += per_shot_dur

    concat_txt = clip_dir / "concat_shots.txt"
    concat_txt.write_text("\n".join(f"file '{c.resolve()}'" for c in shot_clips), encoding="utf-8")

    subprocess.run(
        [
            "ffmpeg", "-y", "-loglevel", "error",
            "-f", "concat", "-safe", "0", "-i", str(concat_txt),
            "-c", "copy",
            str(out_raw_mp4),
        ],
        check=True,
    )
    print(f"[cinematic] Rendered {len(shot_clips)} dynamic 3D-motion shots -> {out_raw_mp4}")
    return out_raw_mp4, cut_times
