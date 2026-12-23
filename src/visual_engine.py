"""Manim CE 16:9 (1920x1080) multi-environment animated explainer engine.

Every video AND every scene can specify its own distinct procedural environment
(gradient backdrop + atmospheric geometry + drifting particles) so no two videos
ever look like the same static background.

Uses Pango/Text (no LaTeX required) for fast, reliable GitHub Actions rendering.
"""

from __future__ import annotations

import json
import math
import os
import random
from pathlib import Path
from typing import Any

import numpy as np
from manim import (
    DOWN,
    LEFT,
    ORIGIN,
    RIGHT,
    UP,
    Arc,
    Arrow,
    Circle,
    Create,
    DashedLine,
    Dot,
    Ellipse,
    FadeIn,
    FadeOut,
    GrowFromCenter,
    LaggedStart,
    Line,
    ManimColor,
    MoveAlongPath,
    ParametricFunction,
    Polygon,
    Rectangle,
    RegularPolygon,
    RoundedRectangle,
    Scene,
    Text,
    VGroup,
    ValueTracker,
    Write,
    always_redraw,
    config,
    linear,
    rate_functions,
    there_and_back,
)

# Widescreen 16:9 Full HD configuration
config.pixel_width = 1920
config.pixel_height = 1080
config.frame_width = 16.0
config.frame_height = 9.0
config.frame_rate = 30
config.background_color = "#050814"

FONT_MAIN = "DejaVu Sans"

ENVIRONMENTS: dict[str, dict[str, Any]] = {
    "neural_nebula": {
        "stops": ["#07051A", "#120B32", "#1C1147", "#0B1736"],
        "primary": "#A855F7",
        "secondary": "#38BDF8",
        "accent": "#F472B6",
        "success": "#34D399",
        "danger": "#FB7185",
        "pattern": "constellation",
    },
    "solar_horizon": {
        "stops": ["#1A0812", "#3B1024", "#7C2D12", "#B45309"],
        "primary": "#FBBF24",
        "secondary": "#FB7185",
        "accent": "#FDBA74",
        "success": "#34D399",
        "danger": "#EF4444",
        "pattern": "horizon_glow",
    },
    "ocean_depth": {
        "stops": ["#02101A", "#052236", "#083A52", "#0B5563"],
        "primary": "#22D3EE",
        "secondary": "#34D399",
        "accent": "#60A5FA",
        "success": "#4ADE80",
        "danger": "#FB7185",
        "pattern": "ocean_bubbles",
    },
    "quantum_grid": {
        "stops": ["#040B14", "#061526", "#0A2540", "#083344"],
        "primary": "#00E5FF",
        "secondary": "#FFB300",
        "accent": "#A78BFA",
        "success": "#10B981",
        "danger": "#FB7185",
        "pattern": "perspective_grid",
    },
    "aurora_sky": {
        "stops": ["#030A18", "#071B2E", "#0C2D3E", "#12264A"],
        "primary": "#2DD4BF",
        "secondary": "#818CF8",
        "accent": "#34D399",
        "success": "#4ADE80",
        "danger": "#FB7185",
        "pattern": "aurora_waves",
    },
    "amber_studio": {
        "stops": ["#120D08", "#24190F", "#3B2814", "#1F160C"],
        "primary": "#F59E0B",
        "secondary": "#FDE68A",
        "accent": "#FB923C",
        "success": "#34D399",
        "danger": "#F87171",
        "pattern": "light_beams",
    },
    "crimson_lab": {
        "stops": ["#14050B", "#2A0A17", "#3D1022", "#1B0712"],
        "primary": "#FB7185",
        "secondary": "#FBBF24",
        "accent": "#C084FC",
        "success": "#34D399",
        "danger": "#EF4444",
        "pattern": "radial_rings",
    },
    "mint_blueprint": {
        "stops": ["#04120F", "#07241D", "#0B382D", "#061D18"],
        "primary": "#10B981",
        "secondary": "#FBBF24",
        "accent": "#2DD4BF",
        "success": "#4ADE80",
        "danger": "#FB7185",
        "pattern": "hex_mesh",
    },
}


def _color(env: dict[str, Any], token: str, fallback: str = "#38BDF8") -> str:
    if token.startswith("#"):
        return token
    return str(env.get(token, fallback))


def _glow_circle(radius: float, color: str, fill_opacity: float = 0.25) -> VGroup:
    g = VGroup()
    for mult, op in ((1.75, 0.07), (1.38, 0.14), (1.14, 0.22)):
        g.add(Circle(radius=radius * mult, stroke_width=0, fill_color=color, fill_opacity=op))
    g.add(Circle(radius=radius, stroke_color=color, stroke_width=3.5, fill_color=color, fill_opacity=fill_opacity))
    return g


def _safe_text(
    content: str,
    font_size: int = 32,
    color: str = "#FFFFFF",
    weight: str = "BOLD",
    max_width: float = 12.6,
    line_spacing: float = 1.08,
) -> VGroup | Text:
    text_str = str(content)
    if "\n" in text_str:
        mobs = [
            Text(ln if ln.strip() else " ", font=FONT_MAIN, font_size=font_size, color=color, weight=weight)
            for ln in text_str.split("\n")
        ]
        grp = VGroup(*mobs).arrange(DOWN, buff=max(0.12, font_size * 0.0055 * line_spacing), aligned_edge=ORIGIN)
        if grp.width > max_width:
            grp.scale_to_fit_width(max_width)
        return grp
    txt = Text(text_str, font=FONT_MAIN, font_size=font_size, color=color, weight=weight)
    if txt.width > max_width:
        txt.scale_to_fit_width(max_width)
    return txt


def _build_environment_bg(env_name: str, seed: int) -> VGroup:
    env = ENVIRONMENTS.get(env_name, ENVIRONMENTS["neural_nebula"])
    stops = env["stops"]
    primary = env["primary"]
    secondary = env["secondary"]
    accent = env["accent"]
    pattern = env.get("pattern", "constellation")
    rng = random.Random(seed)

    bg = VGroup()
    # Smooth horizontal gradient bands across 16:9 viewport
    n_bands = 14
    bh = 9.2 / n_bands
    def _lerp_hex(c1: str, c2: str, t: float) -> str:
        c1, c2 = c1.lstrip("#"), c2.lstrip("#")
        rgb = [int(int(c1[i:i+2], 16) * (1 - t) + int(c2[i:i+2], 16) * t) for i in (0, 2, 4)]
        return f"#{rgb[0]:02x}{rgb[1]:02x}{rgb[2]:02x}"

    for i in range(n_bands):
        frac = i / max(1, n_bands - 1)
        pos = frac * (len(stops) - 1)
        s0 = min(len(stops) - 2, int(pos))
        lt = pos - s0
        col = _lerp_hex(stops[s0], stops[s0 + 1], lt)
        y = 4.6 - bh * (i + 0.5)
        bg.add(
            Rectangle(width=16.4, height=bh + 0.08, fill_color=col, fill_opacity=1.0, stroke_width=0).move_to(
                np.array([0, y, 0])
            )
        )

    # Distinct atmospheric artwork per environment
    if pattern == "perspective_grid":
        hy = -1.1
        bg.add(Line(LEFT * 8.2 + UP * hy, RIGHT * 8.2 + UP * hy, stroke_color=primary, stroke_width=2.5, stroke_opacity=0.45))
        for x in np.linspace(-11.0, 11.0, 15):
            bg.add(Line(np.array([x, -4.7, 0]), np.array([x * 0.14, hy, 0]), stroke_color=primary, stroke_width=1.4, stroke_opacity=0.22))
        for k in range(1, 9):
            y = hy - (k ** 1.48) * 0.19
            if y < -4.7:
                break
            bg.add(Line(LEFT * 8.2 + UP * y, RIGHT * 8.2 + UP * y, stroke_color=primary, stroke_width=1.4, stroke_opacity=0.2))
        for _ in range(32):
            bg.add(Dot(np.array([rng.uniform(-7.6, 7.6), rng.uniform(-0.8, 4.2), 0]), radius=rng.uniform(0.025, 0.06), color=secondary, fill_opacity=rng.uniform(0.18, 0.55)))

    elif pattern == "ocean_bubbles":
        for bx in (-4.8, -1.2, 2.8, 5.8):
            beam = Polygon(
                np.array([bx - 0.5, 4.7, 0]),
                np.array([bx + 0.5, 4.7, 0]),
                np.array([bx + 2.4, -4.7, 0]),
                np.array([bx + 0.2, -4.7, 0]),
                fill_color=primary, fill_opacity=0.05, stroke_width=0,
            )
            bg.add(beam)
        for _ in range(28):
            r = rng.uniform(0.06, 0.24)
            bg.add(Circle(radius=r, stroke_color="#BAE6FD", stroke_width=1.8, stroke_opacity=rng.uniform(0.14, 0.35), fill_color=primary, fill_opacity=0.05).move_to(np.array([rng.uniform(-7.5, 7.5), rng.uniform(-4.2, 4.2), 0])))

    elif pattern == "aurora_waves":
        for wi, (wc, wy, op) in enumerate(((primary, 2.6, 0.12), (secondary, 1.8, 0.10), (accent, 3.2, 0.09))):
            curve = ParametricFunction(
                lambda x, wy=wy, wi=wi: np.array([x, wy + 0.55 * math.sin(0.55 * x + wi * 1.4), 0]),
                t_range=[-8.2, 8.2, 0.2],
                stroke_color=wc, stroke_width=28, stroke_opacity=op,
            )
            bg.add(curve)
        for _ in range(38):
            bg.add(Dot(np.array([rng.uniform(-7.6, 7.6), rng.uniform(-4.2, 4.2), 0]), radius=rng.uniform(0.02, 0.05), color="#FFFFFF", fill_opacity=rng.uniform(0.15, 0.6)))

    elif pattern == "horizon_glow":
        for rad, op in ((5.8, 0.07), (4.1, 0.10), (2.7, 0.13)):
            bg.add(Circle(radius=rad, stroke_width=0, fill_color=primary, fill_opacity=op).move_to(np.array([0, -2.9, 0])))
        for _ in range(24):
            bg.add(Circle(radius=rng.uniform(0.08, 0.28), stroke_width=0, fill_color=accent, fill_opacity=rng.uniform(0.05, 0.14)).move_to(np.array([rng.uniform(-7.5, 7.5), rng.uniform(-4.0, 4.0), 0])))

    elif pattern == "light_beams":
        for bx in (-5.5, -1.5, 3.0):
            bg.add(Polygon(
                np.array([bx, 4.8, 0]), np.array([bx + 1.6, 4.8, 0]),
                np.array([bx + 4.8, -4.8, 0]), np.array([bx + 2.4, -4.8, 0]),
                fill_color=primary, fill_opacity=0.045, stroke_width=0,
            ))
        for _ in range(30):
            bg.add(Dot(np.array([rng.uniform(-7.6, 7.6), rng.uniform(-4.1, 4.1), 0]), radius=rng.uniform(0.02, 0.055), color=secondary, fill_opacity=rng.uniform(0.14, 0.45)))

    elif pattern == "radial_rings":
        for r, op in ((1.8, 0.12), (3.1, 0.09), (4.6, 0.07), (6.2, 0.05)):
            bg.add(Circle(radius=r, stroke_color=primary, stroke_width=2.0, stroke_opacity=op).move_to(ORIGIN))
        for _ in range(26):
            bg.add(Dot(np.array([rng.uniform(-7.5, 7.5), rng.uniform(-4.1, 4.1), 0]), radius=rng.uniform(0.025, 0.06), color=secondary, fill_opacity=rng.uniform(0.15, 0.45)))

    elif pattern == "hex_mesh":
        for _ in range(16):
            hx = rng.uniform(-7.2, 7.2)
            hy = rng.uniform(-3.8, 3.8)
            bg.add(RegularPolygon(n=6, radius=rng.uniform(0.35, 0.95), stroke_color=primary, stroke_width=1.6, stroke_opacity=rng.uniform(0.08, 0.22), fill_opacity=0).move_to(np.array([hx, hy, 0])))

    else:
        # constellation / neural_nebula
        pts = [np.array([rng.uniform(-7.4, 7.4), rng.uniform(-4.0, 4.0), 0]) for _ in range(20)]
        for i in range(len(pts)):
            for j in range(i + 1, len(pts)):
                if np.linalg.norm(pts[i] - pts[j]) < 3.4:
                    bg.add(Line(pts[i], pts[j], stroke_color=secondary, stroke_width=1.2, stroke_opacity=0.14))
        for p in pts:
            bg.add(Dot(p, radius=rng.uniform(0.04, 0.09), color=primary if rng.random() > 0.45 else accent, fill_opacity=rng.uniform(0.25, 0.65)))

    return bg


class FullAnimatedVideoScene(Scene):
    def construct(self) -> None:
        story_path = Path(os.environ["STORY_JSON_PATH"])
        timings_path = Path(os.environ["TIMINGS_JSON_PATH"])
        story: dict[str, Any] = json.loads(story_path.read_text(encoding="utf-8"))
        timings: list[dict[str, Any]] = json.loads(timings_path.read_text(encoding="utf-8"))

        default_env_name = str(story.get("environment", "neural_nebula")).lower()
        total_scenes = len(story["scenes"])

        for idx, (scene_data, timing) in enumerate(zip(story["scenes"], timings)):
            dur = float(timing["duration"])
            stype = scene_data.get("type", "chapter_hero")
            env_name = str(scene_data.get("environment", default_env_name)).lower()
            self.env = ENVIRONMENTS.get(env_name, ENVIRONMENTS["neural_nebula"])
            scene_color = _color(self.env, scene_data.get("color", "primary"))

            # Unique animated environment per scene!
            bg = _build_environment_bg(env_name, seed=100 + idx * 37 + len(story.get("id", "")))
            self.add(bg)

            self._scene_spent = 0.0
            self._scene_dur = dur

            if stype == "chapter_hero":
                fg = self._render_chapter_hero(scene_data, scene_color)
            elif stype == "token_splitter":
                fg = self._render_token_splitter(scene_data, scene_color)
            elif stype == "neural_layers":
                fg = self._render_neural_layers(scene_data, scene_color)
            elif stype == "probability_bars":
                fg = self._render_probability_bars(scene_data, scene_color)
            elif stype == "concept_pipeline":
                fg = self._render_concept_pipeline(scene_data, scene_color)
            elif stype == "split_compare":
                fg = self._render_split_compare(scene_data, scene_color)
            elif stype == "radial_focus":
                fg = self._render_radial_focus(scene_data, scene_color)
            elif stype == "wave_spectrum":
                fg = self._render_wave_spectrum(scene_data, scene_color)
            elif stype == "big_stat":
                fg = self._render_big_stat(scene_data, scene_color)
            elif stype == "timeline_arc":
                fg = self._render_timeline_arc(scene_data, scene_color)
            elif stype == "takeaway_grid":
                fg = self._render_takeaway_grid(scene_data, scene_color)
            else:
                fg = self._render_chapter_hero(scene_data, scene_color)

            # Hold content on screen until right before the cut, then transition cleanly
            if idx < total_scenes - 1:
                out_t = 0.30
                hold_t = self._remaining() - out_t
                if hold_t > 0.02:
                    self.wait(hold_t)
                    self._scene_spent += hold_t
                self._play(FadeOut(fg, shift=UP * 0.2), run_time=min(out_t, max(0.08, self._remaining())))
                self.remove(bg)
            else:
                rem = self._remaining()
                if rem > 0.02:
                    self.wait(rem)
                    self._scene_spent += rem

    def _remaining(self) -> float:
        return max(0.0, self._scene_dur - self._scene_spent)

    def _play(self, *anims, run_time: float = 0.6, **kwargs) -> None:
        rt = max(0.05, run_time)
        self.play(*anims, run_time=rt, **kwargs)
        self._scene_spent += rt

    def _header(self, title: str, color: str, kicker: str = "") -> VGroup:
        g = VGroup()
        y_main = 3.55
        if kicker:
            k = _safe_text(kicker.upper(), font_size=18, color="#CBD5E1", weight="NORMAL", max_width=8.0)
            k.move_to(np.array([0, 4.02, 0]))
            g.add(k)
        t = _safe_text(title.upper(), font_size=34, color=color, max_width=13.2).move_to(np.array([0, y_main, 0]))
        u = Line(LEFT * 1.8, RIGHT * 1.8, color=color, stroke_width=3.5).next_to(t, DOWN, buff=0.14)
        g.add(t, u)
        return g

    # ---------- 1. Chapter Hero ----------
    def _render_chapter_hero(self, data: dict[str, Any], color: str) -> VGroup:
        badge_str = str(data.get("badge", "DEEP DIVE")).upper()
        bt = _safe_text(badge_str, font_size=20, color="#060913", max_width=5.0)
        bb = RoundedRectangle(corner_radius=0.22, width=bt.width + 0.7, height=0.52, fill_color=color, fill_opacity=1.0, stroke_width=0)
        badge = VGroup(bb, bt).move_to(np.array([0, 2.35, 0]))

        headline = _safe_text(data.get("headline", "HOW IT WORKS"), font_size=58, color="#FFFFFF", max_width=13.0, line_spacing=1.18).move_to(np.array([0, 0.55, 0]))
        sub = _safe_text(data.get("subline", ""), font_size=26, color="#E2E8F0", weight="NORMAL", max_width=11.5).move_to(np.array([0, -1.25, 0]))

        halo = _glow_circle(2.4, color, fill_opacity=0.06).move_to(np.array([0, 0.55, 0]))

        self._play(GrowFromCenter(halo), FadeIn(badge, shift=DOWN * 0.2), run_time=0.65)
        self._play(FadeIn(headline, shift=UP * 0.3), run_time=0.75)
        self._play(FadeIn(sub, shift=UP * 0.2), run_time=0.45)

        rem = self._remaining() - 0.35
        while rem > 1.8:
            self._play(halo.animate.scale(1.12), run_time=min(1.6, rem * 0.5), rate_func=there_and_back)
            rem = self._remaining() - 0.35
        return VGroup(halo, badge, headline, sub)

    # ---------- 2. Token Splitter ----------
    def _render_token_splitter(self, data: dict[str, Any], color: str) -> VGroup:
        header = self._header(data.get("title", "BREAKING TEXT INTO TOKENS"), color, data.get("kicker", "STEP 1"))
        sentence = str(data.get("sentence", "Why is the sky blue?"))
        tokens = data.get("tokens", sentence.split())[:6]
        ids = data.get("token_ids", [1482, 318, 262, 6766, 4171, 30])

        src_box = RoundedRectangle(corner_radius=0.2, width=10.5, height=1.05, fill_color="#0F172A", fill_opacity=0.88, stroke_color=color, stroke_width=3).move_to(np.array([0, 1.9, 0]))
        src_txt = _safe_text(f'"{sentence}"', font_size=30, color="#FFFFFF", max_width=9.8).move_to(src_box.get_center())

        self._play(FadeIn(header, shift=DOWN * 0.15), FadeIn(src_box), Write(src_txt), run_time=0.75)

        n = len(tokens)
        palette = [color, _color(self.env, "secondary"), _color(self.env, "accent"), _color(self.env, "success")]
        spacing = min(2.15, 13.0 / max(n, 1))
        xs = [(i - (n - 1) / 2.0) * spacing for i in range(n)]

        tok_group = VGroup()
        id_group = VGroup()
        arrows = VGroup()

        for i, tok in enumerate(tokens):
            tc = palette[i % len(palette)]
            pill = RoundedRectangle(corner_radius=0.18, width=spacing - 0.24, height=0.95, fill_color="#0F172A", fill_opacity=0.92, stroke_color=tc, stroke_width=3.5).move_to(np.array([xs[i], 0.15, 0]))
            pt = _safe_text(str(tok), font_size=24, color="#FFFFFF", max_width=spacing - 0.48).move_to(pill.get_center())
            tok_group.add(VGroup(pill, pt))

            tid = str(ids[i] if i < len(ids) else 1000 + i * 37)
            id_box = RoundedRectangle(corner_radius=0.14, width=spacing - 0.34, height=0.75, fill_color=tc, fill_opacity=0.22, stroke_color=tc, stroke_width=2.5).move_to(np.array([xs[i], -1.65, 0]))
            it = _safe_text(tid, font_size=22, color=tc, max_width=spacing - 0.55).move_to(id_box.get_center())
            id_group.add(VGroup(id_box, it))

            arrows.add(Arrow(np.array([xs[i], -0.38, 0]), np.array([xs[i], -1.2, 0]), color=tc, buff=0.05, stroke_width=3))

        self._play(LaggedStart(*[GrowFromCenter(tg) for tg in tok_group], lag_ratio=0.12), run_time=0.95)
        self._play(LaggedStart(*[Create(a) for a in arrows], lag_ratio=0.08), LaggedStart(*[FadeIn(ig, shift=UP * 0.2) for ig in id_group], lag_ratio=0.12), run_time=0.95)

        return VGroup(header, src_box, src_txt, tok_group, arrows, id_group)

    # ---------- 3. Multi-Layer Neural Network ----------
    def _render_neural_layers(self, data: dict[str, Any], color: str) -> VGroup:
        header = self._header(data.get("title", "ATTENTION & NEURAL LAYERS"), color, data.get("kicker", "INSIDE THE MODEL"))
        layer_sizes = data.get("layers", [4, 6, 6, 3])[:4]
        layer_labels = data.get("layer_labels", ["INPUT", "ATTENTION", "DEEP LAYER", "OUTPUT"])

        xs = np.linspace(-5.1, 5.1, len(layer_sizes))
        node_cols: list[list[np.ndarray]] = []
        nodes_mob = VGroup()
        edges_mob = VGroup()
        labels_mob = VGroup()

        sec = _color(self.env, "secondary")
        acc = _color(self.env, "accent")
        col_palette = [sec, color, acc, _color(self.env, "success")]

        for li, sz in enumerate(layer_sizes):
            sz = max(2, min(7, int(sz)))
            ys = np.linspace(-1.75, 1.95, sz)
            pts = [np.array([xs[li], y, 0]) for y in ys]
            node_cols.append(pts)
            lc = col_palette[li % len(col_palette)]
            for p in pts:
                nodes_mob.add(_glow_circle(0.24, lc, fill_opacity=0.88).move_to(p))
            if li < len(layer_labels):
                lbl = _safe_text(layer_labels[li], font_size=20, color="#E2E8F0", max_width=2.6).move_to(np.array([xs[li], -2.55, 0]))
                labels_mob.add(lbl)

        for li in range(len(node_cols) - 1):
            for p1 in node_cols[li]:
                for p2 in node_cols[li + 1]:
                    edges_mob.add(Line(p1, p2, stroke_color="#94A3B8", stroke_width=1.2, stroke_opacity=0.22))

        self._play(FadeIn(header, shift=DOWN * 0.15), Create(edges_mob), run_time=0.85)
        self._play(LaggedStart(*[GrowFromCenter(n) for n in nodes_mob], lag_ratio=0.03), FadeIn(labels_mob), run_time=0.95)

        # Animate glowing signal pulses traveling layer to layer!
        rem = self._remaining() - 0.35
        pulse_groups = VGroup()
        while rem > 1.35:
            pulses = VGroup()
            paths = []
            for li in range(len(node_cols) - 1):
                p1 = random.choice(node_cols[li])
                p2 = random.choice(node_cols[li + 1])
                dot = Dot(p1, radius=0.11, color=col_palette[li % len(col_palette)])
                pulses.add(dot)
                paths.append((dot, Line(p1, p2)))
            self._play(*[MoveAlongPath(d, ln) for d, ln in paths], run_time=0.85)
            self._play(FadeOut(pulses), run_time=0.18)
            rem = self._remaining() - 0.35

        return VGroup(header, edges_mob, nodes_mob, labels_mob, pulse_groups)

    # ---------- 4. Probability Bars ----------
    def _render_probability_bars(self, data: dict[str, Any], color: str) -> VGroup:
        header = self._header(data.get("title", "NEXT WORD PROBABILITY"), color, data.get("kicker", "PREDICTION"))
        candidates = data.get("items", [
            {"label": "blue", "pct": 72},
            {"label": "dark", "pct": 14},
            {"label": "bright", "pct": 9},
            {"label": "clear", "pct": 5},
        ])[:5]

        self._play(FadeIn(header, shift=DOWN * 0.15), run_time=0.45)
        grp = VGroup(header)
        y_top = 1.95
        row_gap = 1.05
        max_w = 8.4

        for i, item in enumerate(candidates):
            y = y_top - i * row_gap
            pct = max(2.0, min(100.0, float(item.get("pct", 10))))
            is_top = i == 0
            bc = _color(self.env, "success") if is_top else _color(self.env, "secondary")
            lbl = _safe_text(str(item.get("label", "")).upper(), font_size=26, color="#FFFFFF" if is_top else "#CBD5E1", max_width=2.8).move_to(np.array([-5.15, y, 0]))
            track = RoundedRectangle(corner_radius=0.16, width=max_w, height=0.58, fill_color="#0F172A", fill_opacity=0.65, stroke_width=0).move_to(np.array([0.85, y, 0]))
            fw = max(0.35, max_w * (pct / 100.0))
            fill = RoundedRectangle(corner_radius=0.16, width=fw, height=0.58, fill_color=bc, fill_opacity=0.92 if is_top else 0.72, stroke_width=0).move_to(np.array([-3.35 + fw / 2.0, y, 0]))
            val = _safe_text(f"{int(round(pct))}%", font_size=24, color=bc if is_top else "#E2E8F0", max_width=1.4).move_to(np.array([5.85, y, 0]))
            self._play(FadeIn(lbl), FadeIn(track), FadeIn(fill, shift=RIGHT * 0.25), Write(val), run_time=0.55)
            grp.add(lbl, track, fill, val)

        return grp

    # ---------- 5. Concept Pipeline (4 stages) ----------
    def _render_concept_pipeline(self, data: dict[str, Any], color: str) -> VGroup:
        header = self._header(data.get("title", "THE FULL PIPELINE"), color, data.get("kicker", "HOW IT CONNECTS"))
        stages = data.get("stages", [])[:4]
        n = max(2, len(stages))
        xs = np.linspace(-5.3, 5.3, n)
        palette = [color, _color(self.env, "secondary"), _color(self.env, "accent"), _color(self.env, "success")]

        self._play(FadeIn(header, shift=DOWN * 0.15), run_time=0.45)
        grp = VGroup(header)
        cards = []
        for i, st in enumerate(stages):
            sc = palette[i % len(palette)]
            box = RoundedRectangle(corner_radius=0.26, width=2.75, height=3.1, fill_color="#0B1324", fill_opacity=0.9, stroke_color=sc, stroke_width=3.5).move_to(np.array([xs[i], 0.25, 0]))
            num = _safe_text(f"0{i+1}", font_size=26, color=sc, max_width=1.2).move_to(np.array([xs[i], 1.25, 0]))
            ttl = _safe_text(st.get("title", ""), font_size=24, color="#FFFFFF", max_width=2.35).move_to(np.array([xs[i], 0.35, 0]))
            sub = _safe_text(st.get("detail", ""), font_size=19, color="#CBD5E1", weight="NORMAL", max_width=2.35).move_to(np.array([xs[i], -0.65, 0]))
            card = VGroup(box, num, ttl, sub)
            cards.append(card)
            grp.add(card)
        self._play(LaggedStart(*[GrowFromCenter(c) for c in cards], lag_ratio=0.16), run_time=1.0)

        arrows = VGroup()
        for i in range(n - 1):
            a = Arrow(np.array([xs[i] + 1.45, 0.25, 0]), np.array([xs[i + 1] - 1.45, 0.25, 0]), color="#FFFFFF", buff=0.04, stroke_width=3.5)
            arrows.add(a)
        self._play(Create(arrows), run_time=0.5)
        grp.add(arrows)
        return grp

    # ---------- 6. Split Compare ----------
    def _render_split_compare(self, data: dict[str, Any], color: str) -> VGroup:
        header = self._header(data.get("title", "SIDE BY SIDE"), color, data.get("kicker", "COMPARISON"))
        left = data.get("left", {})
        right = data.get("right", {})
        lc = _color(self.env, left.get("color", "secondary"))
        rc = _color(self.env, right.get("color", "primary"))

        def _panel(x: float, info: dict[str, Any], pc: str) -> VGroup:
            box = RoundedRectangle(corner_radius=0.3, width=6.0, height=4.4, fill_color="#0B1324", fill_opacity=0.88, stroke_color=pc, stroke_width=4).move_to(np.array([x, -0.05, 0]))
            ttl = _safe_text(str(info.get("label", "")).upper(), font_size=26, color=pc, max_width=5.2).move_to(np.array([x, 1.45, 0]))
            val = _safe_text(str(info.get("value", "")), font_size=46, color="#FFFFFF", max_width=5.2).move_to(np.array([x, 0.25, 0]))
            sub = _safe_text(str(info.get("detail", "")), font_size=22, color="#CBD5E1", weight="NORMAL", max_width=5.2).move_to(np.array([x, -1.05, 0]))
            return VGroup(box, ttl, val, sub)

        p1 = _panel(-3.45, left, lc)
        p2 = _panel(3.45, right, rc)
        vs = _safe_text("VS", font_size=26, color="#FFFFFF", max_width=1.0).move_to(np.array([0, -0.05, 0]))

        self._play(FadeIn(header, shift=DOWN * 0.15), run_time=0.45)
        self._play(FadeIn(p1, shift=RIGHT * 0.35), FadeIn(vs), FadeIn(p2, shift=LEFT * 0.35), run_time=0.85)
        return VGroup(header, p1, vs, p2)

    # ---------- 7. Radial Focus ----------
    def _render_radial_focus(self, data: dict[str, Any], color: str) -> VGroup:
        header = self._header(data.get("title", "CORE MECHANISM"), color, data.get("kicker", "KEY IDEA"))
        center = np.array([-2.6, -0.15, 0])
        core = _glow_circle(1.25, color, fill_opacity=0.28).move_to(center)
        clbl = _safe_text(data.get("core_label", "CORE"), font_size=30, color="#FFFFFF", max_width=2.1).move_to(center)
        rings = VGroup(*[
            Arc(radius=1.8 + i * 0.45, start_angle=i * 0.9, angle=math.pi * 1.45, stroke_color=color, stroke_width=3.5, stroke_opacity=0.8 - i * 0.18).move_to(center)
            for i in range(3)
        ])

        bullets = data.get("points", [])[:3]
        bgrp = VGroup()
        for i, pt in enumerate(bullets):
            y = 1.25 - i * 1.4
            card = RoundedRectangle(corner_radius=0.2, width=6.6, height=1.05, fill_color="#0B1324", fill_opacity=0.88, stroke_color=color, stroke_width=2.5).move_to(np.array([3.65, y, 0]))
            txt = _safe_text(str(pt), font_size=24, color="#FFFFFF", max_width=6.0).move_to(card.get_center())
            bgrp.add(VGroup(card, txt))

        self._play(FadeIn(header), GrowFromCenter(core), Write(clbl), Create(rings), run_time=0.9)
        self._play(LaggedStart(*[FadeIn(b, shift=LEFT * 0.25) for b in bgrp], lag_ratio=0.18), run_time=0.85)

        rem = self._remaining() - 0.35
        while rem > 1.2:
            self._play(rings.animate.rotate(math.pi / 2), run_time=min(1.8, rem), rate_func=linear)
            rem = self._remaining() - 0.35
        return VGroup(header, core, clbl, rings, bgrp)

    # ---------- 8. Wave Spectrum ----------
    def _render_wave_spectrum(self, data: dict[str, Any], color: str) -> VGroup:
        header = self._header(data.get("title", "SIGNAL & PRESSURE"), color, data.get("kicker", "PHYSICS"))
        phase = ValueTracker(0.0)
        y_mid = 0.05
        axis = DashedLine(LEFT * 6.5 + UP * y_mid, RIGHT * 6.5 + UP * y_mid, color="#475569", stroke_width=2)
        wave = always_redraw(lambda: ParametricFunction(
            lambda x: np.array([x, y_mid + (1.35 if x < 0 else 0.75) * math.sin(2.4 * x - phase.get_value()), 0]),
            t_range=[-6.4, 6.4, 0.08],
            stroke_color=color,
            stroke_width=5,
        ))
        cap = _safe_text(data.get("caption", ""), font_size=24, color="#E2E8F0", weight="NORMAL", max_width=11.0).move_to(np.array([0, -2.35, 0]))

        self._play(FadeIn(header), Create(axis), FadeIn(cap), run_time=0.6)
        self.add(wave)
        rem = self._remaining() - 0.35
        if rem > 0.2:
            self._play(phase.animate.set_value(rem * 4.8), run_time=rem, rate_func=linear)
        self.remove(wave)
        return VGroup(header, axis, cap)

    # ---------- 9. Big Stat ----------
    def _render_big_stat(self, data: dict[str, Any], color: str) -> VGroup:
        header = self._header(data.get("title", "AT MASSIVE SCALE"), color, data.get("kicker", "THE NUMBER"))
        center = np.array([-3.3, -0.1, 0])
        target = int(data.get("number", 100))
        unit = str(data.get("unit", ""))
        points = data.get("points", [])[:3]

        bg_ring = Circle(radius=2.15, stroke_color="#1E293B", stroke_width=18).move_to(center)
        vt = ValueTracker(0.0)
        fg_ring = always_redraw(lambda: Arc(
            radius=2.15, start_angle=math.pi / 2,
            angle=-2 * math.pi * min(1.0, max(0.02, vt.get_value() / max(target, 1))),
            stroke_color=color, stroke_width=18,
        ).move_to(center))
        num_mob = always_redraw(lambda: _safe_text(f"{int(round(vt.get_value())):,}", font_size=68, color="#FFFFFF", max_width=3.2).move_to(center + UP * 0.12))
        unit_mob = _safe_text(unit.upper(), font_size=22, color=color, max_width=4.6).move_to(center + DOWN * 2.75)

        pgrp = VGroup()
        for i, pt in enumerate(points):
            y = 1.2 - i * 1.35
            card = RoundedRectangle(corner_radius=0.2, width=6.5, height=1.02, fill_color="#0B1324", fill_opacity=0.88, stroke_color=color, stroke_width=2.5).move_to(np.array([3.6, y, 0]))
            txt = _safe_text(str(pt), font_size=24, color="#FFFFFF", max_width=5.9).move_to(card.get_center())
            pgrp.add(VGroup(card, txt))

        self._play(FadeIn(header), Create(bg_ring), run_time=0.45)
        self.add(fg_ring, num_mob)
        self._play(vt.animate.set_value(target), FadeIn(unit_mob), LaggedStart(*[FadeIn(p, shift=LEFT * 0.25) for p in pgrp], lag_ratio=0.16), run_time=1.8, rate_func=rate_functions.ease_out_cubic)
        rem = self._remaining() - 0.35
        if rem > 0.2:
            self.wait(rem)
            self._scene_spent += rem
        self.remove(fg_ring, num_mob)
        return VGroup(header, bg_ring, unit_mob, pgrp)

    # ---------- 10. Horizontal Timeline Arc ----------
    def _render_timeline_arc(self, data: dict[str, Any], color: str) -> VGroup:
        header = self._header(data.get("title", "HOW IT EVOLVED"), color, data.get("kicker", "TIMELINE"))
        steps = data.get("steps", [])[:4]
        n = max(2, len(steps))
        xs = np.linspace(-5.2, 5.2, n)
        line = Line(LEFT * 6.0 + UP * 0.3, RIGHT * 6.0 + UP * 0.3, color="#475569", stroke_width=5)

        self._play(FadeIn(header), Create(line), run_time=0.6)
        grp = VGroup(header, line)
        for i, st in enumerate(steps):
            dot = _glow_circle(0.32, color, fill_opacity=0.95).move_to(np.array([xs[i], 0.3, 0]))
            tag = _safe_text(str(st.get("step", f"{i+1}")), font_size=24, color=color, max_width=2.6).move_to(np.array([xs[i], 1.25, 0]))
            lbl = _safe_text(str(st.get("label", "")), font_size=21, color="#FFFFFF", weight="NORMAL", max_width=2.6).move_to(np.array([xs[i], -0.85, 0]))
            self._play(GrowFromCenter(dot), FadeIn(tag), FadeIn(lbl, shift=UP * 0.15), run_time=0.55)
            grp.add(dot, tag, lbl)
        return grp

    # ---------- 11. Takeaway Grid (3-column clean ending) ----------
    def _render_takeaway_grid(self, data: dict[str, Any], color: str) -> VGroup:
        header = self._header(data.get("title", "KEY TAKEAWAYS"), color, data.get("kicker", "SUMMARY"))
        cards = data.get("cards", [])[:3]
        palette = [color, _color(self.env, "secondary"), _color(self.env, "accent")]
        xs = np.linspace(-4.5, 4.5, max(1, len(cards)))

        self._play(FadeIn(header), run_time=0.45)
        grp = VGroup(header)
        for i, cd in enumerate(cards):
            cc = palette[i % len(palette)]
            box = RoundedRectangle(corner_radius=0.28, width=4.05, height=3.6, fill_color="#0B1324", fill_opacity=0.9, stroke_color=cc, stroke_width=3.5).move_to(np.array([xs[i], 0.0, 0]))
            top = RoundedRectangle(corner_radius=0.1, width=3.2, height=0.16, fill_color=cc, fill_opacity=1.0, stroke_width=0).move_to(np.array([xs[i], 1.32, 0]))
            ttl = _safe_text(str(cd.get("headline", "")), font_size=27, color=cc, max_width=3.5).move_to(np.array([xs[i], 0.45, 0]))
            dtl = _safe_text(str(cd.get("detail", "")), font_size=21, color="#E2E8F0", weight="NORMAL", max_width=3.5).move_to(np.array([xs[i], -0.68, 0]))
            cgrp = VGroup(box, top, ttl, dtl)
            self._play(FadeIn(cgrp, shift=UP * 0.25), run_time=0.6)
            grp.add(cgrp)
        return grp
