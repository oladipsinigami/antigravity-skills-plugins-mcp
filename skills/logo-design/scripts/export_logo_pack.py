#!/usr/bin/env python3
"""Export vector logo SVGs into a production PNG/ICO/preview pack using headless Chrome/Edge + Pillow.

Usage:
  python export_logo_pack.py --name "Acme" --mark logo-mark.svg --primary logo-primary.svg --out ./brand-pack
"""
from __future__ import annotations

import argparse
import html
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any

from PIL import Image


BROWSER_CANDIDATES = [
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
    os.path.expandvars(r"%LOCALAPPDATA%\Google\Chrome\Application\chrome.exe"),
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
]


def find_browser() -> str:
    for cand in BROWSER_CANDIDATES:
        if cand and os.path.isfile(cand):
            return cand
    for cmd in ("chrome", "google-chrome", "msedge", "chromium"):
        found = shutil.which(cmd)
        if found:
            return found
    raise FileNotFoundError("Could not find Chrome or Edge executable for headless SVG rendering.")


def parse_svg_dimensions(svg_path: Path) -> tuple[float, float]:
    text = svg_path.read_text(encoding="utf-8")
    try:
        root = ET.fromstring(text)
    except ET.ParseError:
        root = None

    if root is not None:
        vb = root.attrib.get("viewBox") or root.attrib.get("viewbox")
        if vb:
            parts = [float(x) for x in re.split(r"[\s,]+", vb.strip()) if x]
            if len(parts) == 4 and parts[2] > 0 and parts[3] > 0:
                return parts[2], parts[3]
        w_raw = root.attrib.get("width", "")
        h_raw = root.attrib.get("height", "")
        wm = re.match(r"^\s*([\d.]+)", w_raw)
        hm = re.match(r"^\s*([\d.]+)", h_raw)
        if wm and hm:
            w, h = float(wm.group(1)), float(hm.group(1))
            if w > 0 and h > 0:
                return w, h
    return 512.0, 512.0


def render_html_to_png(browser: str, html_content: str, out_png: Path, width: int, height: int, transparent: bool = True) -> None:
    out_png.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="logo_exp_") as tmpdir:
        tmp = Path(tmpdir)
        html_file = tmp / "render.html"
        profile_dir = tmp / "profile"
        profile_dir.mkdir(exist_ok=True)
        html_file.write_text(html_content, encoding="utf-8")

        args = [
            browser,
            "--headless=new",
            "--disable-gpu",
            "--no-first-run",
            "--no-default-browser-check",
            "--disable-extensions",
            "--hide-scrollbars",
            f"--user-data-dir={profile_dir}",
            "--force-device-scale-factor=1",
            f"--window-size={width},{height}",
            f"--screenshot={out_png.resolve()}",
        ]
        if transparent:
            args.append("--default-background-color=00000000")
        args.append(html_file.resolve().as_uri())

        r = subprocess.run(args, capture_output=True, text=True, timeout=60)
        if r.returncode != 0 or not out_png.is_file():
            raise RuntimeError(
                f"Headless browser render failed (rc={r.returncode}) for {out_png.name}: {r.stderr.strip()}"
            )


def render_svg_to_png(browser: str, svg_path: Path, out_png: Path, width: int, height: int) -> None:
    raw_svg = svg_path.read_text(encoding="utf-8")
    # Remove XML declaration / DOCTYPE so inline HTML5 parses cleanly
    clean_svg = re.sub(r"<\?xml[^>]*\?>", "", raw_svg, flags=re.IGNORECASE).strip()
    clean_svg = re.sub(r"<!DOCTYPE[^>]*>", "", clean_svg, flags=re.IGNORECASE).strip()

    wrapper = f"""<!doctype html>
<html>
<head>
<meta charset="utf-8" />
<style>
  html, body {{
    margin: 0;
    padding: 0;
    width: {width}px;
    height: {height}px;
    overflow: hidden;
    background: transparent;
    display: flex;
    align-items: center;
    justify-content: center;
  }}
  svg {{
    width: 100%;
    height: 100%;
    display: block;
    overflow: visible;
  }}
</style>
</head>
<body>
{clean_svg}
</body>
</html>
"""
    render_html_to_png(browser, wrapper, out_png, width, height, transparent=True)


def image_info(path: Path) -> dict[str, Any]:
    with Image.open(path) as im:
        im_rgba = im.convert("RGBA")
        alpha = im_rgba.getchannel("A")
        extrema = alpha.getextrema()
        has_transparency = extrema[0] < 255
        return {
            "path": str(path),
            "width": im.width,
            "height": im.height,
            "mode": im.mode,
            "has_transparency": has_transparency,
            "bytes": path.stat().st_size,
        }


def build_preview_html(brand_name: str, items: dict[str, str]) -> str:
    esc_name = html.escape(brand_name)
    cards: list[str] = []

    def card(title: str, rel_img: str | None, bg: str, fg: str, pad: str = "34px", max_h: str = "110px") -> str:
        if not rel_img:
            return ""
        return f"""
        <div class="card" style="background:{bg}; color:{fg};">
          <div class="stage" style="padding:{pad};">
            <img src="{rel_img}" alt="{html.escape(title)}" style="max-height:{max_h}; max-width:100%; object-fit:contain;" />
          </div>
          <div class="label">{html.escape(title)}</div>
        </div>
        """

    if "primary" in items:
        cards.append(card("Primary Lockup — Light", items["primary"], "#FFFFFF", "#334155"))
    if "dark" in items:
        cards.append(card("Dark Lockup — Dark", items["dark"], "#0B0F17", "#CBD5E1"))
    if "mono_black" in items:
        cards.append(card("Monochrome Black — Neutral", items["mono_black"], "#F1F5F9", "#334155"))
    if "mono_white" in items:
        cards.append(card("Monochrome White — Dark", items["mono_white"], "#0F172A", "#CBD5E1"))
    if "mark" in items:
        cards.append(card("Standalone Mark — Light", items["mark"], "#FFFFFF", "#334155", pad="26px", max_h="120px"))
        cards.append(card("Standalone Mark — Dark", items["mark"], "#0B0F17", "#CBD5E1", pad="26px", max_h="120px"))

    fav_strip = ""
    if "mark" in items:
        m = items["mark"]
        fav_strip = f"""
        <div class="strip">
          <div class="strip-title">Favicon &amp; App Icon Stress Test</div>
          <div class="strip-row">
            <div class="fav-box light"><img src="{m}" style="width:128px;height:128px;" /><span>128px</span></div>
            <div class="fav-box light"><img src="{m}" style="width:64px;height:64px;" /><span>64px</span></div>
            <div class="fav-box light"><img src="{m}" style="width:32px;height:32px;" /><span>32px</span></div>
            <div class="fav-box light"><img src="{m}" style="width:16px;height:16px;" /><span>16px</span></div>
            <div class="fav-box dark"><img src="{m}" style="width:64px;height:64px;" /><span>64px dark</span></div>
            <div class="fav-box dark"><img src="{m}" style="width:32px;height:32px;" /><span>32px dark</span></div>
            <div class="fav-box dark"><img src="{m}" style="width:16px;height:16px;" /><span>16px dark</span></div>
          </div>
        </div>
        """

    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width,initial-scale=1" />
<title>{esc_name} — Brand Logo Preview</title>
<style>
  * {{ box-sizing: border-box; }}
  html, body {{
    margin: 0;
    padding: 0;
    background: #E2E8F0;
    font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Inter, Roboto, Arial, sans-serif;
    color: #0F172A;
  }}
  .wrap {{
    max-width: 1380px;
    margin: 0 auto;
    padding: 28px 32px;
  }}
  header {{
    display: flex;
    justify-content: space-between;
    align-items: baseline;
    margin-bottom: 18px;
  }}
  h1 {{ margin: 0; font-size: 22px; font-weight: 700; letter-spacing: -0.02em; }}
  .meta {{ font-size: 13px; color: #475569; }}
  .grid {{
    display: grid;
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 16px;
  }}
  .card {{
    border-radius: 14px;
    overflow: hidden;
    border: 1px solid rgba(15, 23, 42, 0.08);
    display: flex;
    flex-direction: column;
    justify-content: space-between;
    min-height: 185px;
  }}
  .stage {{
    flex: 1;
    display: flex;
    align-items: center;
    justify-content: center;
  }}
  .label {{
    padding: 9px 14px;
    font-size: 12px;
    font-weight: 600;
    letter-spacing: 0.02em;
    border-top: 1px solid rgba(148, 163, 184, 0.25);
    opacity: 0.85;
  }}
  .strip {{
    margin-top: 16px;
    background: #FFFFFF;
    border-radius: 14px;
    padding: 18px 22px;
    border: 1px solid rgba(15, 23, 42, 0.08);
  }}
  .strip-title {{ font-size: 12px; font-weight: 700; text-transform: uppercase; letter-spacing: 0.06em; color: #475569; margin-bottom: 14px; }}
  .strip-row {{ display: flex; flex-wrap: wrap; gap: 18px; align-items: flex-end; }}
  .fav-box {{
    display: flex;
    flex-direction: column;
    align-items: center;
    gap: 6px;
    padding: 10px 12px;
    border-radius: 10px;
    font-size: 11px;
    font-weight: 600;
  }}
  .fav-box.light {{ background: #F8FAFC; color: #334155; border: 1px solid #E2E8F0; }}
  .fav-box.dark {{ background: #0B0F17; color: #CBD5E1; }}
  img {{ display: block; }}
</style>
</head>
<body>
  <div class="wrap">
    <header>
      <h1>{esc_name} — Logo Lockup &amp; Contrast Sheet</h1>
      <div class="meta">Vector SVG &rarr; Transparent PNG &amp; ICO Pack</div>
    </header>
    <div class="grid">
      {"".join(cards)}
    </div>
    {fav_strip}
  </div>
</body>
</html>
"""


def main() -> None:
    parser = argparse.ArgumentParser(description="Export SVG logo lockups into transparent PNGs, favicon.ico, and preview sheet.")
    parser.add_argument("--mark", help="Path to standalone square icon SVG")
    parser.add_argument("--primary", help="Path to primary light-background lockup SVG")
    parser.add_argument("--dark", help="Path to dark-background lockup SVG")
    parser.add_argument("--mono-black", dest="mono_black", help="Path to monochrome black SVG")
    parser.add_argument("--mono-white", dest="mono_white", help="Path to monochrome white SVG")
    parser.add_argument("--out", required=True, help="Output brand-pack directory")
    parser.add_argument("--name", default="Brand Logo", help="Display name for preview sheet")
    args = parser.parse_args()

    if not args.mark and not args.primary:
        parser.error("Provide at least one of --mark or --primary.")

    browser = find_browser()
    out_dir = Path(args.out).resolve()
    svg_dir = out_dir / "svg"
    png_dir = out_dir / "png"
    svg_dir.mkdir(parents=True, exist_ok=True)
    png_dir.mkdir(parents=True, exist_ok=True)

    manifest: dict[str, Any] = {
        "brand_name": args.name,
        "browser_used": browser,
        "out_dir": str(out_dir),
        "svgs": [],
        "pngs": [],
        "ico": None,
        "preview_html": None,
        "preview_sheet": None,
    }
    preview_rel_imgs: dict[str, str] = {}

    def stage_svg(src_str: str | None, dest_name: str) -> Path | None:
        if not src_str:
            return None
        src = Path(src_str).resolve()
        if not src.is_file():
            raise FileNotFoundError(f"SVG not found: {src}")
        dest = svg_dir / dest_name
        if src != dest:
            shutil.copy2(src, dest)
        manifest["svgs"].append(str(dest))
        return dest

    mark_svg = stage_svg(args.mark, "logo-mark.svg")
    primary_svg = stage_svg(args.primary, "logo-primary.svg")
    dark_svg = stage_svg(args.dark, "logo-dark.svg")
    mono_black_svg = stage_svg(args.mono_black, "logo-mono-black.svg")
    mono_white_svg = stage_svg(args.mono_white, "logo-mono-white.svg")

    # 1. Render square mark + Lanczos downscales + multi-size favicon.ico
    if mark_svg:
        mark_1024 = png_dir / "mark-1024.png"
        render_svg_to_png(browser, mark_svg, mark_1024, 1024, 1024)
        manifest["pngs"].append(image_info(mark_1024))
        preview_rel_imgs["mark"] = "png/mark-512.png"

        with Image.open(mark_1024) as base_im:
            base_rgba = base_im.convert("RGBA")
            for size, fname in [
                (512, "mark-512.png"),
                (192, "icon-192.png"),
                (180, "apple-touch-icon.png"),
                (64, "favicon-64.png"),
                (32, "favicon-32.png"),
                (16, "favicon-16.png"),
            ]:
                resized = base_rgba.resize((size, size), Image.Resampling.LANCZOS)
                out_p = png_dir / fname
                resized.save(out_p, format="PNG")
                manifest["pngs"].append(image_info(out_p))

            ico_path = out_dir / "favicon.ico"
            base_rgba.save(ico_path, format="ICO", sizes=[(16, 16), (32, 32), (48, 48), (64, 64)])
            manifest["ico"] = {"path": str(ico_path), "sizes": [16, 32, 48, 64], "bytes": ico_path.stat().st_size}

    # 2. Render full lockups at 1600w proportional height
    for key, svg_path, png_name in [
        ("primary", primary_svg, "logo-primary.png"),
        ("dark", dark_svg, "logo-dark.png"),
        ("mono_black", mono_black_svg, "logo-mono-black.png"),
        ("mono_white", mono_white_svg, "logo-mono-white.png"),
    ]:
        if not svg_path:
            continue
        vw, vh = parse_svg_dimensions(svg_path)
        width = 1600
        height = int(round(width * (vh / vw)))
        height = max(200, min(1600, height))
        out_p = png_dir / png_name
        render_svg_to_png(browser, svg_path, out_p, width, height)
        manifest["pngs"].append(image_info(out_p))
        preview_rel_imgs[key] = f"png/{png_name}"

    # 3. Build brand-preview.html & render preview-sheet.png (inline data URIs for self-contained screenshot)
    preview_html_path = out_dir / "brand-preview.html"
    preview_html = build_preview_html(args.name, preview_rel_imgs)
    preview_html_path.write_text(preview_html, encoding="utf-8")
    manifest["preview_html"] = str(preview_html_path)

    # For screenshot, point img src to absolute file:/// URIs so headless temp HTML resolves cleanly
    abs_rel_imgs = {k: (out_dir / v).resolve().as_uri() for k, v in preview_rel_imgs.items()}
    screenshot_html = build_preview_html(args.name, abs_rel_imgs)
    preview_png = out_dir / "preview-sheet.png"
    render_html_to_png(browser, screenshot_html, preview_png, 1440, 1080, transparent=False)
    manifest["preview_sheet"] = image_info(preview_png)

    print(json.dumps(manifest, indent=2))


if __name__ == "__main__":
    main()
