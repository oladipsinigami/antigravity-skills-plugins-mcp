# Brand Discovery, Archetypes & QA Critique Rubric

Use this guide before sketching concepts and again during Step 5 visual QA.

---

## Concise 5-Question Intake (Ask Only What Is Missing)
1. **Brand & Descriptor:** Exact spelling/capitalization (and optional short tagline or product category).
2. **Audience & Positioning:** Who it serves and what distinguishes it from 2–3 competitors.
3. **Personality / Tone:** 3 adjectives (e.g., *sharp, technical, trustworthy* vs. *warm, editorial, human*).
4. **Color & Surface Constraints:** Preferred palette, avoid list, and primary surfaces (dark app UI, light site, mobile icon, print).
5. **Logo Archetype Preference:** Icon-only, wordmark, monogram, combination lockup, or open to exploration.

---

## Archetype Decision Table

| Archetype | Best For | Key Risk to Avoid |
|---|---|---|
| **Wordmark** | Short, distinctive names (3–8 chars) with strong typographic identity | Looking like plain uncustomized system text |
| **Lettermark / Monogram** | Long or multi-word names, app icons, square avatars | Forced/unreadable ligatures or cliché overlapping letters |
| **Abstract Mark** | Tech platforms, products with no literal object, scalable systems | Generic meaningless swooshes, random hexagons, or stock cubes |
| **Pictorial Mark** | Strong literal brand name or iconic visual metaphor | Too much fine illustration detail that dies at 16px |
| **Combination Lockup** | Startups/brands needing both full name recognition and standalone icon | Disconnected mark weight vs. wordmark weight |
| **Emblem / Badge** | Heritage brands, clubs, studios, packaging stamps | Muddy tiny text that collapses on favicons |

---

## Anti-Cliché Rules
- Avoid **default AI motifs**: glowing brains, circuit-node spheres, generic purple-to-cyan infinity ribbons, overused rocket ships, shield+lightning combos, and unrequested four-point sparkles.
- Prefer **one memorable structural idea** (negative space cut, distinctive letter join, bold geometric tension) over stacking three ideas together.
- Test every mark stripped of color and glow: if it feels weak in pure `#000000` on `#FFFFFF`, fix the shape before touching color.

---

## Mandatory 7-Point Visual QA Rubric (Inspect Rendered PNGs)

Open `preview-sheet.png` and `png/mark-512.png` with `read_file`, then score every item pass/fail:

1. **1-Color Silhouette Test:** Immediately recognizable and balanced in `logo-mono-black` and `logo-mono-white` with zero gradients.
2. **16px / 32px Favicon Stress Test:** Inner gaps stay visibly open and silhouette doesn't blur into a solid blob on the favicon strip.
3. **Optical Balance & Alignment:** Mark looks centered inside its square frame and aligned with the wordmark baseline (not mathematically skewed).
4. **Light & Dark Contrast:** Both `logo-primary` on `#FFFFFF` and `logo-dark` on `#0B0F17` read effortlessly with clear visual hierarchy.
5. **Mark-to-Type Proportion:** Spacing between mark and wordmark feels deliberate (roughly `0.3x`–`0.6x` of mark height) and stroke weights harmonize.
6. **Clean Geometry & Edges:** No clipping at `viewBox` boundaries, no unintended gaps, overlapping z-order artifacts, or stray nodes.
7. **Distinctiveness & Memorability:** Avoids generic template feel; reads as an intentional, ownable brand mark.
