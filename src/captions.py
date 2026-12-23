"""Clean 16:9 widescreen ASS subtitle generator with subtle active-word highlight."""

from __future__ import annotations

from pathlib import Path
from typing import Any


def _fmt_time(seconds: float) -> str:
    seconds = max(0.0, seconds)
    hrs = int(seconds // 3600)
    mins = int((seconds % 3600) // 60)
    secs = int(seconds % 60)
    cs = int(round((seconds - int(seconds)) * 100))
    if cs >= 100:
        cs = 99
    return f"{hrs}:{mins:02d}:{secs:02d}.{cs:02d}"


def _esc(text: str) -> str:
    return text.replace("\\", "").replace("{", "(").replace("}", ")")


def generate_ass_captions(
    timings: list[dict[str, Any]],
    out_ass: Path,
    highlight_hex: str = "#FBBF24",
    font_name: str = "DejaVu Sans",
) -> Path:
    h = highlight_hex.lstrip("#")
    r, g, b = h[0:2], h[2:4], h[4:6]
    ass_highlight = f"&H00{b}{g}{r}&"
    ass_white = "&H00FFFFFF&"

    header = f"""[Script Info]
ScriptType: v4.00+
PlayResX: 1920
PlayResY: 1080
WrapStyle: 0
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,{font_name},40,{ass_white},{ass_highlight},&H00090D16&,&H80000000&,1,0,0,0,100,100,0.5,0,1,4,1.5,2,140,140,56,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""

    all_words: list[dict[str, Any]] = []
    for scene in timings:
        for w in scene.get("words", []):
            parts = [p for p in str(w["word"]).replace("—", " ").replace("--", " ").split() if p]
            if len(parts) <= 1:
                all_words.append(w)
            else:
                dur = max(0.05, float(w["end"]) - float(w["start"])) / len(parts)
                for pi, p in enumerate(parts):
                    all_words.append(
                        {
                            "word": p,
                            "start": round(float(w["start"]) + pi * dur, 4),
                            "end": round(float(w["start"]) + (pi + 1) * dur, 4),
                        }
                    )

    chunks: list[list[dict[str, Any]]] = []
    cur: list[dict[str, Any]] = []
    cur_len = 0
    for w in all_words:
        wlen = len(str(w["word"]))
        if cur and (len(cur) >= 7 or cur_len + 1 + wlen > 48):
            chunks.append(cur)
            cur = [w]
            cur_len = wlen
        else:
            cur.append(w)
            cur_len += wlen + (1 if len(cur) > 1 else 0)
    if cur:
        chunks.append(cur)

    events: list[str] = []
    for ci, chunk in enumerate(chunks):
        for active_idx, active_word in enumerate(chunk):
            start = float(active_word["start"])
            if active_idx + 1 < len(chunk):
                end = float(chunk[active_idx + 1]["start"])
            elif ci + 1 < len(chunks):
                end = min(float(active_word["end"]) + 0.14, float(chunks[ci + 1][0]["start"]))
            else:
                end = float(active_word["end"]) + 0.28
            if end <= start:
                end = start + 0.12

            parts = []
            for wi, w in enumerate(chunk):
                token = _esc(str(w["word"]))
                if wi == active_idx:
                    parts.append(f"{{\\c{ass_highlight}}}{token}{{\\c{ass_white}}}")
                else:
                    parts.append(token)
            events.append(
                f"Dialogue: 0,{_fmt_time(start)},{_fmt_time(end)},Default,,0,0,0,,{' '.join(parts)}"
            )

    out_ass.write_text(header + "\n".join(events) + "\n", encoding="utf-8")
    return out_ass
