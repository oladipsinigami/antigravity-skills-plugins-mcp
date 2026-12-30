---
name: audacity-audio
description: Perform all audio editing, cleanup, EQ, compression, de-essing, gating, saturation, reverb, delay, limiting, SFX shaping, and loudness mastering using Audacity (3.7.9 mod-script-pipe + 4.0.2 GUI) and installed VST3 FX plugins (FabFilter, iZotope Neutron 5, iZotope Ozone 12, Slate Digital Fresh Air) via the `audacity-audio` MCP server.
---

# Audacity Audio Studio (Audacity + VST3 FX)

All audio DSP, voiceover cleanup, SFX shaping, mixing, and mastering runs through **real Audacity effects** and **installed pro VST3 plugins** — never `ffmpeg -af` filter chains or ad-hoc `scipy`/`pydub` DSP scripts.

## Installed Environment
| Component | Path | Purpose |
|---|---|---|
| **Audacity 4.0.2 (GUI)** | `C:\Program Files\Audacity 4\bin\Audacity4.exe` | Timeline editing, real-time VST3 racks (`effectsPanelVisible=true`), visual review. All **48/48 VST3 plugins validated** in `known_audio_plugins.json`. |
| **Audacity 3.7.9 Portable (Automated)** | `C:\Users\USER\AppData\Local\Programs\Audacity3\Audacity.exe` | Isolated via `Portable Settings\` (`SkipEffectsScanAtStartup=1`, `mod-script-pipe=1`, isolated `SessionData`). Runs Audacity built-in & Nyquist FX headlessly over `\\.\pipe\ToSrvPipe` / `FromSrvPipe`. |
| **VST3 Plugin Library** | `C:\Program Files\Common Files\VST3\` | 48 commercial VST3 plugins: FabFilter (14), iZotope Neutron 5 (12), iZotope Ozone 12 (21), Slate Digital Fresh Air (1). |
| **Plugin Python `.venv`** | `C:\Users\USER\.gemini\config\plugins\audacity-audio\.venv\` | `pedalboard 0.9.26`, `numpy 1.26.4`, `soundfile 0.14.0`, plus bundled **VC++ 14.44.35211.0** DLLs under `.venv\vcruntime\` (preloaded via `sitecustomize.py` and `mcp_server.py` so VST3s never crash on the older System32 `msvcp140.dll`). |

## MCP Tools (`audacity-audio`)
1. **`aa_status`** — Check Audacity 4.0.2 (validated VST3 counts), portable Audacity 3.7.9 (exe, `mod-script-pipe.dll`, pipe reachability), `pedalboard`/`soundfile` versions, and library counts.
2. **`aa_list_plugins`** — Filter installed plugins by `source` (`"all"` | `"vst3"` | `"audacity_builtin"` | `"nyquist"`), `vendor`, or `query`.
3. **`aa_inspect_vst3`** — Load any VST3 plugin via `pedalboard` and return exact parameter keys, current values, types, ranges, and valid enum options. **Always call this before constructing a new VST3 chain so parameter names are exact.**
4. **`aa_apply_vst3_chain`** — Render an audio or video file's audio track through an ordered chain of VST3 plugins (`FabFilter`, `Neutron 5` modules, `Ozone 12` modules, `Fresh Air`). Decodes non-WAV containers (`.mp4`, `.m4a`, `.aac`) with raw `ffmpeg -vn -c:a pcm_f32le` only (no `-af`). Supports `bit_depth` (`"PCM_24"`, `"FLOAT"`, `"PCM_16"`), optional `gain_db`, optional `normalize_peak_db`, and returns before/after loudness metrics.
5. **`aa_audacity_pipe`** — Send raw `mod-script-pipe` command strings to Audacity 3.7.9 (auto-launches minimized if needed; uses Windows `\r\n\0` framing and 60s timeout).
6. **`aa_audacity_fx_chain`** — High-level Audacity 3.7.9 pipeline: clears tracks, imports audio (`Import2`), runs `SelectAll:`, executes built-in/Nyquist effects, exports (`Export2`), clears temporary tracks, and reports before/after metrics.
7. **`aa_analyze_audio`** — Read-only measurement via `soundfile` + `numpy` + `ffprobe` + FFmpeg `ebur128=peak=true` (null sink): duration, sample rate, channels, codec, peak dBFS, true peak dBTP, RMS dBFS, crest factor, integrated LUFS, LRA, clipping count.
8. **`aa_open_in_audacity`** — Open file(s) in Audacity 4.0.2 GUI (default) or Audacity 3.7.9 (`version: "3"`) for manual timeline/rack editing.

## Verified Plugin Inventory

### Pro VST3 Plugins (48 validated in Audacity 4.0.2)
- **FabFilter (14)**: `Pro-Q 3`, `Pro-C 2`, `Pro-DS`, `Pro-G`, `Pro-L 2`, `Pro-MB`, `Pro-R`, `Saturn 2`, `Timeless 2`, `Volcano 2`, `Micro`, `One`, `Simplon`, `Twin 2`.
- **iZotope Neutron 5 (12)**: `Neutron 5` (suite), `Clipper`, `Compressor`, `Density`, `Equalizer`, `Exciter`, `Gate`, `Phase`, `Sculptor`, `Transient Shaper`, `Unmask`, `Visual Mixer`.
- **iZotope Ozone 12 (21)**: `Ozone 12` (suite), `Bass Control`, `Clarity`, `Dynamic EQ`, `Dynamics`, `Equalizer`, `Exciter`, `Imager`, `Impact`, `Low End Focus`, `Master Rebalance`, `Match EQ`, `Maximizer`, `Spectral Shaper`, `Stabilizer`, `Stem EQ`, `Unlimiter`, `Vintage Compressor`, `Vintage EQ`, `Vintage Limiter`, `Vintage Tape`.
- **Slate Digital (1)**: `Fresh Air`.

### Headless `pedalboard` Smoke Test Results (verified on this machine)
| Plugin | Status | Load Time | Params | Latency (samples) |
|---|---|---|---|---|
| `FabFilter Pro-Q 3.vst3` | OK | ~18.1s | 363 | 0 |
| `FabFilter Pro-C 2.vst3` | OK | ~7.7s | 51 | 0 |
| `FabFilter Pro-L 2.vst3` | OK | ~5.8s | 36 | 3115 |
| `FabFilter Pro-DS.vst3` | OK | ~5.8s | 25 | 720 |
| `Neutron 5 Equalizer.vst3` | OK | ~21.9s | 210 | 0 |
| `Ozone 12 Maximizer.vst3` | OK | ~14.7s | 20 | 810 |
| `Fresh Air.vst3` | OK | ~17.2s | 5 | 0 |
| `Neutron 5.vst3` (full suite) | Timeout >25s | — | — | Use individual `Neutron 5 *.vst3` modules headlessly, or load suite in Audacity 4 GUI |
| `Ozone 12.vst3` (full suite) | Timeout >25s | — | — | Use individual `Ozone 12 *.vst3` modules headlessly, or load suite in Audacity 4 GUI |

> Note: Always prefer **focused single-module VST3s** (`Neutron 5 Equalizer`, `Ozone 12 Maximizer`, `FabFilter Pro-*`, `Fresh Air`) for headless `aa_apply_vst3_chain` jobs; use the giant multi-module suite wrappers (`Neutron 5.vst3`, `Ozone 12.vst3`) interactively inside Audacity 4.0.2 GUI.

### Audacity Native FX (validated in both Audacity 4 & 3.7.9)
- **27 Built-in effects/generators**: `Amplify`, `Bass and Treble`, `Change pitch`, `Click removal`, `Compressor`, `Fade In`, `Fade Out`, `Filter Curve EQ`, `Graphic EQ`, `Invert`, `Limiter`, `Loudness Normalization`, `Noise reduction`, `Normalize`, `Paulstretch`, `Remove DC offset`, `Repair`, `Reverb`, `Reverse`, `Sliding stretch`, `Truncate silence`, etc.
- **28 Nyquist plugins**: `Noise gate`, `High-pass filter`, `Low-pass filter`, `Notch filter`, `Shelf filter`, `Clip fix`, `Delay`, `Crossfade clips`, `Crossfade tracks`, `Adjustable fade`, `Studio fade out`, `Tremolo`, `Vocoder`, `Spectral delete`, `Label sounds`, `Measure RMS`, etc.

## Standard Tool Call Examples

### Inspect VST3 parameters before applying
```json
{ "plugin": "FabFilter Pro-L 2" }
```

### Apply a VST3 chain (`aa_apply_vst3_chain`)
```json
{
  "input_path": "C:/path/to/raw_vo.wav",
  "output_path": "C:/path/to/vo_master.wav",
  "bit_depth": "PCM_24",
  "chain": [
    { "plugin": "FabFilter Pro-Q 3", "params": {} },
    { "plugin": "FabFilter Pro-C 2", "params": { "threshold": -18.0, "ratio": 3.0 } },
    { "plugin": "FabFilter Pro-DS", "params": { "threshold": -24.0 } },
    { "plugin": "Fresh Air", "params": { "mid_air": 10.0, "high_air": 12.0 } },
    { "plugin": "FabFilter Pro-L 2", "params": { "gain": 3.0, "output_level": -1.0 } }
  ]
}
```
*(Always verify exact parameter keys & value formats with `aa_inspect_vst3` first.)*

### Run Audacity 3.7.9 built-in / Nyquist FX (`aa_audacity_fx_chain`)
```json
{
  "input_path": "C:/path/to/raw_vo.wav",
  "output_path": "C:/path/to/vo_norm.wav",
  "effects": [
    { "command": "LoudnessNormalization", "params": { "LUFSLevel": -16, "NormalizeTo": "0", "DualMono": "1" } },
    { "command": "TruncateSilence", "params": { "Threshold": -40, "Minimum": 0.6, "Truncate": 0.25 } }
  ]
}
```

## Recommended Hybrid Workflows
1. **Documentary Voiceover (YouTube −14 to −16 LUFS, −1.0 dBTP)**:
   - Measure input with `aa_analyze_audio`.
   - Optional Audacity cleanup via `aa_audacity_fx_chain` (`TruncateSilence`, `HighPassFilter`, `NoiseGate` / `ClickRemoval`).
   - Pro polish via `aa_apply_vst3_chain`: `FabFilter Pro-Q 3` → `FabFilter Pro-DS` → `FabFilter Pro-C 2` → `Fresh Air` (subtle air, 5–15%) → `FabFilter Pro-L 2` (or `Ozone 12 Maximizer`).
   - Verify with `aa_analyze_audio` (`is_clipping: false`, target LUFS & true peak met).
   - Open in Audacity 4 (`aa_open_in_audacity`) for final listening/fine tuning if desired.
2. **SFX Shaping & Tail-Only Reverb**:
   - Trim/clean via `aa_audacity_fx_chain` (`FadeOut` / `Reverb` / `Delay`) or shape via `aa_apply_vst3_chain` (`FabFilter Pro-Q 3` → `FabFilter Pro-R` / `Saturn 2` → `Pro-L 2`).
3. **Music Bed Mastering (Under Narration)**:
   - Carve voice presence pocket (1–4 kHz) with `FabFilter Pro-Q 3` or `Neutron 5 Equalizer`, gently glue with `Pro-C 2`, and tame peaks with `Ozone 12 Maximizer` or `Pro-L 2`.
4. **Video Container Audio Plumbing (Allowed FFmpeg Use Only)**:
   - Extract raw PCM: `ffmpeg -i video.mp4 -vn -c:a pcm_f32le raw.wav`
   - Edit/master `raw.wav` → `master.wav` via `audacity-audio` tools.
   - Mux back (no `-af`): `ffmpeg -i video.mp4 -i master.wav -map 0:v:0 -map 1:a:0 -c:v copy -c:a aac -b:a 192k final.mp4`
