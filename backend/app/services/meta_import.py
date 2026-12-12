"""Safe Meta Ad Library URL parsing and optional official API enrichment.

Public Meta pages are never scraped and provider URLs are never fetched. When
an authorized Ad Library API token is configured, the importer attempts a
bounded Graph API lookup and otherwise falls back to a saved source reference.
"""

from dataclasses import dataclass
from datetime import datetime
import re
from typing import Any
from urllib.parse import parse_qs, urlencode, urlsplit, urlunsplit, parse_qsl

import httpx


_ALLOWED_HOSTS = {"facebook.com", "www.facebook.com", "m.facebook.com"}
_ALLOWED_PATHS = {
    "/ads/library", "/ads/library/", "/ads/archive", "/ads/archive/",
    "/ads/archive/render_ad", "/ads/archive/render_ad/",
}
_META_FIELDS = ",".join((
    "id", "page_id", "page_name", "ad_creative_bodies",
    "ad_creative_link_titles", "ad_creative_link_descriptions",
    "ad_creative_link_captions", "ad_delivery_start_time",
    "ad_delivery_stop_time", "publisher_platforms", "ad_snapshot_url",
))


@dataclass(frozen=True)
class ParsedMetaAdUrl:
    ad_id: str
    canonical_url: str


def parse_meta_ad_library_url(value: str) -> ParsedMetaAdUrl:
    """Validate a Meta Ad Library URL without making any outbound request."""
    if not isinstance(value, str) or not value.strip():
        raise ValueError("Paste a Meta Ad Library URL.")

    raw = value.strip()
    if len(raw) > 2048:
        raise ValueError("The URL is too long.")

    try:
        parsed = urlsplit(raw)
    except ValueError as exc:
        raise ValueError("The URL is malformed.") from exc

    if parsed.scheme.lower() != "https":
        raise ValueError("Only secure https:// Meta Ad Library links are supported.")
    try:
        port = parsed.port
    except ValueError as exc:
        raise ValueError("The URL contains an invalid port.") from exc
    if parsed.username or parsed.password or port not in (None, 443):
        raise ValueError("The URL contains an unsupported host or port.")

    host = (parsed.hostname or "").lower().rstrip(".")
    if host not in _ALLOWED_HOSTS:
        raise ValueError("Use a facebook.com Meta Ad Library URL.")
    if parsed.path not in _ALLOWED_PATHS:
        raise ValueError("The link must point to /ads/library/ or /ads/archive/.")

    query = parse_qs(parsed.query, keep_blank_values=True)
    ids = query.get("id", [])
    if len(ids) != 1 or not ids[0].isdigit() or not (1 <= len(ids[0]) <= 40):
        raise ValueError("The link must contain one numeric Meta Ad Library ad ID.")

    ad_id = ids[0]
    canonical = urlunsplit(("https", "www.facebook.com", "/ads/library/", urlencode({"id": ad_id}), ""))
    return ParsedMetaAdUrl(ad_id=ad_id, canonical_url=canonical)


@dataclass(frozen=True)
class MetaAdLookup:
    """Result from an optional, authorized Meta Graph API lookup."""

    status: str
    metadata: dict[str, Any] | None = None


def _first_text(value: Any) -> str | None:
    if isinstance(value, str):
        return value.strip() or None
    if isinstance(value, list):
        items = [item.strip() for item in value if isinstance(item, str) and item.strip()]
        return "\n\n".join(items) or None
    return None


def _clean_snapshot_url(value: Any) -> str | None:
    """Remove credentials from a provider-supplied snapshot URL before storing it."""
    if not isinstance(value, str) or not value.strip():
        return None
    try:
        parsed = urlsplit(value)
        if parsed.scheme != "https" or parsed.username or parsed.password:
            return None
        if parsed.port not in (None, 443) or (parsed.hostname or "").lower() not in {
            "facebook.com", "www.facebook.com", "m.facebook.com"
        }:
            return None
        query = [(key, val) for key, val in parse_qsl(parsed.query, keep_blank_values=True)
                 if key.lower() not in {"access_token", "appsecret_proof", "token"}]
        return urlunsplit((parsed.scheme, parsed.netloc, parsed.path, urlencode(query), ""))
    except ValueError:
        return None


def lookup_meta_ad_by_id(
    ad_id: str,
    access_token: str | None,
    api_version: str = "v27.0",
) -> MetaAdLookup:
    """Try a direct read of an Archived Ad node using an optional Meta API token.

    The API's documented coverage is limited. A failed/empty lookup is not an
    import failure: callers should preserve the link and fall back to assisted
    capture. This function never scrapes the public Meta website and never
    follows provider-supplied URLs.
    """
    if not access_token:
        return MetaAdLookup(status="not_configured")
    if not re.fullmatch(r"v\d+\.\d+", api_version):
        return MetaAdLookup(status="unavailable")

    endpoint = f"https://graph.facebook.com/{api_version}/{ad_id}"
    try:
        response = httpx.get(
            endpoint,
            params={"fields": _META_FIELDS},
            headers={"Authorization": f"Bearer {access_token}"},
            timeout=httpx.Timeout(7.0, connect=3.0),
            follow_redirects=False,
        )
        if response.status_code != 200:
            return MetaAdLookup(status="unavailable")
        payload = response.json()
        if not isinstance(payload, dict) or str(payload.get("id", "")) != ad_id:
            return MetaAdLookup(status="unavailable")
    except (httpx.HTTPError, ValueError, TypeError):
        return MetaAdLookup(status="unavailable")

    delivery_start = payload.get("ad_delivery_start_time")
    normalized_start = None
    if isinstance(delivery_start, str):
        try:
            normalized_start = datetime.fromisoformat(delivery_start.replace("Z", "+00:00")).isoformat()
        except ValueError:
            normalized_start = None

    metadata = {
        "page_id": payload.get("page_id") if isinstance(payload.get("page_id"), str) else None,
        "page_name": payload.get("page_name") if isinstance(payload.get("page_name"), str) else None,
        "ad_text": _first_text(payload.get("ad_creative_bodies")),
        "headline": _first_text(payload.get("ad_creative_link_titles")),
        "description": _first_text(payload.get("ad_creative_link_descriptions")),
        "link_captions": payload.get("ad_creative_link_captions") if isinstance(payload.get("ad_creative_link_captions"), list) else [],
        "ad_delivery_start_time": normalized_start,
        "ad_delivery_stop_time": payload.get("ad_delivery_stop_time") if isinstance(payload.get("ad_delivery_stop_time"), str) else None,
        "publisher_platforms": payload.get("publisher_platforms") if isinstance(payload.get("publisher_platforms"), list) else [],
        "ad_snapshot_url": _clean_snapshot_url(payload.get("ad_snapshot_url")),
    }
    # Do not report enrichment as complete if the node came back without any
    # usable creative/page details.
    useful = any(metadata.get(key) for key in ("page_name", "ad_text", "headline", "description", "ad_snapshot_url"))
    return MetaAdLookup(status="imported" if useful else "unavailable", metadata=metadata if useful else None)
