from app.schemas.creative_analysis import CreativeAnalysisResult, EvidenceItem
from app.services.verification import verify_copy_evidence, _merge_duplicate_multimodal


def make_result():
    return CreativeAnalysisResult(
        summary="A short advertisement.",
        evidence=[],
    )


def test_verifier_does_not_synthesize_brand_specific_claims():
    result = make_result()
    verified = verify_copy_evidence(
        result,
        "",
        has_media=True,
        has_copy=False,
    )
    assert verified.evidence == []


def test_visual_and_audio_evidence_remain_distinguishable():
    result = make_result()
    result.evidence = [
        EvidenceItem(claim="Trial price", quote="₹1", source="audio", start_seconds=2.0, end_seconds=3.0),
        EvidenceItem(claim="Trial price", quote="₹1", source="visual", start_seconds=2.0, end_seconds=3.0),
    ]
    verified = verify_copy_evidence(result, "", has_media=True, has_copy=False)
    assert len(verified.evidence) == 1
    assert set(verified.evidence[0].source_refs) == {"audio", "visual"}
    assert all(item.classification != "DIRECTLY_OBSERVED" or item.quote for item in verified.evidence)


def test_copy_quote_is_verified_only_when_exactly_present_in_captured_copy():
    result = make_result()
    result.evidence = [EvidenceItem(claim="Headline", quote="Learn English today", source="ad_copy")]
    verified = verify_copy_evidence(result, "Learn English today", has_media=False, has_copy=True)
    assert verified.evidence[0].verification == "verified_exact"
    assert verified.evidence[0].classification == "ADVERTISER_CLAIM"


def test_duplicate_multimodal_evidence_keeps_source_provenance():
    items = [
        EvidenceItem(claim="Trial price", quote="₹1", source="audio", start_seconds=2.0, end_seconds=3.0),
        EvidenceItem(claim="Trial price", quote="₹1", source="visual", start_seconds=2.0, end_seconds=3.0),
    ]
    merged = _merge_duplicate_multimodal(items)
    assert len(merged) == 1
    assert set(merged[0].source_refs) == {"audio", "visual"}


def test_occurrence_preservation_keeps_non_overlapping_source_events():
    items = [
        EvidenceItem(claim="Trial price", quote="₹1", source="audio", start_seconds=2.0, end_seconds=3.0),
        EvidenceItem(claim="Trial price", quote="₹1", source="audio", start_seconds=8.0, end_seconds=9.0),
        EvidenceItem(claim="Trial price", quote="₹1", source="visual", start_seconds=8.0, end_seconds=9.0),
        EvidenceItem(claim="Trial price", quote="₹1", source="audio", start_seconds=2.0, end_seconds=3.0),
    ]
    preserved = _merge_duplicate_multimodal(items, preserve_occurrences=True)
    assert len(preserved) == 3
    assert {(item.source, item.start_seconds, item.end_seconds) for item in preserved} == {
        ("audio", 2.0, 3.0), ("audio", 8.0, 9.0), ("visual", 8.0, 9.0),
    }


def test_occurrence_preserving_merge_prefers_narrower_overlapping_timestamp():
    items = [
        EvidenceItem(claim="Download count", quote="10M+ Downloads", source="visual", start_seconds=24.5, end_seconds=29.5),
        EvidenceItem(claim="Download count displayed", quote="10M+ Downloads", source="visual", start_seconds=26.0, end_seconds=28.0),
    ]
    merged = _merge_duplicate_multimodal(items, preserve_occurrences=True)
    assert len(merged) == 1
    assert (merged[0].start_seconds, merged[0].end_seconds) == (26.0, 28.0)


def test_semantically_duplicate_offer_terms_are_collapsed():
    from app.services.verification import deduplicate_offer_terms
    assert deduplicate_offer_terms([
        "Cancellation procedure", "Cancellation procedure and timing", "Trial duration",
        "Trial duration (number of days)", "Renewal price", "Post-trial recurring subscription price",
        "Autopay billing frequency", "Autopay billing frequency",
    ]) == [
        "Cancellation procedure and timing", "Trial duration (number of days)",
        "Post-trial recurring subscription price", "Autopay billing frequency",
    ]


def test_empty_captured_copy_does_not_become_separator_text():
    from app.services.source_material import build_captured_copy_text
    assert build_captured_copy_text(None, "", "   ", None) == ""
    assert build_captured_copy_text(None, "Install", " ") == "Install"
    assert build_captured_copy_text(" Primary text ", None, "Headline") == "Primary text\nHeadline"


def test_analysis_basis_reflects_only_inputs_that_exist():
    from app.services.source_material import resolve_analysis_basis
    assert resolve_analysis_basis(has_video=True, has_image=False, has_copy=False) == "video"
    assert resolve_analysis_basis(has_video=True, has_image=False, has_copy=True) == "video_and_copy"
    assert resolve_analysis_basis(has_video=False, has_image=True, has_copy=False) == "image"
    assert resolve_analysis_basis(has_video=False, has_image=True, has_copy=True) == "image_and_copy"
    assert resolve_analysis_basis(has_video=False, has_image=False, has_copy=True) == "copy_only"


def test_audio_evidence_remains_unverified_model_transcription():
    result = make_result()
    result.evidence = [EvidenceItem(claim="Spoken claim", quote="Try it now", source="audio")]
    verified = verify_copy_evidence(result, "", has_media=True, has_copy=False)
    assert verified.evidence[0].verification == "not_found"
    assert verified.evidence[0].classification == "ADVERTISER_CLAIM"
    assert verified.evidence[0].confidence == "low"


def test_numeric_source_claim_without_evidence_quote_is_flagged_for_review():
    result = make_result()
    from app.schemas.creative_analysis import TimelineEvent
    result.timeline = [TimelineEvent(
        start_seconds=29.5,
        end_seconds=31.7,
        event_type="offer",
        on_screen_text="₹1 trial · 10M+ downloads · 1,200 learners purchased today",
    )]
    result.evidence = [
        EvidenceItem(claim="Intro price", quote="₹1", source="visual"),
        EvidenceItem(claim="Download count", quote="10M+ downloads", source="visual"),
    ]
    verified = verify_copy_evidence(result, "", has_media=True, has_copy=False)
    assert any("near 29.5s" in item and "no matching evidence quote" in item for item in verified.limitations)
    assert verified.confidence_breakdown["evidence_coverage"] == "review_needed_numeric_claims_missing_evidence_quotes"
    assert verified.confidence == "low"


def test_numeric_source_claim_is_not_flagged_when_a_matching_quote_exists():
    result = make_result()
    from app.schemas.creative_analysis import TimelineEvent
    result.timeline = [TimelineEvent(
        start_seconds=29.5,
        end_seconds=31.7,
        event_type="offer",
        on_screen_text="1,200 learners purchased today",
    )]
    result.evidence = [EvidenceItem(
        claim="Purchase count shown",
        quote="1,200 learners purchased today",
        source="visual",
    )]
    verified = verify_copy_evidence(result, "", has_media=True, has_copy=False)
    assert not any("no matching evidence quote" in item for item in verified.limitations)


def test_one_time_purchase_does_not_inherit_subscription_disclosures():
    result = make_result()
    from app.schemas.creative_analysis import ConversionIntelligence, OfferIntelligence
    result.conversion_intelligence = ConversionIntelligence(
        summary="One-time offer.",
        offer_intelligence=OfferIntelligence(stated_price="₹2,999"),
    )
    verified = verify_copy_evidence(
        result, "Buy once for ₹2,999. Lifetime access.",
        has_media=False, has_copy=True,
    )
    assert verified.conversion_intelligence.offer_intelligence.unresolved_terms == []


def test_recurring_subscription_gets_contextual_missing_terms():
    result = make_result()
    from app.schemas.creative_analysis import ConversionIntelligence, OfferIntelligence
    result.conversion_intelligence = ConversionIntelligence(
        summary="Subscription offer.",
        offer_intelligence=OfferIntelligence(stated_price="₹499"),
    )
    verified = verify_copy_evidence(
        result, "Subscribe monthly for ₹499.",
        has_media=False, has_copy=True,
    )
    terms = verified.conversion_intelligence.offer_intelligence.unresolved_terms
    assert "Post-trial recurring subscription price" in terms
    assert "Autopay billing frequency" in terms
    assert "Cancellation procedure and timing" in terms


def test_trial_term_is_only_requested_when_trial_is_present():
    result = make_result()
    from app.schemas.creative_analysis import ConversionIntelligence, OfferIntelligence
    result.conversion_intelligence = ConversionIntelligence(
        summary="Trial offer.",
        offer_intelligence=OfferIntelligence(stated_price="₹1"),
    )
    verified = verify_copy_evidence(
        result, "Start your 7-day free trial.",
        has_media=False, has_copy=True,
    )
    terms = verified.conversion_intelligence.offer_intelligence.unresolved_terms
    assert "Trial duration (number of days)" in terms


def test_audio_quote_must_match_transcript_and_remains_unverified():
    result = make_result()
    from app.schemas.creative_analysis import TranscriptSegment
    result.transcript = [TranscriptSegment(
        start_seconds=1.0, end_seconds=2.0, text="Speak with confidence today."
    )]
    result.evidence = [
        EvidenceItem(claim="Spoken claim", quote="Speak with confidence", source="audio"),
        EvidenceItem(claim="Invented quote", quote="Guaranteed fluency in 3 days", source="audio"),
    ]
    verified = verify_copy_evidence(result, "", has_media=True, has_copy=False)
    assert verified.evidence[0].verification == "matched_to_model_transcript_unverified"
    assert verified.evidence[0].confidence == "medium"
    assert verified.evidence[1].verification == "not_found"
    assert verified.evidence[1].confidence == "low"


def test_evidence_timestamp_outside_media_duration_is_invalidated():
    result = make_result()
    result.evidence = [
        EvidenceItem(claim="Invalid timestamp", quote="A claim", source="audio",
                     start_seconds=500.0, end_seconds=501.0)
    ]
    verified = verify_copy_evidence(
        result, "", has_media=True, has_copy=False, media_duration_seconds=30.0
    )
    item = verified.evidence[0]
    assert item.verification == "invalid_timestamp"
    assert item.confidence == "low"
    assert item.start_seconds is None
    assert item.end_seconds is None
