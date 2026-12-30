---
name: logo-design
description: >-
  Design, refine, and export crisp production-ready logos, logomarks, wordmarks, monograms,
  emblems, favicons, app icons, light/dark/monochrome lockups, and vector SVG/PNG/ICO brand packs.
  Use whenever the user asks to create a logo, design a brand mark or icon, build a visual identity,
  generate favicon/app icon packs, refine or vectorize a logo concept, create dark/light logo
  variants, or animate a logo reveal.
---

# Logo Design & Brand Pack Skill

Author clean geometric vector SVGs, export transparent multi-size PNG/ICO packs using the local headless Chrome/Edge + Pillow script, and visually inspect every rendered lockup before delivery.

## 6-Step Workflow

1. **Brief & Concept Alignment**
   - Extract brand name, industry, audience, vibe, palette, and required surfaces from the prompt.
   - Ask only for missing essentials using the 5-question intake in [references/brand-discovery-and-critique.md](./references/brand-discovery-and-critique.md).
   - Never default to generic AI clichés (brain circuits, glowing infinity swooshes, random neon gradients, unrequested sparkles).

2. **Explore 2–3 Distinct Directions**
   - Unless the user already locked a single concept, propose or sketch **2–3 genuinely different visual metaphors** (e.g., geometric monogram, abstract mark, combination wordmark).
   - Keep early concepts simple enough to recognize instantly as a 1-color silhouette.

3. **Author Precision Vector SVGs**
   - Follow [references/svg-craft-and-lockups.md](./references/svg-craft-and-lockups.md) for integer `viewBox` grids, optical centering, namespaced `<defs>` IDs, and zero raster `data:image` embeds.
   - Build the standard 5-lockup set:
     - `logo-mark.svg` — standalone square icon (`0 0 128 128` or `0 0 512 512`)
     - `logo-primary.svg` — full horizontal/stacked color lockup for light backgrounds
     - `logo-dark.svg` — full lockup tuned for dark backgrounds (`#0B0F17`)
     - `logo-mono-black.svg` — solid single-color black (`#000000` / `#0F172A`)
     - `logo-mono-white.svg` — solid single-color white (`#FFFFFF`)

4. **Export Production Pack**
   Run [export_logo_pack.py](./scripts/export_logo_pack.py) to produce clean transparent PNGs (`1024`, `512`, `192`, `180`, `64`, `32`, `16`), multi-resolution `favicon.ico` (`16/32/48/64`), `brand-preview.html`, and `preview-sheet.png`:
   ```powershell
   python "C:\Users\USER\.gemini\config\skills\logo-design\scripts\export_logo_pack.py" `
     --name "Brand Name" `
     --mark "svg/logo-mark.svg" `
     --primary "svg/logo-primary.svg" `
     --dark "svg/logo-dark.svg" `
     --mono-black "svg/logo-mono-black.svg" `
     --mono-white "svg/logo-mono-white.svg" `
     --out "brand-pack"
   ```

5. **Mandatory Visual QA**
   - Open `preview-sheet.png`, `png/mark-512.png`, and `png/logo-primary.png` with `read_file` before reporting completion.
   - Audit every mark against the **7-point QA rubric** in [references/brand-discovery-and-critique.md](./references/brand-discovery-and-critique.md) (silhouette, 16px/32px favicon legibility, optical balance, light/dark contrast, memorability, clean geometry, mark-to-type spacing). Fix flaws in SVG source and re-export.

6. **Deliver Clean Pack & Next Steps**
   - Summarize deliverables with clickable `file://` links to `svg/`, `png/`, `favicon.ico`, `brand-preview.html`, and `preview-sheet.png`, plus the HTML `<link>` snippet from [references/svg-craft-and-lockups.md](./references/svg-craft-and-lockups.md).

## Optional Studio Extensions
- **Layered studio SVG editing:** Use the `craft-flow` MCP tools (`generate_layered_svg`, `edit_svg`, `inspect_svg`) when visual iterative layer editing is helpful.
- **Photorealistic brand mockups:** Use `image-generator` (Nano Banana) or `google-flow-kit` for packaging, merch, signage, or presentation slides **after** the vector SVG is locked (never use raster AI output directly as the final vector logo).
- **Animated SVG logo reveal:** Load the `animejs` skill and animate `svg.createDrawable()` paths, opacity/scale lockups, and `createTimeline()` sequences directly on the exported vector SVG.
