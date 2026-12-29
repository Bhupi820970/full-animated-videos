"""Procedural copyright-free ambient music + punchy SFX (whoosh, pop, sub-impact) mixer."""

from __future__ import annotations

import subprocess
import wave
from pathlib import Path
from typing import Any

import numpy as np

SAMPLE_RATE = 44100


def _write_wav(path: Path, stereo: np.ndarray) -> None:
    clipped = np.clip(stereo, -0.98, 0.98)
    pcm = (clipped * 32767.0).astype(np.int16)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(SAMPLE_RATE)
        wf.writeframes(pcm.tobytes())


def generate_ambient_bed(
    duration: float,
    cut_times: list[float],
    out_wav: Path,
) -> Path:
    n = int(np.ceil(duration * SAMPLE_RATE)) + SAMPLE_RATE // 4
    t = np.linspace(0, n / SAMPLE_RATE, n, endpoint=False)

    chords = [
        (55.00, 110.00, 164.81, 246.94, 329.63),
        (43.65, 87.31, 130.81, 196.00, 261.63),
        (49.00, 98.00, 146.83, 220.00, 293.66),
        (36.71, 73.42, 110.00, 164.81, 220.00),
    ]
    seg_len = max(duration / max(1, len(chords)), 6.0)
    left = np.zeros(n, dtype=np.float64)
    right = np.zeros(n, dtype=np.float64)

    for ci in range(int(np.ceil(duration / seg_len)) + 1):
        freqs = chords[ci % len(chords)]
        start_t = ci * seg_len
        end_t = min((ci + 1) * seg_len, duration + 0.5)
        if start_t >= duration + 0.5:
            break
        mask = (t >= max(0.0, start_t - 1.5)) & (t <= end_t + 1.5)
        mt = t[mask]
        fade_in = np.clip((mt - (start_t - 1.5)) / 2.2, 0.0, 1.0)
        fade_out = np.clip(((end_t + 1.5) - mt) / 2.2, 0.0, 1.0)
        env = np.sin(fade_in * np.pi / 2.0) * np.sin(fade_out * np.pi / 2.0)
        for fi, freq in enumerate(freqs):
            detune = 0.28 * (fi - 2)
            lfo = 0.72 + 0.28 * np.sin(2 * np.pi * (0.11 + fi * 0.03) * mt + fi)
            amp = 0.10 / (fi * 0.55 + 1.0)
            left[mask] += amp * env * lfo * np.sin(2 * np.pi * (freq - detune * 0.25) * mt)
            right[mask] += amp * env * lfo * np.sin(2 * np.pi * (freq + detune * 0.25) * mt + 0.4)

    # Subtle pulsing bass groove for momentum
    pulse_env = (np.sin(2 * np.pi * 1.1 * t) * 0.5 + 0.5) ** 4
    sub = 0.07 * pulse_env * np.sin(2 * np.pi * 55.0 * t)
    left += sub
    right += sub

    # Punchy SFX at every shot cut: alternate whoosh + subtle impact + crisp pop
    rng = np.random.default_rng(77)
    for ci, st in enumerate(cut_times):
        if ci == 0:
            continue
        i0 = max(0, int((st - 0.12) * SAMPLE_RATE))
        sfx_len = int(0.38 * SAMPLE_RATE)
        if i0 + sfx_len >= n:
            continue
        wt = np.linspace(0, 0.38, sfx_len)

        # Airy whoosh sweep
        noise = rng.normal(0, 1, sfx_len)
        noise = np.convolve(noise, np.ones(14) / 14, mode="same")
        w_env = np.sin(np.linspace(0, np.pi, sfx_len)) ** 2
        whoosh = 0.055 * w_env * noise

        # Crisp pop / chime accent
        if ci % 3 == 0:
            # Subtle low impact boom on major visual switches
            f_inst = 95.0 * np.exp(-wt * 6.5) + 38.0
            phase = 2 * np.pi * np.cumsum(f_inst) / SAMPLE_RATE
            pop = 0.095 * np.exp(-wt * 7.5) * np.sin(phase)
        else:
            pop_f = 520.0 if ci % 2 == 0 else 660.0
            pop = 0.045 * np.exp(-wt * 14.0) * np.sin(2 * np.pi * pop_f * wt)

        left[i0 : i0 + sfx_len] += whoosh * 0.9 + pop
        right[i0 : i0 + sfx_len] += whoosh * 1.1 + pop

    fi_n = min(int(0.8 * SAMPLE_RATE), n)
    fo_n = min(int(1.6 * SAMPLE_RATE), n)
    left[:fi_n] *= np.linspace(0, 1, fi_n)
    right[:fi_n] *= np.linspace(0, 1, fi_n)
    left[-fo_n:] *= np.linspace(1, 0, fo_n)
    right[-fo_n:] *= np.linspace(1, 0, fo_n)

    _write_wav(out_wav, np.stack([left, right], axis=1))
    return out_wav


def build_mixed_audio(
    timings: list[dict[str, Any]],
    total_duration: float,
    work_dir: Path,
    cut_times: list[float] | None = None,
) -> Path:
    audio_dir = work_dir / "audio"
    padded_paths: list[Path] = []

    for t in timings:
        src_mp3 = Path(t["mp3"])
        dst_wav = audio_dir / f"scene_{t['index']:02d}_pad.wav"
        dur = float(t["duration"])
        subprocess.run(
            [
                "ffmpeg", "-y", "-loglevel", "error",
                "-i", str(src_mp3),
                "-af", f"apad=whole_dur={dur:.4f}",
                "-ar", str(SAMPLE_RATE), "-ac", "2",
                str(dst_wav),
            ],
            check=True,
        )
        padded_paths.append(dst_wav)

    concat_list = audio_dir / "concat.txt"
    concat_list.write_text("\n".join(f"file '{p.resolve()}'" for p in padded_paths), encoding="utf-8")

    voice_wav = audio_dir / "voice_full.wav"
    subprocess.run(
        ["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(concat_list), "-c", "copy", str(voice_wav)],
        check=True,
    )

    bed_wav = audio_dir / "ambient_bed.wav"
    sfx_cuts = cut_times if cut_times is not None else [float(t["start"]) for t in timings]
    generate_ambient_bed(duration=total_duration, cut_times=sfx_cuts, out_wav=bed_wav)

    mixed_mp3 = audio_dir / "final_audio.mp3"
    subprocess.run(
        [
            "ffmpeg", "-y", "-loglevel", "error",
            "-i", str(voice_wav), "-i", str(bed_wav),
            "-filter_complex",
            (
                "[0:a]volume=1.35,acompressor=threshold=-18dB:ratio=3:attack=5:release=60[v];"
                "[1:a]volume=0.25[m];"
                "[v][m]amix=inputs=2:duration=first:dropout_transition=2,"
                "loudnorm=I=-14:TP=-1.5:LRA=11[out]"
            ),
            "-map", "[out]",
            "-c:a", "libmp3lame", "-b:a", "192k",
            str(mixed_mp3),
        ],
        check=True,
    )
    return mixed_mp3
