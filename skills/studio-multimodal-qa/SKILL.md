---
name: studio-multimodal-qa
description: Upgrade visuals/thumbnails with Nano Banana and Craft Flow, then run mandatory native video/audio QC and fresh-context adversarial review before final export.
---

# Studio Multimodal Visual Upgrade & Pre-Export QA

Stop shipping flat PIL-rectangle thumbnails and skipping native video/audio inspection. Use Google's full multimodal stack during production, then pass a fresh-context adversarial gate before calling any export finished.

## 1. Visual & Thumbnail Upgrade (No Flat PIL Rectangles)

- **Hero Plates & Thumbnails (`image-generator` / Nano Banana)**:
  - Generate **3 distinct YouTube thumbnail concepts** (`16:9`) or vertical covers (`9:16`) instead of drawing basic shapes with PIL.
  - Specify in the brief: exact focal subject, background depth, lighting mood, **exact hex color palette** (e.g., `#0A0D12`, `#F0B90B`, `#E04F5F`), reserved clean negative space for title text (max 3–4 words), and high mobile-size contrast.
  - Keep PIL/FFmpeg strictly for minor pixel-exact badge overlays, cropping, or safe-zone resizing — not primary artwork.
- **Layered Motion & Video Inserts (`craft-flow_studio` MCP)**:
  - Use `extract_layers`, `edit_layer`, and `generate_layered_svg` for clean editable foreground/background separations.
  - Use `render_parallax` for subtle 2.5D depth on still archival or illustrated plates.
  - Use `generate_video` (Veo inserts), `generate_audio` (underscore/ambience), and `caption_video` when the project brief allows synthetic B-roll or generated beds.
- **Provenance Rule**: Record every generated image, layer, or video in `<project>/credits.md` with label `generated` (or `blender-reconstruction`) so it is never mistaken for authentic archival footage.

## 2. Mandatory Pre-Export Multimodal Self-QC

Run these checks in Windows PowerShell 5.1 (never use `&&`) before presenting any final render:

1. **Technical stream check**:
   ```powershell
   ffprobe -v error -show_entries format=duration,size -show_entries stream=codec_name,width,height,r_frame_rate -of default=noprint_wrappers=1 <project>/out/<master.mp4>
   ```
2. **Loudness & clipping check (YouTube target ~`-14 LUFS`)**:
   ```powershell
   ffmpeg -i <project>/out/<master.mp4> -af ebur128=framelog=quiet -f null -
   ```
3. **Native multimodal inspection (`read_file`)**:
   - Call `read_file` directly on the exported `.mp4` (frames + audio/transcript) to catch dead air, audio/music balance issues, pacing dips, or out-of-sync cuts.
   - Call `read_file` on key `snapshots/*.png` and the chosen thumbnail to verify typography legibility at small mobile scale, safe margins, and absence of clipped captions or visual glitches.
   - If `snapshots/` has 10+ frames, screen them first with `.agents/skills/multimodal-triage`.

## 3. Fresh-Context Adversarial Review Gate

Before declaring a cut ready for human approval, invoke a **separate** `research` or `self` subagent with a **fresh context**. Pass **only** these files (NOT the authoring conversation history):
- `<project>/script.md`
- `<project>/research_dossier.md`
- `<project>/credits.md` (or media/rights manifest)
- Key rendered frame paths (`snapshots/*.png`) and master `ffprobe` summary

Ask the reviewer to actively try to break the cut across **4 axes**:
1. **Unsupported factual claims**: any date, stat, quote, or causal claim in `script.md` missing a verified source in `research_dossier.md`.
2. **Unclear media rights**: any visual missing licence/attribution or missing an authentic vs `generated` / `blender-reconstruction` label (`DO NOT PUBLISH UNTIL CLEARED`).
3. **Hook & retention weak spots**: slow or confusing first 30 seconds, repetitive narration, missing chapter turns, or flat mid-video stretches.
4. **Visual & caption defects**: unreadable text, overlapping overlays, clipped edges, aspect mismatch, or audio ducking failures.

Fix every **blocking** issue reported by the reviewer, re-verify with `ffprobe`/`read_file`, and surface any remaining non-blocking caveats honestly to the user before upload approval.
