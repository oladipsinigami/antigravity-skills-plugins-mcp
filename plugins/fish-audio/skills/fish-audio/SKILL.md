---
name: fish-audio
description: Generate expressive text-to-speech voiceovers, search the Fish Audio voice library, inspect owned custom voices, and clone or delete voices using the `fish-audio` MCP server (`api.fish.audio`).
---

# Fish Audio MCP Guide

This plugin exposes two MCP servers for Fish Audio voice generation, voice discovery, and custom voice cloning:

1. **`fish-audio-cloud` (`https://api.fish.audio/mcp`, Browser OAuth)** — **Preferred for best quality (`s3-pro`) using existing Fish Audio web/plan credits** (1 credit per UTF-8 byte).
   - Supports `text_to_speech` (with `dry_run: true` cost quotes), `search_voices`, `get_voice`, `create_voice_clone`, and `design_voice`.
   - **Important:** On a Free web plan, avoid custom `speed`/`volume` overrides so billing stays on plan credits instead of falling back to separate API credits.
2. **`fish-audio` (local stdio API-key MCP)** — Saves audio files directly to disk (`FISH_OUTPUT_DIR` or explicit `output_path`) using `s2.1-pro-free` (free tier) or paid API models (`s3-pro`, `drama-3`, `s2.1-pro`, `s2-pro`, `s1`) when Developer API credit is funded.

## Defaults

- **Default voice:** `singami` (`bb2e5483692e4c3ab49548882dbc7592`) — always pass `voice_id: "bb2e5483692e4c3ab49548882dbc7592"` on `fish-audio-cloud` (`text_to_speech` / Studio tools), and it is automatically used as the default `reference_id` on local `fish-audio` unless another voice is requested.
- **Secondary owned voice:** `Oladipsingami` (`a54937b70cce4d7cb3ca2cffb550f846`).
- **Preferred cloud model:** `drama-3` (expressive storytelling/dialogue) or `s3-pro` (clean/accurate narration) via `fish-audio-cloud` using plan credits (max 500 UTF-8 bytes per call on Free plan; keep `speed: 1.0` and `volume: 0` at defaults).

## Local Stdio Tools (`fish-audio`)

- **`fish_status`**: Check API auth, masked key, default model, output directory, and list your owned voices. Wallet credit probing is non-fatal if the key lacks wallet scope (HTTP 403).
- **`fish_list_voices`**: Search the public Fish Audio voice library or list only your own voices (`self_only: true`). Supports `query`, `sort_by` (`score`, `task_count`, `created_at`), `languages`, `tags`, `page_size`, and `page_number`.
- **`fish_get_voice`**: Retrieve detailed metadata for a single voice model ID.
- **`fish_generate_voice`**: Synthesize speech via `POST /v1/tts` and save it to disk (defaults to `FISH_OUTPUT_DIR`). Returns output path, size, and `ffprobe` duration/codec metadata when `ffprobe` is available.
- **`fish_create_voice`**: Create a custom cloned TTS voice from 1–20 local reference audio files (optional matching `texts` transcripts).
- **`fish_delete_voice`**: Delete a user-owned voice model by ID.

## Models & Tips

- **Default model**: `s2.1-pro-free` (free-tier TTS model that works without separate API credit).
- **Paid models**: `s3-pro`, `s2.1-pro`, `s2-pro`, and legacy `s1` can be passed via the `model` parameter per call (or set via `FISH_DEFAULT_MODEL` in `mcp_config.json`). Paid models require separate API credits at https://fish.audio/app/developers/billing (distinct from Fish Audio subscription credits).
- **Direction tags**:
  - `s3-pro` / `s2.1-pro` / `s2-pro`: use inline tags such as `[chuckle]`, `[sigh]`, or `<whisper>...</whisper>`.
  - `s1`: uses parenthetical tags such as `(whispering)` or `(sighing)`.
- **Finding your custom voices**: call `fish_list_voices` with `{"self_only": true}` (or `fish_status`) to get the 32-character `id` to pass as `reference_id`.
- **Audio handoff to Audacity / VST3 mastering**: request `format: "wav"` (or an `output_path` ending in `.wav`) whenever generating voiceovers for cleanup, EQ, compression, or loudness mastering with the `audacity-audio` plugin.
