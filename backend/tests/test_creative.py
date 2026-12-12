from app.schemas.creative_analysis import CreativeAnalysisResult
from app.services.scoring import calculate_score
from app.services.verification import verify_copy_evidence


def test_score_requires_four_valid_dimensions():
    assert calculate_score({"hook_strength": {"score": 5}}) is None


def test_score_normalizes_available_dimensions():
    dimensions = {key: {"score": 5} for key in [
        "hook_strength", "value_proposition_clarity", "audience_relevance", "emotional_appeal"
    ]}
    assert calculate_score(dimensions) == 100


def test_copy_quotes_are_verified_exactly():
    result = CreativeAnalysisResult.model_validate({
        "summary": "A language-learning offer.",
        "evidence": [
            {"claim": "The ad uses this phrase", "quote": "Speak with confidence", "source": "ad_copy"},
            {"claim": "Unsupported phrase", "quote": "Guaranteed fluency", "source": "ad_copy"},
            {"claim": "A bright yellow background", "source": "visual"},
        ],
    })
    checked = verify_copy_evidence(result, "Start today. Speak with confidence!")
    assert checked.evidence[0].verification == "verified_exact"
    assert checked.evidence[1].verification == "not_found"
    assert checked.evidence[2].verification == "model_observation"


def test_conversion_score_requires_sufficient_dimension_coverage():
    from app.services.scoring import calculate_conversion_score

    dimensions = {
        "pain_point_recognition": {"score": 5},
        "problem_agitation": {"score": 4},
        "solution_problem_fit": {"score": 4},
        "offer_desirability": {"score": 3},
        "trust_and_proof": {"score": 4},
    }
    score, coverage = calculate_conversion_score(dimensions)
    assert score is None
    assert coverage == 5


def test_conversion_score_is_weighted_and_coverage_is_reported():
    from app.services.scoring import calculate_conversion_score

    dimensions = {
        key: {"score": 5}
        for key in (
            "pain_point_recognition", "problem_agitation", "solution_problem_fit",
            "offer_desirability", "trust_and_proof", "objection_removal",
            "action_motivation", "cta_conversion_clarity",
        )
    }
    score, coverage = calculate_conversion_score(dimensions)
    assert score == 100
    assert coverage == 8


def test_conversion_evidence_is_checked_against_ad_copy():
    from app.schemas.creative_analysis import CreativeAnalysisResult

    result = CreativeAnalysisResult.model_validate({
        "summary": "A sample ad.",
        "conversion_intelligence": {
            "summary": "The ad states a clear offer.",
            "dimensions": {
                "offer_desirability": {
                    "score": 4,
                    "rationale": "A low trial price is stated.",
                    "evidence": [{
                        "claim": "A ₹1 trial is mentioned.",
                        "quote": "Trial sirf ₹1 mein",
                        "source": "ad_copy",
                    }],
                }
            },
        },
    })
    checked = verify_copy_evidence(result, "Start your trial. Trial sirf ₹1 mein.")
    evidence = checked.conversion_intelligence.dimensions["offer_desirability"].evidence[0]
    assert evidence.verification == "verified_exact"


def test_malformed_optional_conversion_layer_does_not_break_core_xray():
    from app.services.analyzers import GeminiCreativeAnalyzer

    analyzer = object.__new__(GeminiCreativeAnalyzer)
    dimensions = {
        key: {"score": 3, "rationale": "A reasoned test assessment.", "evidence": []}
        for key in (
            "hook_strength", "value_proposition_clarity", "audience_relevance",
            "emotional_appeal", "offer_clarity", "cta_strength",
            "visual_execution", "differentiation",
        )
    }
    payload = analyzer._normalize_payload({
        "summary": "A valid creative assessment.",
        "dimensions": dimensions,
        "conversion_intelligence": "not valid json",
    })
    result = CreativeAnalysisResult.model_validate(payload)
    assert result.summary == "A valid creative assessment."
    assert result.conversion_intelligence is None


def test_conversion_normalization_sanitizes_optional_hypotheses_and_offer_fields():
    from app.services.analyzers import GeminiCreativeAnalyzer

    analyzer = object.__new__(GeminiCreativeAnalyzer)
    creative_dimensions = {
        key: {"score": 3, "rationale": "A test rationale.", "evidence": []}
        for key in (
            "hook_strength", "value_proposition_clarity", "audience_relevance",
            "emotional_appeal", "offer_clarity", "cta_strength",
            "visual_execution", "differentiation",
        )
    }
    conversion_dimensions = {
        key: {"score": 3, "rationale": "A test rationale.", "evidence": []}
        for key in (
            "pain_point_recognition", "problem_agitation", "solution_problem_fit",
            "offer_desirability", "trust_and_proof", "objection_removal",
            "action_motivation", "cta_conversion_clarity",
        )
    }
    payload = analyzer._normalize_payload({
        "summary": "A sample assessment.",
        "dimensions": creative_dimensions,
        "conversion_intelligence": {
            "summary": "  Persuasion assessment.  ",
            "dimensions": conversion_dimensions,
            "customer_resistance": [
                {
                    "objection": "  I do not trust the offer.  ",
                    "rationale": "The ad does not clarify the renewal price.",
                    "evidence": [{"claim": "No renewal term supplied", "source": "ad_copy"}],
                    "confidence": "invalid-value",
                },
                {"objection": "Missing rationale"},
            ],
            "offer_intelligence": {
                "stated_price": " ₹1 ",
                "stated_commitment": 123,
                "unresolved_terms": ["  Renewal amount  ", None, 12],
                "evidence": [],
            },
            "improvement_priorities": [" Make renewal terms clear ", None],
            "limitations": "No campaign data supplied.",
            "confidence": "unknown",
            "score": 99,
            "score_coverage": 8,
        },
    })
    result = CreativeAnalysisResult.model_validate(payload)
    conversion = result.conversion_intelligence
    assert conversion is not None
    assert conversion.summary == "Persuasion assessment."
    assert len(conversion.customer_resistance) == 1
    assert conversion.customer_resistance[0].confidence == "low"
    assert conversion.offer_intelligence is not None
    assert conversion.offer_intelligence.stated_price == "₹1"
    assert conversion.offer_intelligence.stated_commitment is None
    assert conversion.offer_intelligence.unresolved_terms == ["Renewal amount"]
    assert conversion.improvement_priorities == ["Make renewal terms clear"]
    assert conversion.limitations == ["No campaign data supplied."]
    assert conversion.confidence == "low"
    assert conversion.score is None
    assert conversion.score_coverage == 0


def test_ai_response_metadata_keeps_missing_usage_unknown():
    from types import SimpleNamespace
    from app.services.analyzers import GeminiCreativeAnalyzer

    analyzer = object.__new__(GeminiCreativeAnalyzer)
    analyzer.model_version = None
    analyzer.usage = {"input_tokens": None, "output_tokens": None, "total_tokens": None}
    analyzer._record_response_metadata(SimpleNamespace(model_version="gemini-version-x", usage_metadata=None))

    assert analyzer.model_version == "gemini-version-x"
    assert analyzer.usage == {"input_tokens": None, "output_tokens": None, "total_tokens": None}


def test_ai_response_metadata_extracts_actual_token_counts():
    from types import SimpleNamespace
    from app.services.analyzers import GeminiCreativeAnalyzer

    analyzer = object.__new__(GeminiCreativeAnalyzer)
    analyzer.model_version = None
    analyzer.usage = {"input_tokens": None, "output_tokens": None, "total_tokens": None}
    response = SimpleNamespace(
        model_version="gemini-version-y",
        usage_metadata=SimpleNamespace(
            prompt_token_count=120,
            candidates_token_count=45,
            total_token_count=165,
        ),
    )
    analyzer._record_response_metadata(response)

    assert analyzer.model_version == "gemini-version-y"
    assert analyzer.usage == {"input_tokens": 120, "output_tokens": 45, "total_tokens": 165}


def test_ai_response_metadata_accumulates_successful_retry_usage():
    from types import SimpleNamespace
    from app.services.analyzers import GeminiCreativeAnalyzer

    analyzer = object.__new__(GeminiCreativeAnalyzer)
    analyzer.model_version = None
    analyzer.usage = {"input_tokens": None, "output_tokens": None, "total_tokens": None}
    analyzer._record_response_metadata(SimpleNamespace(
        model_version="model-v1",
        usage_metadata=SimpleNamespace(prompt_token_count=100, candidates_token_count=40, total_token_count=140),
    ))
    analyzer._record_response_metadata(SimpleNamespace(
        model_version="model-v1",
        usage_metadata=SimpleNamespace(prompt_token_count=120, candidates_token_count=30, total_token_count=150),
    ))
    assert analyzer.usage == {"input_tokens": 220, "output_tokens": 70, "total_tokens": 290}
