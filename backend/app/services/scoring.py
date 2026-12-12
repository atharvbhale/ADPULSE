from typing import Any

# These are assessment weights, not measured campaign performance.
WEIGHTS = {
    "hook_strength": 20,
    "value_proposition_clarity": 15,
    "audience_relevance": 15,
    "emotional_appeal": 10,
    "offer_clarity": 10,
    "cta_strength": 10,
    "visual_execution": 10,
    "differentiation": 10,
}


def calculate_score(dimensions: dict[str, Any]) -> int | None:
    available = [(WEIGHTS[k], v.get("score")) for k, v in dimensions.items()
                 if k in WEIGHTS and isinstance(v, dict)
                 and isinstance(v.get("score"), int) and 0 <= v["score"] <= 5]
    if len(available) < 4:
        return None
    weight_total = sum(weight for weight, _ in available)
    normalized = sum(weight * score for weight, score in available) / weight_total
    return round(normalized / 5 * 100)


# Persuasion dimensions are a structured creative heuristic, not a conversion forecast.
CONVERSION_WEIGHTS = {
    "pain_point_recognition": 20,
    "problem_agitation": 15,
    "solution_problem_fit": 15,
    "offer_desirability": 15,
    "trust_and_proof": 10,
    "objection_removal": 10,
    "action_motivation": 10,
    "cta_conversion_clarity": 5,
}


def calculate_conversion_score(dimensions: dict[str, Any]) -> tuple[int | None, int]:
    """Return a weighted 0-100 persuasion heuristic and the number of scored dimensions.

    A score is withheld unless at least six of eight dimensions are assessable.
    Available weights are normalized so missing evidence is not silently scored as zero.
    """
    available = [
        (weight, value.get("score"))
        for key, weight in CONVERSION_WEIGHTS.items()
        if isinstance((value := dimensions.get(key)), dict)
        and isinstance(value.get("score"), int)
        and not isinstance(value.get("score"), bool)
        and 0 <= value["score"] <= 5
    ]
    coverage = len(available)
    if coverage < 6:
        return None, coverage
    weight_total = sum(weight for weight, _ in available)
    weighted_average = sum(weight * score for weight, score in available) / weight_total
    return round(weighted_average / 5 * 100), coverage
