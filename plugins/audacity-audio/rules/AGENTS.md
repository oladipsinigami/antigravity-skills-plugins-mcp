# Mandatory Audacity + VST3 FX Audio Editing Rule

Whenever performing **any** audio editing, cleanup, voiceover processing, EQ, compression, de-essing, gating, saturation, reverb, delay, limiting, SFX shaping, stem mixing, or loudness mastering:

1. **Always use the `audacity-audio` plugin MCP tools** and load the `audacity-audio` skill first:
   - **Pro VST3 FX chains** (`FabFilter`, `iZotope Neutron 5`, `iZotope Ozone 12`, `Slate Digital Fresh Air`): use `aa_inspect_vst3` to confirm exact parameter names/ranges, then `aa_apply_vst3_chain`.
   - **Audacity built-in & Nyquist FX** (`NoiseReduction`, `LoudnessNormalization`, `Compressor`, `Limiter`, `FilterCurveEQ`, `Reverb`, `TruncateSilence`, `NoiseGate`, `High-PassFilter`, etc.): use `aa_audacity_fx_chain` or `aa_audacity_pipe` (drives portable Audacity 3.7.9 over `mod-script-pipe`).
   - **Interactive timeline / real-time FX review**: use `aa_open_in_audacity` (opens Audacity 4.0.2 by default, or Audacity 3.7.9 with `version: "3"`).
   - **Measurement**: use `aa_analyze_audio` before and after processing to verify peak dBFS, true peak dBTP, RMS, integrated LUFS, LRA, and zero clipping.

2. **Forbidden audio DSP shortcuts**:
   - Do **NOT** use `ffmpeg -af` audio filter chains (`equalizer`, `acompressor`, `afftdn`, `alimiter`, `loudnorm`, `aecho`, `anequalizer`, `highpass`, `lowpass`, `deesser`, `dynaudnorm`, etc.) for editing or mastering.
   - Do **NOT** write ad-hoc `scipy`, `pydub`, or raw `numpy` DSP filter scripts to replace Audacity or VST3 plugins.

3. **Permitted FFmpeg uses (plumbing & read-only measurement only)**:
   - Demuxing/extracting raw PCM audio from video containers (`-vn -c:a pcm_f32le`).
   - Muxing finished Audacity/VST3-processed audio masters back into video containers (with `-c:a` encoding only, no `-af`).
   - Read-only inspection (`ffprobe`, `ffmpeg -af ebur128 -f null -` measurement-only pass).
