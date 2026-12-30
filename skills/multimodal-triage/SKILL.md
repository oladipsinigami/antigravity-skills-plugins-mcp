---
name: multimodal-triage
description: Bulk-screen YouTube topic candidates, archival B-roll/image assets, or rendered Blender/HyperFrames QC frames down to top winners before using Neon for creative execution.
---

# Multimodal Triage (Zero-Waste Screening)

Avoid spending slow, high-quota Neon (High) turns scanning dozens of raw rows, B-roll candidates, or rendered frames one by one. Score candidates in parallel against a tight rubric first, then hand only the top winners to Neon.

## When to Use
- **10+ YouTube topic candidates** (CSV or JSON) to rank for demand, evidence availability, visual potential, and rights risk.
- **15+ archival B-roll / Wikimedia / stock candidates** (JSON/CSV or downloaded image folder) to filter down to clean, relevant, clear-rights shots.
- **10+ rendered Blender or HyperFrames snapshots** (`snapshots/*.png`) to catch dark/clipped/broken frames before full renders.

## Files in This Skill
- Runner script (Python 3.12 stdlib only, zero pip installs): [decision_triage.py](./scripts/decision_triage.py)
- Default documentary & B-roll QC rubric: [rubric_broll_qc.json](./resources/rubric_broll_qc.json)

## Quick Commands (Windows PowerShell 5.1)

1. **Dry-run validation (no API key or network needed):**
   ```powershell
   python C:\Users\USER\.gemini\config\skills\multimodal-triage\scripts\decision_triage.py `
     --input <project>/snapshots `
     --rubric C:\Users\USER\.gemini\config\skills\multimodal-triage\resources\rubric_broll_qc.json `
     --dry-run
   ```

2. **Fast structured triage with Gemini Flash-Lite (requires `GEMINI_API_KEY` env var):**
   ```powershell
   python C:\Users\USER\.gemini\config\skills\multimodal-triage\scripts\decision_triage.py `
     --input <project>/snapshots `
     --rubric C:\Users\USER\.gemini\config\skills\multimodal-triage\resources\rubric_broll_qc.json `
     --top 8 `
     --out <project>/out/triage_report.json
   ```

3. **Zero-output-token Decisions API mode (after enabling the Gemini API plugin / `gemini-decision-2` access):**
   ```powershell
   python C:\Users\USER\.gemini\config\skills\multimodal-triage\scripts\decision_triage.py `
     --input <project>/assets/candidates.csv `
     --rubric C:\Users\USER\.gemini\config\skills\multimodal-triage\resources\rubric_broll_qc.json `
     --mode decisions `
     --model gemini-decision-2 `
     --top 8 `
     --out <project>/out/triage_winners.json
   ```

## Rubric Format
Each criterion in `--rubric` JSON specifies:
- `id`: short identifier
- `question`: exact evaluation prompt
- `type`: `"bool"`, `"score"` (1–10), or `"choice"` (with `choices` array)
- `weight`: numeric weight for ranking

## Threshold & Safety Rules
- Only pass the top `--top` winners (default `8`) into Neon scripts, Blender scenes, or HyperFrames compositions.
- Any candidate whose rights check fails or is uncertain must remain flagged **`DO NOT PUBLISH UNTIL CLEARED`** regardless of visual score.
- Verify the runner output JSON before acting on rankings; never invent scores if an API call fails.
