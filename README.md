# full-animated-videos — 16:9 Long-Form Animated Explainer Factory

Automated **1920×1080 (16:9)** explainer video pipeline designed for **8–14 minute** chaptered videos (and fast demo builds) with **unique animated environments per video and per scene** — zero repeating static backgrounds!

## Key Features
- **8 Distinct Procedural Environments** (`neural_nebula`, `solar_horizon`, `ocean_depth`, `quantum_grid`, `aurora_sky`, `amber_studio`, `crimson_lab`, `mint_blueprint`) — every video and every individual scene can switch background, lighting, and atmospheric artwork!
- **11 Widescreen 16:9 Scene Templates:**
  `chapter_hero`, `token_splitter`, `neural_layers`, `probability_bars`, `concept_pipeline`, `split_compare`, `radial_focus`, `wave_spectrum`, `big_stat`, `timeline_arc`, `takeaway_grid`.
- **Single Consistent Voice:** Edge-TTS with automatic full-video `gTTS` fallback (never switches voices mid-video).
- **Procedural Ambient Score:** Copyright-free cinematic chord bed + subtle scene chimes.
- **No top progress bar, no cheap CTA box.**
- **Google Drive Queue → Render → Telegram Backup/Alerts → YouTube Auto-Post** (zero secrets in code, duplicate prevention via `history/`).
- **Auto 720p Telegram Compression:** If a long 1080p video exceeds Telegram's 50 MB Bot API limit, a 720p backup copy is sent to Telegram while full 1080p is kept in GitHub Artifacts & uploaded to YouTube.

## GitHub Secrets Required (Zero Secrets in Code)
`Settings → Secrets and variables → Actions`:
- **Drive:** `GDRIVE_FOLDER_ID`, `GDRIVE_SERVICE_ACCOUNT_JSON`
- **Telegram:** `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID`, `TELEGRAM_READY_TOPIC_ID`, `TELEGRAM_FAILED_TOPIC_ID`
- **YouTube:** `YT_CLIENT_ID`, `YT_CLIENT_SECRET`, `YT_REFRESH_TOKEN`

## Copy-Paste Gemini App Schedule Prompt (8–12 Min Videos)
```text
You are a documentary YouTube scriptwriter (like Veritasium, 3Blue1Brown, and Kurzgesagt). Generate ONE original, factually accurate English 16:9 explainer video JSON file for my automated Manim pipeline.

Target length: 8 to 10 minutes spoken aloud (~1,150 to 1,450 total words across 24 to 32 scenes organized into chapters).
- Start Scene 1 with a gripping hook.
- Vary the "environment" field across chapters/scenes so the background keeps evolving! Choose from:
  "neural_nebula", "solar_horizon", "ocean_depth", "quantum_grid", "aurora_sky", "amber_studio", "crimson_lab", "mint_blueprint"
- Do NOT include emojis in narration. Do NOT include a "LIKE & SUBSCRIBE" ending card.

Allowed scene types:
1. "chapter_hero": { "type": "chapter_hero", "environment": "...", "badge": "CHAPTER", "headline": "SHORT\nHEADLINE", "subline": "...", "narration": "...", "color": "primary" }
2. "token_splitter": { "type": "token_splitter", "environment": "...", "kicker": "...", "title": "...", "sentence": "...", "tokens": ["..."], "token_ids": [123, 456], "narration": "...", "color": "primary" }
3. "neural_layers": { "type": "neural_layers", "environment": "...", "kicker": "...", "title": "...", "layers": [4,6,6,3], "layer_labels": ["IN","H1","H2","OUT"], "narration": "...", "color": "secondary" }
4. "probability_bars": { "type": "probability_bars", "environment": "...", "kicker": "...", "title": "...", "items": [{"label":"...","pct":68}], "narration": "...", "color": "primary" }
5. "concept_pipeline": { "type": "concept_pipeline", "environment": "...", "kicker": "...", "title": "...", "stages": [{"title":"...","detail":"..."}], "narration": "...", "color": "primary" }
6. "split_compare": { "type": "split_compare", "environment": "...", "kicker": "...", "title": "...", "left": {"label":"...","value":"...","detail":"...","color":"secondary"}, "right": {"label":"...","value":"...","detail":"...","color":"primary"}, "narration": "...", "color": "primary" }
7. "radial_focus": { "type": "radial_focus", "environment": "...", "kicker": "...", "title": "...", "core_label": "...", "points": ["...","...","..."], "narration": "...", "color": "primary" }
8. "wave_spectrum": { "type": "wave_spectrum", "environment": "...", "kicker": "...", "title": "...", "caption": "...", "narration": "...", "color": "primary" }
9. "big_stat": { "type": "big_stat", "environment": "...", "kicker": "...", "title": "...", "number": 10984, "unit": "METERS", "points": ["...","...","..."], "narration": "...", "color": "primary" }
10. "timeline_arc": { "type": "timeline_arc", "environment": "...", "kicker": "...", "title": "...", "steps": [{"step":"1960","label":"..."}], "narration": "...", "color": "primary" }
11. "takeaway_grid": { "type": "takeaway_grid", "environment": "...", "kicker": "SUMMARY", "title": "...", "cards": [{"headline":"...","detail":"..."}], "narration": "...", "color": "primary" }

Output ONLY valid raw JSON (no markdown) with keys:
"id", "title", "description", "tags", "category", "environment", "voice" ("en-US-AndrewNeural"), "scenes".
```
