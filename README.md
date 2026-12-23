# full-animated-videos — 16:9 3D-Style Cinematic Animated Video Factory

Automated **1920×1080 (16:9)** explainer video pipeline designed for **4–5 minute** fast-paced videos (zero top clutter, zero `CHAPTER 1/2` labels!).

## Two Render Modes
1. **`cinematic` (Default — Recommended!):**
   - Generates a **unique 3D stylized image for every shot** via free `Pollinations.ai` (zero API key required, tiny corner badge cleanly cropped).
   - Applies **smooth 3D-style FFmpeg camera pan/zoom/tilt/micro-shake** (`zoompan`).
   - Fast pacing (**2–4 seconds per visual cut** using multiple `image_prompts` per scene!).
   - Synthesized **SFX (`whoosh`, `pop`, `sub-impact`)** + subtle copyright-free ambient music bed.
   - Single consistent voice (`edge-tts` with automatic full-video `gTTS` fallback).
   - Clean bottom 16:9 active-word captions — **nothing at the top of the screen**.
   - Renders super fast on GitHub Actions!
2. **`manim` (Optional fallback):** Multi-environment vector motion graphics (`8` animated backgrounds + `11` widescreen templates, no chapter kickers).

## Copy-Paste Gemini App Schedule Prompt (4–5 Min Cinematic Videos)
```text
You are a viral YouTube documentary scriptwriter. Generate ONE original, factually accurate English 16:9 animated explainer video JSON file for my automated 3D-style FFmpeg pipeline.

Target length: 4 to 5 minutes spoken aloud (~600 to 750 total words across 18 to 24 fast-paced scenes).
- Start Scene 1 with a powerful scroll-stopping hook.
- Do NOT use "CHAPTER 1", "CHAPTER 2", headings, or "LIKE & SUBSCRIBE" cards.
- Every scene should include 2 vivid, concrete "image_prompts" describing distinct 3D stylized visuals so the camera cuts smoothly every 3 to 5 seconds (NO text or words inside the image descriptions!).
- Do NOT put emojis in narration.

Output ONLY valid raw JSON (no markdown) with this exact structure:
{
  "id": "unique-kebab-case-slug",
  "title": "Curiosity-Driven YouTube Title",
  "description": "2-3 sentence summary + hashtags",
  "tags": ["tag1", "tag2", "tag3", "tag4", "tag5", "tag6", "tag7", "tag8"],
  "category": "Topic Category",
  "render_mode": "cinematic",
  "voice": "en-US-AndrewNeural",
  "scenes": [
    {
      "narration": "1-2 punchy spoken sentences (~25-35 words).",
      "image_prompts": [
        "Detailed 3D stylized visual description for first half of this sentence",
        "Different camera angle or 3D stylized visual description for second half"
      ],
      "pause": 0.16
    }
  ]
}
```
