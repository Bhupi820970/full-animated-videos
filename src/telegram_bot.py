"""Telegram Bot backup, queue registry, and failure alerts (supports >50 MB long videos)."""

from __future__ import annotations

import json
import os
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import requests

ROOT = Path(__file__).resolve().parent.parent
QUEUE_PATH = ROOT / "history" / "telegram_queue.json"
API_BASE = "https://api.telegram.org"


def _token_and_chat() -> tuple[str, str]:
    return os.environ.get("TELEGRAM_BOT_TOKEN", "").strip(), os.environ.get("TELEGRAM_CHAT_ID", "").strip()


def _topic_id(env_name: str) -> int | None:
    raw = os.environ.get(env_name, "").strip()
    return int(raw) if raw.isdigit() else None


def load_queue() -> dict[str, Any]:
    return json.loads(QUEUE_PATH.read_text(encoding="utf-8")) if QUEUE_PATH.exists() else {"items": []}


def save_queue(data: dict[str, Any]) -> None:
    QUEUE_PATH.parent.mkdir(parents=True, exist_ok=True)
    QUEUE_PATH.write_text(json.dumps(data, indent=2), encoding="utf-8")


def enqueue_telegram_video(
    story_id: str,
    title: str,
    description: str,
    tags: list[str],
    category: str,
    file_id: str,
    message_id: int,
    duration_seconds: float,
) -> None:
    data = load_queue()
    items = data.setdefault("items", [])
    if any(i.get("story_id") == story_id for i in items):
        return
    items.append(
        {
            "story_id": story_id,
            "title": title,
            "description": description,
            "tags": tags,
            "category": category,
            "telegram_file_id": file_id,
            "telegram_message_id": message_id,
            "duration_seconds": duration_seconds,
            "status": "pending",
            "created_at": datetime.now(timezone.utc).isoformat(),
            "youtube_id": None,
            "uploaded_at": None,
        }
    )
    save_queue(data)


def get_next_pending_item() -> dict[str, Any] | None:
    for item in load_queue().get("items", []):
        if item.get("status") == "pending" and item.get("telegram_file_id"):
            return item
    return None


def mark_queue_item_uploaded(story_id: str, youtube_id: str) -> None:
    data = load_queue()
    for item in data.get("items", []):
        if item.get("story_id") == story_id:
            item["status"] = "uploaded"
            item["youtube_id"] = youtube_id
            item["uploaded_at"] = datetime.now(timezone.utc).isoformat()
            break
    save_queue(data)


def _compress_for_telegram(src_mp4: Path) -> Path:
    """Create a 720p compressed copy under Telegram's 50 MB Bot API limit when needed."""
    dst = src_mp4.with_name(src_mp4.stem + "_tg720p.mp4")
    subprocess.run(
        [
            "ffmpeg", "-y", "-loglevel", "error", "-i", str(src_mp4),
            "-vf", "scale=1280:720", "-c:v", "libx264", "-preset", "fast", "-crf", "28",
            "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart", str(dst),
        ],
        check=True,
    )
    return dst


def send_ready_video(video_path: Path, metadata: dict[str, Any]) -> dict[str, Any] | None:
    token, chat_id = _token_and_chat()
    if not (token and chat_id):
        print("[telegram] Telegram secrets not set — skipping backup upload.")
        return None

    upload_path = video_path
    size_mb = video_path.stat().st_size / (1024 * 1024)
    note = ""
    if size_mb > 48.0:
        print(f"[telegram] {video_path.name} is {size_mb:.1f} MB — compressing 720p backup for Telegram.")
        upload_path = _compress_for_telegram(video_path)
        note = "\n(Compressed 720p preview; full 1080p in GitHub Artifacts)"

    caption = (
        f"READY FULL VIDEO: {metadata['title']}\n"
        f"Env: {metadata.get('environment', 'custom')}\n"
        f"Duration: {metadata.get('duration_seconds', 0):.1f}s{note}"
    )[:1000]

    form: dict[str, Any] = {"chat_id": chat_id, "caption": caption, "supports_streaming": "true"}
    tid = _topic_id("TELEGRAM_READY_TOPIC_ID")
    if tid is not None:
        form["message_thread_id"] = tid

    with upload_path.open("rb") as vf:
        resp = requests.post(
            f"{API_BASE}/bot{token}/sendVideo",
            data=form,
            files={"video": (upload_path.name, vf, "video/mp4")},
            timeout=240,
        )
    resp.raise_for_status()
    payload = resp.json()
    if not payload.get("ok"):
        raise RuntimeError(f"Telegram sendVideo failed: {payload}")

    msg = payload["result"]
    vobj = msg.get("video") or msg.get("document") or {}
    file_id = vobj.get("file_id", "")
    message_id = int(msg.get("message_id", 0))
    enqueue_telegram_video(
        metadata["id"], metadata["title"], metadata["description"],
        metadata.get("tags", []), metadata.get("category", "Science & Technology"),
        file_id, message_id, float(metadata.get("duration_seconds", 0)),
    )
    return {"message_id": message_id, "file_id": file_id}


def send_failure_alert(step_name: str, error_text: str, run_url: str = "") -> None:
    token, chat_id = _token_and_chat()
    if not (token and chat_id):
        print(f"[telegram] Alert skipped: {step_name} -> {error_text}")
        return
    body = f"FAILED: full-animated-videos\nStep: {step_name}\nError: {str(error_text)[:1200]}"
    if run_url:
        body += f"\nRun: {run_url}"
    payload: dict[str, Any] = {"chat_id": chat_id, "text": body}
    tid = _topic_id("TELEGRAM_FAILED_TOPIC_ID")
    if tid is not None:
        payload["message_thread_id"] = tid
    try:
        requests.post(f"{API_BASE}/bot{token}/sendMessage", json=payload, timeout=30)
    except Exception:
        pass


def send_status_message(text: str, topic_env: str = "TELEGRAM_READY_TOPIC_ID") -> None:
    token, chat_id = _token_and_chat()
    if not (token and chat_id):
        return
    payload: dict[str, Any] = {"chat_id": chat_id, "text": text[:3900]}
    tid = _topic_id(topic_env)
    if tid is not None:
        payload["message_thread_id"] = tid
    try:
        requests.post(f"{API_BASE}/bot{token}/sendMessage", json=payload, timeout=30)
    except Exception:
        pass


def download_telegram_file(file_id: str, out_path: Path) -> Path:
    token, _ = _token_and_chat()
    if not token:
        raise RuntimeError("TELEGRAM_BOT_TOKEN required.")
    info = requests.get(f"{API_BASE}/bot{token}/getFile", params={"file_id": file_id}, timeout=30).json()
    dl_url = f"{API_BASE}/file/bot{token}/{info['result']['file_path']}"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with requests.get(dl_url, stream=True, timeout=240) as r:
        r.raise_for_status()
        with out_path.open("wb") as f:
            for chunk in r.iter_content(chunk_size=1024 * 256):
                if chunk:
                    f.write(chunk)
    return out_path
