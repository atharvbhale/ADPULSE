
from __future__ import annotations

import re
from typing import Iterable

from app.schemas.creative_analysis import (
    CreativeAnalysisResult,
    EvidenceItem,
)

VALID_CLASSIFICATIONS = {
    "MODEL_OBSERVATION",
    "ADVERTISER_CLAIM",
    "USER_PROVIDED",
    "EXTERNALLY_VERIFIED",
    "MODEL_HYPOTHESIS",
}

CONFIDENCE_RANK = {
    "low": 0,
    "medium": 1,
    "high": 2,
}

AUDIO_SOURCES = {"audio", "transcript"}
VISUAL_SOURCES = {"visual", "image", "video"}
COPY_SOURCES = {"ad_copy", "copy"}
USER_SOURCES = {"user", "user_provided", "manual"}
EXTERNAL_SOURCES = {"external", "external_source"}
MATERIAL_NUMERIC_CLAIM = re.compile(
    r"(?:₹\s*\d[\d,]*(?:\.\d+)?|\b(?:rs\.?|inr|usd|\$)\s*\d[\d,]*(?:\.\d+)?|"
    r"\b\d[\d,]*(?:\.\d+)?\s*(?:%|k\+?|m\+?|million|crore|lakh|"
    r"downloads?|users?|learners?|purchases?|purchased|customers?|reviews?|ratings?|"
    r"days?|hours?|months?|years?)\b|\b\d+\s*/\s*\d+\b)",
    re.IGNORECASE,
)


def _norm(value: str | None) -> str:
    """Normalize text for deterministic comparisons."""
    if not value:
        return ""
    return " ".join(value.split()).casefold()


def _source_parts(item: EvidenceItem) -> set[str]:
    """Return normalized modality/source identifiers."""
    parts = set()

    if item.source:
        parts.update(
            part.strip().casefold()
            for part in item.source.split("+")
            if part.strip()
        )

    parts.update(
        str(part).strip().casefold()
        for part in (item.source_refs or [])
        if str(part).strip()
    )

    return parts


def _lowest_confidence(first: str, second: str) -> str:
    """Keep the least-supported confidence when merging evidence."""
    first_rank = CONFIDENCE_RANK.get((first or "low").casefold(), 0)
    second_rank = CONFIDENCE_RANK.get((second or "low").casefold(), 0)

    rank = min(first_rank, second_rank)

    for label, value in CONFIDENCE_RANK.items():
        if value == rank:
            return label

    return "low"


def _classify(item: EvidenceItem) -> str:
    """
    Classify evidence conservatively.

    An explicit advertiser claim is preserved.
    Visual descriptions are observations unless explicitly identified
    as advertiser claims.
    Model-generated external verification is not accepted as proof.
    """
    existing = (item.classification or "").upper()
    source_parts = _source_parts(item)

    if existing == "USER_PROVIDED":
        return "USER_PROVIDED"

    if existing == "ADVERTISER_CLAIM":
        return "ADVERTISER_CLAIM"

    if existing == "MODEL_OBSERVATION":
        return "MODEL_OBSERVATION"

    if existing == "EXTERNALLY_VERIFIED":
        # The schema has no independently validated citation field.
        # Do not allow a model label alone to establish verification.
        if source_parts.intersection(EXTERNAL_SOURCES) and item.source_refs:
            return "MODEL_HYPOTHESIS"
        return "MODEL_HYPOTHESIS"

    if source_parts.intersection(USER_SOURCES):
        return "USER_PROVIDED"

    if source_parts.intersection(COPY_SOURCES | AUDIO_SOURCES) and item.quote:
        return "ADVERTISER_CLAIM"

    if source_parts.intersection(VISUAL_SOURCES):
        return "MODEL_OBSERVATION"

    return "MODEL_HYPOTHESIS"


def _normalize_item(
    item: EvidenceItem,
    source_text: str,
    transcript_text: str,
    visual_text: str,
) -> None:
    """Normalize provenance and verification without overstating certainty."""
    source_parts = _source_parts(item)
    item.classification = _classify(item)

    quote = _norm(item.quote)
    normalized_source_text = _norm(source_text)

    if source_parts.intersection(COPY_SOURCES):
        if quote and normalized_source_text and quote in normalized_source_text:
            item.verification = "verified_exact"
            item.confidence = "high"
        else:
            item.verification = "not_found"
            item.confidence = "low"
            item.limitations = list(dict.fromkeys(
                (item.limitations or [])
                + ["The quoted text could not be matched exactly to supplied Meta ad copy."]
            ))

    elif source_parts.intersection(AUDIO_SOURCES):
        if quote and _norm(quote) in _norm(transcript_text):
            item.verification = "matched_to_model_transcript_unverified"
            item.confidence = "medium"
        elif quote:
            item.verification = "not_found"
            item.confidence = "low"
            item.limitations = list(dict.fromkeys(
                (item.limitations or [])
                + ["The quoted words do not match the supplied model transcript; do not rely on this quote."]
            ))
        else:
            item.verification = "model_transcription_unverified"
            item.confidence = "low"
        item.limitations = list(dict.fromkeys(
            (item.limitations or [])
            + ["Audio transcription is model-generated and has not been independently checked."]
        ))

    elif source_parts.intersection(VISUAL_SOURCES):
        if quote and _norm(quote) in _norm(visual_text):
            item.verification = "matched_to_model_ocr_unverified"
            item.confidence = "medium"
        elif quote:
            item.verification = "not_found"
            item.confidence = "low"
            item.limitations = list(dict.fromkeys(
                (item.limitations or [])
                + ["The quoted words do not match supplied on-screen text; do not rely on this quote."]
            ))
        else:
            item.verification = "model_observation"
            item.confidence = "medium"
        item.limitations = list(dict.fromkeys(
            (item.limitations or [])
            + ["Visual evidence is model-generated; advertiser claims shown in the creative are not independently verified."]
        ))

    elif source_parts.intersection(USER_SOURCES):
        item.verification = "user_provided"
        item.confidence = "medium"

    elif source_parts.intersection(EXTERNAL_SOURCES):
        item.verification = "unverified"
        item.classification = "MODEL_HYPOTHESIS"
        item.confidence = "low"
        item.limitations = list(dict.fromkeys(
            (item.limitations or [])
            + ["External verification was not independently established by this analysis."]
        ))

    else:
        if item.verification == "verified":
            item.verification = "unverified"

        item.confidence = "low"

    if item.start_seconds is None and item.end_seconds is not None:
        item.start_seconds = item.end_seconds

    if item.end_seconds is None and item.start_seconds is not None:
        item.end_seconds = item.start_seconds


def _all_evidence(result: CreativeAnalysisResult) -> Iterable[EvidenceItem]:
    """Yield evidence from every supported analysis section."""
    yield from result.evidence

    for dimension in result.dimensions.values():
        yield from dimension.evidence

    conversion = result.conversion_intelligence

    if conversion:
        for dimension in conversion.dimensions.values():
            yield from dimension.evidence

        for hypothesis in conversion.customer_resistance:
            yield from hypothesis.evidence

        if conversion.offer_intelligence:
            yield from conversion.offer_intelligence.evidence


def _merge_duplicate_multimodal(
    items: list[EvidenceItem],
    *,
    preserve_occurrences: bool = False,
) -> list[EvidenceItem]:
    """
    Merge duplicate claims while retaining modality references.

    In occurrence-preserving mode, different non-overlapping occurrences remain
    separate. Overlapping detections of the same claim, quote, and modality are
    consolidated because they describe the same source moment (for example,
    two model timeline windows that both include the same on-screen text).
    Confidence is never upgraded during merging.
    """
    if preserve_occurrences:
        preserved: list[EvidenceItem] = []

        for item in items:
            source_key = (item.source or "").casefold()
            item_quote = _norm(item.quote)
            item_claim = _norm(item.claim)
            duplicate = None

            for prior in preserved:
                if (prior.source or "").casefold() != source_key:
                    continue

                prior_quote = _norm(prior.quote)
                prior_claim = _norm(prior.claim)
                same_source_statement = bool(
                    (item_quote and prior_quote and item_quote == prior_quote)
                    or (item_claim and prior_claim and item_claim == prior_claim)
                )
                if not same_source_statement:
                    continue

                # Without complete timing, use identical source wording or
                # claim as the conservative occurrence identity.
                if (
                    prior.start_seconds is None
                    or prior.end_seconds is None
                    or item.start_seconds is None
                    or item.end_seconds is None
                ):
                    duplicate = prior
                    break

                overlaps = max(prior.start_seconds, item.start_seconds) <= min(
                    prior.end_seconds, item.end_seconds
                )
                if overlaps:
                    duplicate = prior
                    break

            if duplicate is None:
                item.source_refs = sorted(
                    set(item.source_refs or [])
                    | ({item.source} if item.source else set())
                )
                if item.quote and item.source:
                    item.source_quotes = dict(item.source_quotes or {})
                    item.source_quotes.setdefault(item.source, item.quote)
                preserved.append(item)
                continue

            duplicate.source_refs = sorted(
                set(duplicate.source_refs or [])
                | set(item.source_refs or [])
                | ({duplicate.source} if duplicate.source else set())
                | ({item.source} if item.source else set())
            )
            duplicate.source_quotes = dict(duplicate.source_quotes or {})
            if item.quote and item.source:
                duplicate.source_quotes.setdefault(item.source, item.quote)

            # Keep the narrower interval when one model window contains
            # another: the precise text/audio timestamp is more useful than
            # a coarse scene-level interval. Use a union only for partial
            # overlaps where neither interval contains the other.
            if (
                duplicate.start_seconds is not None
                and duplicate.end_seconds is not None
                and item.start_seconds is not None
                and item.end_seconds is not None
            ):
                prior_start, prior_end = duplicate.start_seconds, duplicate.end_seconds
                item_start, item_end = item.start_seconds, item.end_seconds
                prior_contains_item = prior_start <= item_start and prior_end >= item_end
                item_contains_prior = item_start <= prior_start and item_end >= prior_end
                if prior_contains_item:
                    duplicate.start_seconds = item_start
                    duplicate.end_seconds = item_end
                elif not item_contains_prior:
                    duplicate.start_seconds = min(prior_start, item_start)
                    duplicate.end_seconds = max(prior_end, item_end)
            elif duplicate.start_seconds is None or duplicate.end_seconds is None:
                if item.start_seconds is not None and item.end_seconds is not None:
                    duplicate.start_seconds = item.start_seconds
                    duplicate.end_seconds = item.end_seconds

            duplicate.confidence = _lowest_confidence(
                duplicate.confidence,
                item.confidence,
            )
            duplicate.limitations = list(dict.fromkeys(
                (duplicate.limitations or []) + (item.limitations or [])
            ))
            if item.classification == "ADVERTISER_CLAIM":
                duplicate.classification = "ADVERTISER_CLAIM"

        return preserved

    merged: list[EvidenceItem] = []
    index: dict[tuple[str, str], EvidenceItem] = {}

    for item in items:
        claim_key = _norm(item.claim)
        quote_key = _norm(item.quote)

        # A price claim can be represented by different modalities
        # with slightly different quote formatting.
        if "trial price" in claim_key:
            quote_key = ""

        key = (claim_key, quote_key)
        prior = index.get(key)

        if prior is None:
            item.source_refs = sorted(
                set(item.source_refs or [])
                | ({item.source} if item.source else set())
            )

            if item.quote and item.source:
                item.source_quotes = dict(item.source_quotes or {})
                item.source_quotes.setdefault(item.source, item.quote)

            merged.append(item)
            index[key] = item
            continue

        sources = set(prior.source_refs or [])

        if prior.source:
            sources.add(prior.source)

        if item.source:
            sources.add(item.source)

        sources.update(item.source_refs or [])
        prior.source_refs = sorted(sources)

        prior.source_quotes = dict(prior.source_quotes or {})

        if item.quote and item.source:
            prior.source_quotes[item.source] = item.quote

        if (
            prior.classification == "ADVERTISER_CLAIM"
            or item.classification == "ADVERTISER_CLAIM"
        ):
            prior.classification = "ADVERTISER_CLAIM"

        elif (
            prior.classification == "USER_PROVIDED"
            or item.classification == "USER_PROVIDED"
        ):
            prior.classification = "USER_PROVIDED"

        elif (
            prior.classification == "MODEL_OBSERVATION"
            or item.classification == "MODEL_OBSERVATION"
        ):
            prior.classification = "MODEL_OBSERVATION"

        else:
            prior.classification = "MODEL_HYPOTHESIS"

        prior.confidence = _lowest_confidence(
            prior.confidence,
            item.confidence,
        )

        prior.limitations = list(dict.fromkeys(
            (prior.limitations or []) + (item.limitations or [])
        ))

        if item.start_seconds is not None:
            existing_starts = [
                value
                for value in (prior.start_seconds, item.start_seconds)
                if value is not None
            ]
            prior.start_seconds = min(existing_starts)

        if item.end_seconds is not None:
            existing_ends = [
                value
                for value in (prior.end_seconds, item.end_seconds)
                if value is not None
            ]
            prior.end_seconds = max(existing_ends)

    return merged


def _has_modality(
    evidence: list[EvidenceItem],
    modalities: set[str],
) -> bool:
    """Check both primary source and merged source references."""
    return any(
        bool(_source_parts(item).intersection(modalities))
        for item in evidence
    )


def deduplicate_offer_terms(terms: Iterable[str]) -> list[str]:
    """Collapse semantically duplicate unresolved offer terms into canonical labels."""
    canonical = {
        "trial_duration": "Trial duration (number of days)",
        "renewal_price": "Post-trial recurring subscription price",
        "billing_frequency": "Autopay billing frequency",
        "cancellation": "Cancellation procedure and timing",
    }
    output: list[str] = []
    seen: set[str] = set()

    for raw in terms:
        if not isinstance(raw, str) or not raw.strip():
            continue
        value = " ".join(raw.split()).strip()
        normalized = _norm(value)

        if "trial" in normalized and any(
            token in normalized for token in ("duration", "days", "period", "length")
        ):
            bucket = "trial_duration"
        elif any(
            token in normalized
            for token in ("renewal price", "recurring", "post-trial", "renewal fee", "subscription price")
        ):
            bucket = "renewal_price"
        elif "autopay" in normalized or "billing frequency" in normalized:
            bucket = "billing_frequency"
        elif "cancel" in normalized or "cancellation" in normalized:
            bucket = "cancellation"
        else:
            bucket = normalized

        if bucket in seen:
            continue
        seen.add(bucket)
        output.append(canonical.get(bucket, value))

    return output


def _contextual_offer_terms(result: CreativeAnalysisResult, source_text: str) -> list[str]:
    """Suggest missing offer disclosures only when source material indicates they apply."""
    conversion = result.conversion_intelligence
    offer = conversion.offer_intelligence if conversion else None
    if offer is None:
        return []

    corpus_parts = [
        source_text,
        result.offer or "",
        offer.stated_commitment or "",
        offer.stated_price or "",
    ]
    corpus_parts.extend(segment.text for segment in result.transcript if segment.text)
    for event in result.timeline:
        corpus_parts.extend(
            value for value in (event.on_screen_text, event.spoken_content) if value
        )
    corpus = _norm(" ".join(corpus_parts))

    one_time = bool(re.search(
        r"\b(one[ -]time|pay once|single payment|lifetime access|non[- ]recurring)\b",
        corpus,
    ))
    trial = bool(re.search(r"\b(free trial|trial period|trial|try for free)\b", corpus))
    recurring = bool(re.search(
        r"\b(subscription|subscribe|recurring|autopay|monthly|annually|annual plan|"
        r"billed every|per month|per year|renewal)\b",
        corpus,
    ))

    proposed: list[str] = []
    existing = " ".join(offer.unresolved_terms or []).casefold()

    if trial and not re.search(r"\b(duration|days|weeks|period|length)\b", existing):
        proposed.append("Trial duration")
    if recurring and not one_time:
        if not re.search(r"\b(renewal|recurring price|subscription price|amount)\b", existing):
            proposed.append("Renewal price")
        if not re.search(r"\b(billing frequency|billing cadence|autopay|monthly|annually)\b", existing):
            proposed.append("Billing frequency")
        if not re.search(r"\b(cancel|cancellation)\b", existing):
            proposed.append("Cancellation procedure")
    return proposed


def calibrate_confidence(
    result: CreativeAnalysisResult,
    *,
    has_media: bool,
    has_copy: bool,
    source_text: str = "",
) -> None:
    """
    Calibrate confidence from actual source availability.

    This is confidence in the available analysis evidence, not a
    probability that the ad will perform successfully.
    """
    evidence = list(_all_evidence(result))

    visual = _has_modality(evidence, VISUAL_SOURCES)
    audio = _has_modality(evidence, AUDIO_SOURCES)

    direct = any(
        item.verification == "verified_exact"
        for item in evidence
    )

    if not has_media and not has_copy:
        overall = "low"

    elif has_media and (visual or audio):
        overall = "medium"

    elif has_copy and direct:
        overall = "medium"

    else:
        overall = "low"

    if not has_copy:
        result.limitations = list(dict.fromkeys(
            (result.limitations or [])
            + [
                "Meta primary text, headline, description and CTA metadata were not supplied; conclusions about the Meta placement itself are limited."
            ]
        ))

    if audio:
        result.limitations = list(dict.fromkeys(
            (result.limitations or [])
            + [
                "Audio-derived statements use model-generated transcription and remain unverified."
            ]
        ))

    if not evidence:
        result.limitations = list(dict.fromkeys(
            (result.limitations or [])
            + [
                "No structured evidence items were returned; dimension scores should be treated cautiously."
            ]
        ))

    result.confidence = overall

    result.confidence_breakdown = {
        "media_quality": (
            "unknown_without_independent_media_quality_review"
            if has_media
            else "no_media"
        ),
        "transcript_reliability": (
            "unverified_model_transcription"
            if audio
            else "not_applicable_or_not_returned"
        ),
        "evidence_coverage": (
            "partial"
            if evidence
            else "insufficient"
        ),
        "source_completeness": (
            "captured_copy_available"
            if has_copy
            else "meta_copy_metadata_missing"
        ),
        "contradictions": "not_detected_by_deterministic_checks",
    }

    conversion = result.conversion_intelligence

    if conversion:
        conversion.confidence = (
            "medium"
            if overall == "medium" and conversion.score_coverage >= 6
            else "low"
        )

        if conversion.offer_intelligence:
            terms = list(
                conversion.offer_intelligence.unresolved_terms or []
            )
            contextual_terms = _contextual_offer_terms(result, source_text)
            conversion.offer_intelligence.unresolved_terms = deduplicate_offer_terms(
                [*terms, *contextual_terms]
            )

        conversion.limitations = list(dict.fromkeys(
            (conversion.limitations or [])
            + [
                "Persuasion scores are heuristic judgments, not measured conversion outcomes."
            ]
        ))


def _numeric_claim_key(value: str) -> str:
    """Normalize a numeric claim token without discarding its full value."""
    return re.sub(r"[^0-9.]", "", value)


def audit_unrepresented_numeric_claims(result: CreativeAnalysisResult) -> list[str]:
    """Flag material numeric claims from source media that lack an evidence quote.

    This is a conservative coverage check, not OCR/ASR and not proof that every
    commercial claim has been extracted. It deliberately adds a limitation
    instead of synthesizing evidence the model did not provide.
    """
    source_segments: list[tuple[float | None, str]] = []
    for event in result.timeline:
        if event.on_screen_text:
            source_segments.append((event.start_seconds, event.on_screen_text))
        if event.spoken_content:
            source_segments.append((event.start_seconds, event.spoken_content))
    for segment in result.transcript:
        if segment.text:
            source_segments.append((segment.start_seconds, segment.text))

    evidence_quotes = [
        item.quote
        for item in _all_evidence(result)
        if item.quote and _source_parts(item).intersection(VISUAL_SOURCES | AUDIO_SOURCES)
    ]
    quoted_numeric = {
        _numeric_claim_key(match.group(0))
        for quote in evidence_quotes
        for match in MATERIAL_NUMERIC_CLAIM.finditer(quote)
        if _numeric_claim_key(match.group(0))
    }

    gaps: list[str] = []
    seen: set[tuple[str, int | None]] = set()
    for timestamp, text in source_segments:
        for match in MATERIAL_NUMERIC_CLAIM.finditer(text):
            key = _numeric_claim_key(match.group(0))
            if not key or key in quoted_numeric:
                continue
            identity = (key, round(timestamp) if timestamp is not None else None)
            if identity in seen:
                continue
            seen.add(identity)
            time_label = f"near {timestamp:.1f}s" if timestamp is not None else "in the supplied media"
            gaps.append(
                f"A material numeric/offer statement {time_label} is present in the source timeline "
                "but has no matching evidence quote. Review the claim inventory before relying on this report."
            )
    return gaps


def verify_copy_evidence(
    result: CreativeAnalysisResult,
    source_text: str,
    *,
    has_media: bool = False,
    has_copy: bool | None = None,
    preserve_occurrences: bool = False,
    media_duration_seconds: float | None = None,
) -> CreativeAnalysisResult:
    """
    Classify evidence provenance and calibrate analysis confidence.

    Exact textual matching is the only automatic verification performed
    against supplied Meta ad copy. Video and audio observations remain
    model-generated evidence.
    """
    source_text = source_text or ""

    transcript_parts = [segment.text for segment in result.transcript if segment.text]
    transcript_parts.extend(event.spoken_content for event in result.timeline if event.spoken_content)
    transcript_text = " ".join(transcript_parts)

    visual_parts = [text for frame in result.frame_observations for text in frame.on_screen_text]
    visual_parts.extend(event.on_screen_text for event in result.timeline if event.on_screen_text)
    visual_text = " ".join(visual_parts)

    for item in _all_evidence(result):
        _normalize_item(
            item,
            source_text,
            transcript_text,
            visual_text,
        )
        if media_duration_seconds is not None:
            invalid_time = (
                item.start_seconds is not None
                and (item.start_seconds < 0 or item.start_seconds > media_duration_seconds)
            ) or (
                item.end_seconds is not None
                and (item.end_seconds < 0 or item.end_seconds > media_duration_seconds)
            ) or (
                item.start_seconds is not None
                and item.end_seconds is not None
                and item.end_seconds < item.start_seconds
            )
            if invalid_time:
                item.verification = "invalid_timestamp"
                item.confidence = "low"
                item.start_seconds = None
                item.end_seconds = None
                item.frame_id = None
                item.limitations = list(dict.fromkeys(
                    (item.limitations or [])
                    + ["The evidence timestamp is outside the source media duration or has an invalid interval."]
                ))

    # Merge each collection independently. This preserves evidence
    # attached to its original dimension rather than moving it elsewhere.
    result.evidence = _merge_duplicate_multimodal(result.evidence, preserve_occurrences=preserve_occurrences)

    for dimension in result.dimensions.values():
        dimension.evidence = _merge_duplicate_multimodal(
            dimension.evidence,
            preserve_occurrences=preserve_occurrences,
        )

    conversion = result.conversion_intelligence

    if conversion:
        for dimension in conversion.dimensions.values():
            dimension.evidence = _merge_duplicate_multimodal(
                dimension.evidence,
                preserve_occurrences=preserve_occurrences,
            )

        for hypothesis in conversion.customer_resistance:
            hypothesis.evidence = _merge_duplicate_multimodal(
                hypothesis.evidence,
                preserve_occurrences=preserve_occurrences,
            )

            # An objection inferred from missing information is not
            # automatically a directly observed customer objection.
            if not hypothesis.evidence:
                hypothesis.confidence = "low"
            elif hypothesis.confidence == "high":
                hypothesis.confidence = "medium"

        if conversion.offer_intelligence:
            conversion.offer_intelligence.evidence = (
                _merge_duplicate_multimodal(
                    conversion.offer_intelligence.evidence,
                    preserve_occurrences=preserve_occurrences,
                )
            )

    actual_has_copy = (
        bool(source_text.strip())
        if has_copy is None
        else bool(has_copy)
    )

    calibrate_confidence(
        result,
        has_media=has_media,
        has_copy=actual_has_copy,
        source_text=source_text,
    )

    coverage_gaps = audit_unrepresented_numeric_claims(result)
    if coverage_gaps:
        result.limitations = list(dict.fromkeys((result.limitations or []) + coverage_gaps))
        result.confidence = "low"
        if result.conversion_intelligence:
            result.conversion_intelligence.confidence = "low"
        result.confidence_breakdown["evidence_coverage"] = "review_needed_numeric_claims_missing_evidence_quotes"

    return result


