#!/usr/bin/env python3
"""
MCP Server for Wikimedia Commons and Openverse.

Provides zero-API-key search and item-level rights/provenance lookups across:
- Wikimedia Commons (images, archival photos, SVG/diagrams, audio, video)
- Openverse (images & audio with ready-to-paste attribution)

Every item returns explicit commercial_use_status and clearance_flag fields.
"""

from __future__ import annotations

import asyncio
import html
import json
import re
from enum import Enum
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import quote

import httpx
from mcp.server.mcpserver import MCPServer
from pydantic import BaseModel, ConfigDict, Field, field_validator

mcp = MCPServer("wikimedia_mcp")

COMMONS_API_URL = "https://commons.wikimedia.org/w/api.php"
OPENVERSE_BASE_URL = "https://api.openverse.org/v1"
USER_AGENT = "AntigravityDocumentaryStudio/1.0 (https://commons.wikimedia.org/wiki/Commons:API; local-studio)"

_TAG_RE = re.compile(r"<[^>]+>")


def _strip_html(value: Optional[str]) -> str:
    if not value:
        return ""
    cleaned = html.unescape(_TAG_RE.sub("", str(value)))
    return re.sub(r"\s+", " ", cleaned).strip()


def _meta_val(extmeta: Dict[str, Any], key: str) -> str:
    entry = extmeta.get(key)
    if isinstance(entry, dict):
        return _strip_html(entry.get("value"))
    return ""


def _classify_rights(license_short: str, license_url: str = "") -> Tuple[str, str]:
    """Classify item-level license conservatively for documentary publishing."""
    combined = f"{license_short} {license_url}".lower().strip()
    if not combined:
        return ("unclear", "DO NOT PUBLISH UNTIL CLEARED")

    if "noncommercial" in combined or re.search(r"\bnc\b|by-nc|nc-sa|nc-nd", combined):
        return ("restricted_noncommercial", "DO NOT PUBLISH COMMERCIALLY — NC LICENSE")

    if "noderivs" in combined or re.search(r"\bnd\b|by-nd", combined):
        return ("restricted_no_derivatives", "DO NOT MODIFY — ND LICENSE")

    if any(tok in combined for tok in ("cc0", "public domain", "publicdomain", "pd-", "pdm")):
        return ("allowed", "PUBLIC_DOMAIN")

    if (
        re.search(r"\bcc[\s-]?by(?:-sa)?\b", combined)
        or re.search(r"^by(?:-sa)?$", license_short.lower().strip())
        or "/licenses/by/" in combined
        or "/licenses/by-sa/" in combined
    ):
        return ("allowed", "CLEAR_WITH_ATTRIBUTION")

    return ("unclear", "DO NOT PUBLISH UNTIL CLEARED")


def _handle_api_error(e: Exception) -> str:
    if isinstance(e, httpx.HTTPStatusError):
        code = e.response.status_code
        if code == 404:
            return "Error: Resource not found (HTTP 404). Verify the title or identifier."
        if code == 429:
            return "Error: Rate limit exceeded (HTTP 429). Wait briefly before retrying."
        if code == 503:
            return "Error: Upstream service temporarily busy (HTTP 503). Retry shortly."
        return f"Error: API request failed with HTTP {code}."
    if isinstance(e, httpx.TimeoutException):
        return "Error: Request timed out. Retry in a moment."
    return f"Error: Unexpected {type(e).__name__}: {e}"


async def _get_json(url: str, params: Dict[str, Any], is_wikimedia: bool = False) -> Dict[str, Any]:
    headers = {"User-Agent": USER_AGENT, "Accept": "application/json"}
    async with httpx.AsyncClient(headers=headers, timeout=25.0, follow_redirects=True) as client:
        for attempt in range(2):
            resp = await client.get(url, params=params)
            if resp.status_code in (429, 503) and attempt == 0:
                await asyncio.sleep(1.5)
                continue
            resp.raise_for_status()
            data = resp.json()
            if is_wikimedia and isinstance(data, dict):
                err = data.get("error", {})
                if err.get("code") == "cirrussearch-too-busy-error" and attempt == 0:
                    await asyncio.sleep(1.5)
                    continue
            return data
    raise RuntimeError("Request failed after retry.")


class CommonsFileType(str, Enum):
    ANY = "any"
    BITMAP = "bitmap"
    DRAWING = "drawing"
    VIDEO = "video"
    AUDIO = "audio"


class LicenseType(str, Enum):
    ALL = "all"
    COMMERCIAL = "commercial"
    MODIFICATION = "modification"


class AudioCategory(str, Enum):
    ANY = "any"
    MUSIC = "music"
    SOUND_EFFECT = "sound_effect"
    AUDIOBOOK = "audiobook"
    NEWS = "news"
    PODCAST = "podcast"
    PRONUNCIATION = "pronunciation"


class CommonsSearchInput(BaseModel):
    """Input schema for searching Wikimedia Commons files."""

    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    query: str = Field(
        ...,
        description="Search query for Wikimedia Commons files (e.g., 'Apollo 11 moon landing', 'vintage cinema projector').",
        min_length=2,
        max_length=200,
    )
    filetype: CommonsFileType = Field(
        default=CommonsFileType.ANY,
        description="Optional file type filter: 'any', 'bitmap', 'drawing', 'video', or 'audio'.",
    )
    limit: int = Field(default=8, description="Number of results to return (1-20).", ge=1, le=20)
    offset: int = Field(default=0, description="Pagination offset (0+).", ge=0, le=500)


class CommonsFileInfoInput(BaseModel):
    """Input schema for retrieving item-level provenance on a Wikimedia Commons file."""

    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    title: str = Field(
        ...,
        description="Wikimedia Commons file title (e.g., 'File:Cinema popcorn bucket.jpg' or 'Cinema popcorn bucket.jpg').",
        min_length=2,
        max_length=300,
    )

    @field_validator("title")
    @classmethod
    def ensure_file_prefix(cls, v: str) -> str:
        s = v.strip()
        if not s.lower().startswith("file:"):
            s = f"File:{s}"
        return s


class OpenverseImagesInput(BaseModel):
    """Input schema for searching openly licensed images via Openverse."""

    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    query: str = Field(
        ...,
        description="Search query for images (e.g., 'cinema popcorn', 'retro theater').",
        min_length=2,
        max_length=200,
    )
    license_type: LicenseType = Field(
        default=LicenseType.COMMERCIAL,
        description="License filter: 'commercial' (default), 'modification', or 'all'.",
    )
    source: Optional[str] = Field(
        default=None,
        description="Optional Openverse source slug (e.g., 'wikimedia', 'flickr', 'nasa', 'rawpixel').",
        max_length=60,
    )
    page_size: int = Field(default=8, description="Results per page (1-20).", ge=1, le=20)
    page: int = Field(default=1, description="1-based page index.", ge=1, le=100)


class OpenverseAudioInput(BaseModel):
    """Input schema for searching openly licensed audio via Openverse."""

    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    query: str = Field(
        ...,
        description="Search query for audio/music/SFX (e.g., 'movie theater ambience', 'cinematic piano').",
        min_length=2,
        max_length=200,
    )
    license_type: LicenseType = Field(
        default=LicenseType.COMMERCIAL,
        description="License filter: 'commercial' (default), 'modification', or 'all'.",
    )
    category: AudioCategory = Field(
        default=AudioCategory.ANY,
        description="Optional category: 'any', 'music', 'sound_effect', 'audiobook', 'news', 'podcast', or 'pronunciation'.",
    )
    page_size: int = Field(default=8, description="Results per page (1-20).", ge=1, le=20)
    page: int = Field(default=1, description="1-based page index.", ge=1, le=100)


def _format_commons_page(page: Dict[str, Any], include_details: bool = False) -> Dict[str, Any]:
    title = page.get("title", "")
    ii_list = page.get("imageinfo") or []
    ii = ii_list[0] if ii_list else {}
    ext = ii.get("extmetadata") or {}

    license_short = _meta_val(ext, "LicenseShortName")
    license_url = _meta_val(ext, "LicenseUrl")
    attr_required_raw = _meta_val(ext, "AttributionRequired").lower()
    artist = _meta_val(ext, "Artist")
    credit = _meta_val(ext, "Credit")
    date_val = _meta_val(ext, "DateTimeOriginal") or _meta_val(ext, "DateTime") or ii.get("timestamp", "")
    description = _meta_val(ext, "ImageDescription")
    if len(description) > 320 and not include_details:
        description = description[:317] + "..."

    commercial_status, clearance_flag = _classify_rights(license_short, license_url)
    page_url = ii.get("descriptionurl") or f"https://commons.wikimedia.org/wiki/{quote(title.replace(' ', '_'))}"

    record: Dict[str, Any] = {
        "title": title,
        "page_url": page_url,
        "file_url": ii.get("url", ""),
        "mime": ii.get("mime", ""),
        "width": ii.get("width"),
        "height": ii.get("height"),
        "size_bytes": ii.get("size"),
        "artist": artist,
        "date": date_val,
        "license_short": license_short,
        "license_url": license_url,
        "attribution_required": attr_required_raw != "false" if attr_required_raw else (clearance_flag == "CLEAR_WITH_ATTRIBUTION"),
        "commercial_use_status": commercial_status,
        "clearance_flag": clearance_flag,
        "description": description,
    }
    if include_details:
        usage_terms = _meta_val(ext, "UsageTerms")
        attribution = _meta_val(ext, "Attribution") or (
            f'"{title}" by {artist or "Unknown"} ({license_short or "see license"}) via Wikimedia Commons — {page_url}'
        )
        categories = [c.get("title", "") for c in (page.get("categories") or [])]
        record.update(
            {
                "sha1": ii.get("sha1", ""),
                "timestamp": ii.get("timestamp", ""),
                "credit": credit,
                "usage_terms": usage_terms,
                "suggested_attribution": attribution,
                "categories": categories,
                "restrictions": _meta_val(ext, "Restrictions"),
            }
        )
    return record


@mcp.tool(
    name="wikimedia_search_commons",
    annotations={
        "title": "Search Wikimedia Commons",
        "readOnlyHint": True,
        "destructiveHint": False,
        "idempotentHint": True,
        "openWorldHint": True,
    },
)
async def wikimedia_search_commons(params: CommonsSearchInput) -> str:
    """Search Wikimedia Commons files (images, video, audio, diagrams) with item-level license metadata.

    Returns JSON containing page_url, direct file_url, mime, dimensions, artist, date,
    license_short, license_url, commercial_use_status, and clearance_flag for each hit.
    Items with unclear or restricted licenses are flagged explicitly.
    """
    try:
        gsrsearch = params.query
        if params.filetype != CommonsFileType.ANY:
            gsrsearch = f"{gsrsearch} filetype:{params.filetype.value}"

        data = await _get_json(
            COMMONS_API_URL,
            {
                "action": "query",
                "generator": "search",
                "gsrnamespace": 6,
                "gsrsearch": gsrsearch,
                "gsrlimit": params.limit,
                "gsroffset": params.offset,
                "prop": "imageinfo",
                "iiprop": "url|extmetadata|mime|size|sha1",
                "format": "json",
            },
            is_wikimedia=True,
        )
        if "error" in data:
            return json.dumps({"error": data["error"], "query": params.query}, indent=2)

        pages_dict = (data.get("query") or {}).get("pages") or {}
        ordered_pages = sorted(pages_dict.values(), key=lambda p: p.get("index", 9999))
        items = [_format_commons_page(p, include_details=False) for p in ordered_pages]
        total_hits = ((data.get("query") or {}).get("searchinfo") or {}).get("totalhits")
        cont = data.get("continue") or {}
        next_offset = cont.get("gsroffset")

        return json.dumps(
            {
                "source": "wikimedia_commons",
                "query": params.query,
                "filetype": params.filetype.value,
                "total_hits": total_hits,
                "count": len(items),
                "offset": params.offset,
                "next_offset": next_offset,
                "items": items,
            },
            indent=2,
            ensure_ascii=False,
        )
    except Exception as e:
        return _handle_api_error(e)


@mcp.tool(
    name="wikimedia_get_file_info",
    annotations={
        "title": "Get Wikimedia Commons File Provenance",
        "readOnlyHint": True,
        "destructiveHint": False,
        "idempotentHint": True,
        "openWorldHint": True,
    },
)
async def wikimedia_get_file_info(params: CommonsFileInfoInput) -> str:
    """Fetch complete item-level provenance, license terms, SHA-1, and categories for a Wikimedia Commons file.

    Accepts titles with or without the 'File:' prefix (e.g., 'File:Cinema popcorn bucket.jpg').
    """
    try:
        data = await _get_json(
            COMMONS_API_URL,
            {
                "action": "query",
                "titles": params.title,
                "prop": "imageinfo|categories",
                "iiprop": "url|extmetadata|mime|size|sha1|timestamp",
                "cllimit": 20,
                "format": "json",
            },
            is_wikimedia=True,
        )
        if "error" in data:
            return json.dumps({"error": data["error"], "title": params.title}, indent=2)

        pages_dict = (data.get("query") or {}).get("pages") or {}
        if not pages_dict:
            return f"No Wikimedia Commons record found for '{params.title}'."

        page = next(iter(pages_dict.values()))
        if "missing" in page:
            return f"File not found on Wikimedia Commons: '{params.title}'."

        return json.dumps(
            _format_commons_page(page, include_details=True),
            indent=2,
            ensure_ascii=False,
        )
    except Exception as e:
        return _handle_api_error(e)


def _format_openverse_item(raw: Dict[str, Any], media_kind: str) -> Dict[str, Any]:
    lic = str(raw.get("license") or "")
    lic_ver = str(raw.get("license_version") or "")
    lic_short = f"CC {lic.upper()} {lic_ver}".strip() if lic and lic not in ("cc0", "pdm") else lic.upper()
    lic_url = str(raw.get("license_url") or "")
    commercial_status, clearance_flag = _classify_rights(lic_short, lic_url)

    item: Dict[str, Any] = {
        "id": raw.get("id", ""),
        "title": raw.get("title", ""),
        "landing_url": raw.get("foreign_landing_url", ""),
        "creator": raw.get("creator", ""),
        "creator_url": raw.get("creator_url", ""),
        "source": raw.get("source", ""),
        "license": lic,
        "license_version": lic_ver,
        "license_url": lic_url,
        "attribution": raw.get("attribution", ""),
        "commercial_use_status": commercial_status,
        "clearance_flag": clearance_flag,
    }
    if media_kind == "image":
        item.update(
            {
                "image_url": raw.get("url", ""),
                "thumbnail_url": raw.get("thumbnail", ""),
                "width": raw.get("width"),
                "height": raw.get("height"),
                "filetype": raw.get("filetype"),
            }
        )
    else:
        item.update(
            {
                "audio_url": raw.get("url", ""),
                "duration_ms": raw.get("duration"),
                "filetype": raw.get("filetype"),
                "genres": raw.get("genres") or [],
            }
        )
    return item


@mcp.tool(
    name="openverse_search_images",
    annotations={
        "title": "Search Openverse Images",
        "readOnlyHint": True,
        "destructiveHint": False,
        "idempotentHint": True,
        "openWorldHint": True,
    },
)
async def openverse_search_images(params: OpenverseImagesInput) -> str:
    """Search openly licensed images across Wikimedia, Flickr, NASA, museums, and more via Openverse.

    Defaults to commercial-use-allowed licenses. Returns landing_url, image_url, attribution,
    commercial_use_status, and clearance_flag for every result.
    """
    try:
        query_params: Dict[str, Any] = {
            "q": params.query,
            "page_size": params.page_size,
            "page": params.page,
        }
        if params.license_type != LicenseType.ALL:
            query_params["license_type"] = params.license_type.value
        if params.source:
            query_params["source"] = params.source

        data = await _get_json(f"{OPENVERSE_BASE_URL}/images/", query_params)
        results = [_format_openverse_item(r, "image") for r in (data.get("results") or [])]

        return json.dumps(
            {
                "source": "openverse_images",
                "query": params.query,
                "license_type": params.license_type.value,
                "result_count": data.get("result_count", len(results)),
                "page": data.get("page", params.page),
                "page_count": data.get("page_count", 1),
                "items": results,
            },
            indent=2,
            ensure_ascii=False,
        )
    except Exception as e:
        return _handle_api_error(e)


@mcp.tool(
    name="openverse_search_audio",
    annotations={
        "title": "Search Openverse Audio",
        "readOnlyHint": True,
        "destructiveHint": False,
        "idempotentHint": True,
        "openWorldHint": True,
    },
)
async def openverse_search_audio(params: OpenverseAudioInput) -> str:
    """Search openly licensed music, sound effects, and audio clips via Openverse.

    Defaults to commercial-use-allowed licenses. Returns landing_url, audio_url, duration_ms,
    attribution, commercial_use_status, and clearance_flag for every result.
    """
    try:
        query_params: Dict[str, Any] = {
            "q": params.query,
            "page_size": params.page_size,
            "page": params.page,
        }
        if params.license_type != LicenseType.ALL:
            query_params["license_type"] = params.license_type.value
        if params.category != AudioCategory.ANY:
            query_params["category"] = params.category.value

        data = await _get_json(f"{OPENVERSE_BASE_URL}/audio/", query_params)
        results = [_format_openverse_item(r, "audio") for r in (data.get("results") or [])]

        return json.dumps(
            {
                "source": "openverse_audio",
                "query": params.query,
                "license_type": params.license_type.value,
                "category": params.category.value,
                "result_count": data.get("result_count", len(results)),
                "page": data.get("page", params.page),
                "page_count": data.get("page_count", 1),
                "items": results,
            },
            indent=2,
            ensure_ascii=False,
        )
    except Exception as e:
        return _handle_api_error(e)


if __name__ == "__main__":
    mcp.run()
