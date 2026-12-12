import httpx

from app.services.meta_import import lookup_meta_ad_by_id, parse_meta_ad_library_url


def test_meta_import_accepts_archive_render_url_and_canonicalizes():
    parsed = parse_meta_ad_library_url(
        "https://m.facebook.com/ads/archive/render_ad/?id=123456789&__cft__[0]=ignored"
    )
    assert parsed.ad_id == "123456789"
    assert parsed.canonical_url == "https://www.facebook.com/ads/library/?id=123456789"


def test_meta_import_rejects_duplicate_id_parameters():
    import pytest

    with pytest.raises(ValueError, match="one numeric"):
        parse_meta_ad_library_url(
            "https://www.facebook.com/ads/library/?id=123&id=456"
        )


def test_meta_api_lookup_without_token_uses_safe_fallback(monkeypatch):
    def unexpected_request(*args, **kwargs):
        raise AssertionError("Meta API should not be called without a token")

    monkeypatch.setattr("app.services.meta_import.httpx.get", unexpected_request)
    result = lookup_meta_ad_by_id("123456789", None)
    assert result.status == "not_configured"
    assert result.metadata is None


def test_meta_api_lookup_normalizes_official_metadata_and_strips_snapshot_token(monkeypatch):
    called = {}
    payload = {
        "id": "123456789",
        "page_id": "991122",
        "page_name": "Example Advertiser",
        "ad_creative_bodies": ["First creative body", "Second card body"],
        "ad_creative_link_titles": ["Try it today"],
        "ad_creative_link_descriptions": ["Introductory offer"],
        "ad_creative_link_captions": ["Open app"],
        "ad_delivery_start_time": "2026-11-01T00:00:00+0000",
        "ad_delivery_stop_time": "2026-11-30T23:59:59+0000",
        "publisher_platforms": ["facebook", "instagram"],
        "ad_snapshot_url": "https://www.facebook.com/ads/archive/render_ad/?id=123456789&access_token=secret-value",
    }

    def fake_get(url, **kwargs):
        called["url"] = url
        called.update(kwargs)
        request = httpx.Request("GET", url)
        return httpx.Response(200, json=payload, request=request)

    monkeypatch.setattr("app.services.meta_import.httpx.get", fake_get)
    result = lookup_meta_ad_by_id("123456789", "test-token", "v27.0")

    assert result.status == "imported"
    assert result.metadata["page_name"] == "Example Advertiser"
    assert result.metadata["ad_text"] == "First creative body\n\nSecond card body"
    assert result.metadata["headline"] == "Try it today"
    assert result.metadata["publisher_platforms"] == ["facebook", "instagram"]
    assert "access_token" not in result.metadata["ad_snapshot_url"]
    assert "secret-value" not in result.metadata["ad_snapshot_url"]
    assert called["headers"]["Authorization"] == "Bearer test-token"
    assert "access_token" not in called["params"]
    assert called["follow_redirects"] is False


def test_meta_api_lookup_requires_matching_ad_id(monkeypatch):
    def fake_get(url, **kwargs):
        return httpx.Response(200, json={"id": "different-id", "page_name": "Wrong"}, request=httpx.Request("GET", url))

    monkeypatch.setattr("app.services.meta_import.httpx.get", fake_get)
    result = lookup_meta_ad_by_id("123456789", "test-token")
    assert result.status == "unavailable"
    assert result.metadata is None


def test_meta_api_lookup_failure_returns_assisted_capture(monkeypatch):
    def fake_get(url, **kwargs):
        return httpx.Response(403, json={"error": {"message": "not authorized"}}, request=httpx.Request("GET", url))

    monkeypatch.setattr("app.services.meta_import.httpx.get", fake_get)
    result = lookup_meta_ad_by_id("123456789", "test-token")
    assert result.status == "unavailable"
    assert result.metadata is None
