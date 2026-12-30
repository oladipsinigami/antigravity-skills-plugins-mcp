---
name: video-tools
description: Search, inspect, and stage local video overlays (film grain, fog loops, light leaks, scratched film, lens flares, HUD targets, glitches, grunge type) and 2,100+ studio WAV SFX from the user's global Video Tools library via the `video-tools` MCP server.
---

# Video Tools (Local Overlays & SFX Library)

Global library root:
`C:\Users\USER\Downloads\Gemini_Documentary_Production_Studio_Handoff\Video tools`

Contents (clean media, automatically skipping `__MACOSX` and `._*` metadata files):
- **Overlays (`Overlays/`)**: 97 MP4 clips across Camera Lens Flares, Digital Glitch (20), Enchanted Media Overlays Pack 01 (20), Film Grain, Fog Overlay Loops (2), Free HUD Targets (10 Chroma/Luma), Grunge Animated Type Kit (37), Light Leaks Film Burn Warm, Scratched Vintage Film Frame, and YouTube Subscribe Buttons.
- **SFX (`FX sounds/`)**: 2,126 WAV files across Cartoon, Crashes, Emergency Effects, Science Fiction, Sports, Technology, and Weapons.

## MCP Tools
- `vt_list_categories`: List all packs, categories, clean counts, and recommended CSS blend modes.
- `vt_search_assets`: Token-scored search with optional `kind` (`overlay` | `sfx` | `all`), `category`, and `limit`.
- `vt_inspect_asset`: Probe dimensions, fps, codec, duration, audio streams, and get a ready-to-paste HyperFrames `<video>` snippet.
- `vt_stage_asset`: Copy or FFmpeg-trim/normalize (`scale_1080p_24fps: true` produces muted `1920x1080 @ 24fps` `yuv420p` H.264 `crf 22`) an asset into any project folder.

## Recommended Blend Modes & Opacity Defaults
| Overlay Pack | `mix-blend-mode` | Opacity | Best Use |
|---|---|---|---|
| Film Grain | `soft-light` | `0.20–0.28` | Analog glue on AI reconstructions & archival plates (`#18`/`#20`) |
| Fog Overlay Loops | `screen` | `0.20–0.30` | Maritime/night atmosphere drift behind text & HUDs |
| Light Leaks Film Burn Warm | `screen` | `0.40–0.65` | 1.5–2.5s warm cut bridge between major beats/acts |
| Scratched Vintage Film Frame | `screen` | `0.22–0.30` | Historical print/photo texture; dial down over dense map text |
| Camera Lens Flares | `screen` | `0.40–0.55` | Brief optical sweep on title cards or reveals |
| HUD Targets (Luma) | `screen` | `0.25–0.40` | Subtle radar/forensic framing behind callouts |
| Digital Glitch | `screen` | `0.35–0.60` | Brief 0.3–0.8s burst only for radio/signal corruption |

## HyperFrames & Editing Restraint Rules (`/video-editing-craft` + `/cinetic-studio`)
1. **Always stage overlays locally** into the project's `assets/overlays/` folder (never reference external Downloads paths directly inside `index.html`).
2. **Always include** `muted playsinline data-layout-ignore data-track-index="8"` and `pointer-events: none;` on overlay `<video>` elements.
3. **Never exceed source clip duration**: keep `data-duration` strictly `<=` the staged clip's probed duration.
4. **Protect readability**: keep ambient grain/fog/scratches under text & HUD z-index (`z-index: 3–4`); use brief transitions (`z-index: 12`) only across cuts.
5. **Restrain SFX**: mute VO/music during solo-SFX audits (`#12`), trim long tails cleanly, and apply tail-only reverb (`#15`) on dramatic endings.
