from types import SimpleNamespace

from app.schemas.creative_analysis import CreativeAnalysisResult
from app.services.analyzers import GeminiCreativeAnalyzer


CREATIVE_DIMENSIONS = {
    key: {"score": 3, "rationale": "Reasoned assessment based on supplied creative.", "evidence": []}
    for key in (
        "hook_strength", "value_proposition_clarity", "audience_relevance",
        "emotional_appeal", "offer_clarity", "cta_strength",
        "visual_execution", "differentiation",
    )
}


def test_normalizes_multimodal_gemini_variants_without_discarding_core_analysis():
    analyzer = object.__new__(GeminiCreativeAnalyzer)
    payload = {
        "summary": {"finding": "The ad opens with a call interface."},
        "hook": ["Speak English fluently"],
        "visual_analysis": {
            "opening": "A phone-call interface appears.",
            "end_card": ["Try now", "₹1"],
        },
        "dimensions": CREATIVE_DIMENSIONS,
        "evidence": [{
            "claim": "A low-price trial is promoted.",
            "quote": "Try now",
            "source": ["visual"],
            "source_refs": ["frame_01", 2, {"id": "x"}],
            "source_quotes": {"visual": "Try now", "bad": 12},
            "start_seconds": "1.25",
            "end_seconds": "not-a-time",
            "limitations": ["Small text", None, 7],
            "confidence": {"value": "medium"},
        }],
        "timeline": [{
            "start_seconds": "0.0", "end_seconds": 2,
            "event_type": "opening", "visual_description": ["Phone", "call"],
            "on_screen_text": ["Speak now"], "confidence": ["medium"],
        }, {"event_type": "malformed optional event"}],
        "transcript": [{
            "start_seconds": "2", "end_seconds": "3.2", "text": ["Hello there"],
            "speaker": 1, "confidence": "medium",
        }, {"start_seconds": "bad", "text": "skip invalid segment"}],
        "frame_observations": [{
            "frame_id": "frame_0000001", "scene_description": ["Phone UI"],
            "visible_subjects": "Two illustrated characters", "visual_elements": ["call UI", 4],
            "on_screen_text": ["Riya"], "confidence": {"score": 0.8},
            "limitations": "Text is small",
        }],
        "video_analysis": '{"opening_hook":"Call interface"}',
        "conversion_intelligence": {
            "summary": "Potential trial offer.",
            "dimensions": {
                "offer_desirability": {"score": "4", "rationale": ["₹1 trial"], "evidence": []}
            },
            "customer_resistance": [{
                "objection": ["Trial terms are unclear"],
                "rationale": "Duration is not present in the supplied copy.",
                "confidence": "medium",
            }],
            "offer_intelligence": {
                "stated_price": "₹1", "stated_commitment": 12,
                "unresolved_terms": ["Renewal", None, 3],
            },
            "improvement_priorities": "Clarify trial duration",
            "limitations": ["No campaign performance data"],
            "confidence": "medium",
        },
    }

    normalized = analyzer._normalize_payload(payload)
    result = CreativeAnalysisResult.model_validate(normalized)

    assert "finding" in result.summary
    assert "Opening: A phone-call interface appears." in result.visual_analysis
    assert result.video_analysis["opening_hook"] == "Call interface"
    assert len(result.timeline) == 1
    assert result.transcript[0].text == '["Hello there"]'
    assert result.frame_observations[0].frame_id == "frame_000000"
    assert result.evidence[0].start_seconds == 1.25
    assert result.evidence[0].end_seconds is None
    assert result.evidence[0].source_refs == ["frame_01", "2", '{"id": "x"}']
    assert result.conversion_intelligence.dimensions["offer_desirability"].score == 4
    assert result.conversion_intelligence.offer_intelligence.stated_commitment is None
    assert result.conversion_intelligence.offer_intelligence.unresolved_terms == ["Renewal"]


def test_parse_response_reports_schema_paths_without_including_model_content():
    analyzer = object.__new__(GeminiCreativeAnalyzer)
    payload = {
        "summary": "Safe summary",
        "dimensions": CREATIVE_DIMENSIONS,
        "timeline": [{"start_seconds": 0, "end_seconds": 1}],
    }
    response = SimpleNamespace(parsed=payload, text="")
    # Force one invalid schema field after the normalization layer to verify
    # diagnostics contain only field paths and error types, never source content.
    analyzer._normalize_payload = lambda value: {
        **value,
        "timeline": [{"start_seconds": "not-a-number", "end_seconds": 1, "event_type": "opening"}],
    }

    try:
        analyzer._parse_response(response)
    except RuntimeError as exc:
        message = str(exc)
    else:
        raise AssertionError("Expected a safe schema diagnostic")

    assert "timeline" in message
    assert "validation" in message
    assert "Safe summary" not in message
