# SVG Craft & Lockup Standards

Precision rules for authoring vector logos that render cleanly across browsers, print, favicons, and dark/light UIs.

---

## Precision Vector Construction Rules

1. **Integer `viewBox` grid:**
   - Square mark / icon: `viewBox="0 0 128 128"` or `viewBox="0 0 512 512"`
   - Horizontal primary lockup: e.g., `viewBox="0 0 480 128"` (tight vertical fit around mark + wordmark, consistent baseline)
   - Never rely on missing `viewBox` or fractional outer dimensions.
2. **Pure vector geometry:**
   - Use clean primitives (`<path>`, `<circle>`, `<rect>`, `<polygon>`) and crisp geometric coordinates.
   - **Zero raster embeds** (`<image href="data:image/...">`) inside final logo SVGs.
   - Keep gradients subtle and purposeful — ensure the logo still works in flat 1-color monochrome without gradients.
3. **Optical centering (not just math centering):**
   - Triangles, play arrows, and asymmetric marks lean visually left/right; shift them ~2–5% of canvas width toward their visual center of mass.
   - Horizontal wordmarks: align text vertically to cap-height / optical midline rather than raw descender box.
4. **Consistent stroke & corner rhythm:**
   - Keep corner radii and stroke widths harmonious (e.g., if outer frame radius is `24`, inner cutouts use `8–12`; if primary stroke is `8`, secondary stroke is `8` or `6`).
   - Add explicit `stroke-linecap="round"` / `stroke-linejoin="round"` (or sharp `miter`/`square`) consistently.
5. **Namespaced `<defs>` IDs:**
   - Prefix every gradient/clipPath/mask ID with the brand slug (e.g., `id="acme-grad-primary"`, `id="acme-clip-mark"`) so multiple inline SVGs on the same page never collide.
6. **Text & portability note:**
   - When authoring SVGs for web delivery without guaranteed custom fonts installed in headless Chrome, prefer clean system geometric fallbacks (`'Inter', 'Segoe UI', 'Helvetica Neue', Arial, sans-serif`) or outline critical display glyphs as `<path>` geometry so shapes never shift across machines.

---

## Standard 5-Lockup Matrix

| File | Background Target | Color Treatment |
|---|---|---|
| `logo-mark.svg` | Any (square avatar, favicon, app icon) | Full brand color on transparent canvas (or intentional badge container) |
| `logo-primary.svg` | Light (`#FFFFFF`, `#F8FAFC`) | Full color mark + dark ink wordmark (`#0F172A` / `#111827`) |
| `logo-dark.svg` | Dark (`#0B0F17`, `#09090B`) | Brightened/adjusted color mark + crisp light wordmark (`#F8FAFC` / `#FFFFFF`) |
| `logo-mono-black.svg` | Print, stamps, light docs | Single solid fill (`#000000` or `#0F172A`), zero gradients |
| `logo-mono-white.svg` | Photos, dark overlays, merch | Single solid fill (`#FFFFFF`), zero gradients |

### Clear Space & Minimum Size
- **Clear space:** Maintain at least `0.5x`–`1x` of the mark's unit height on all four sides (no text, borders, or UI edges inside that margin).
- **Minimum sizes:**
  - Standalone mark: `16px` digital favicon (verify stroke gaps stay open at 16px!) / `10mm` print.
  - Full horizontal lockup: `96px–120px` digital width / `25mm` print. Below that, drop the wordmark and show `logo-mark.svg` alone.

---

## Recommended Brand Pack Layout

```text
<brand-pack>/
├── svg/
│   ├── logo-mark.svg
│   ├── logo-primary.svg
│   ├── logo-dark.svg
│   ├── logo-mono-black.svg
│   └── logo-mono-white.svg
├── png/
│   ├── mark-1024.png
│   ├── mark-512.png
│   ├── icon-192.png
│   ├── apple-touch-icon.png   (180x180)
│   ├── favicon-64.png
│   ├── favicon-32.png
│   ├── favicon-16.png
│   ├── logo-primary.png       (1600w transparent)
│   ├── logo-dark.png          (1600w transparent)
│   ├── logo-mono-black.png    (1600w transparent)
│   └── logo-mono-white.png    (1600w transparent)
├── favicon.ico                (16, 32, 48, 64)
├── brand-preview.html
├── preview-sheet.png
└── brand-tokens.json          (optional palette + font pairings)
```

### HTML Favicon Snippet
```html
<link rel="icon" type="image/svg+xml" href="/svg/logo-mark.svg" />
<link rel="icon" type="image/x-icon" href="/favicon.ico" sizes="16x16 32x32 48x48 64x64" />
<link rel="icon" type="image/png" sizes="32x32" href="/png/favicon-32.png" />
<link rel="icon" type="image/png" sizes="16x16" href="/png/favicon-16.png" />
<link rel="apple-touch-icon" sizes="180x180" href="/png/apple-touch-icon.png" />
```
