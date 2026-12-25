"""Scores model replies against test criteria. Pure functions: no network, no files."""

import json
import re

# A bullet line starts with -, * or •, or a number followed by . or ) as in "1." or "2)",
# and then a space. So "10 reasons" and "**Bold**" are not bullets.
BULLET_PATTERN = re.compile(r"^([-*•]|\d+[.)])\s")


def score_response(response_text, criteria):
    scores = {}

    if "max_words" in criteria:
        word_count = len(response_text.split())
        scores["word_count"] = word_count
        scores["length_compliant"] = word_count <= criteria["max_words"]

    if "required_keywords" in criteria:
        found = [
            kw
            for kw in criteria["required_keywords"]
            if kw.lower() in response_text.lower()
        ]
        scores["keywords_found"] = found
        scores["keyword_coverage"] = (
            len(found) / len(criteria["required_keywords"])
            if criteria["required_keywords"]
            else 1.0
        )

    if "forbidden_phrases" in criteria:
        violations = [
            fp
            for fp in criteria["forbidden_phrases"]
            if fp.lower() in response_text.lower()
        ]
        scores["forbidden_violations"] = violations
        scores["no_violations"] = len(violations) == 0

    if "expected_format" in criteria:
        fmt = criteria["expected_format"]
        if fmt == "json":
            try:
                json.loads(response_text)
                scores["format_valid"] = True
            except (json.JSONDecodeError, TypeError):
                scores["format_valid"] = False
        elif fmt == "bullet_points":
            lines = [line.strip() for line in response_text.split("\n") if line.strip()]
            bullet_lines = [line for line in lines if BULLET_PATTERN.match(line)]
            scores["format_valid"] = len(bullet_lines) >= len(lines) * 0.5
        elif fmt == "numbered_list":
            numbered = re.findall(r"^\d+\.", response_text, re.MULTILINE)
            scores["format_valid"] = len(numbered) >= 2
        else:
            scores["format_valid"] = True

    total = 0
    count = 0
    for key, value in scores.items():
        if isinstance(value, bool):
            total += 1.0 if value else 0.0
            count += 1
        elif isinstance(value, float) and 0 <= value <= 1:
            total += value
            count += 1

    scores["composite_score"] = round(total / count, 3) if count > 0 else 0.0
    return scores


def compare_models(test_results, criteria):
    comparison = {}
    for model_name, result in test_results.items():
        if "error" in result:
            continue
        scores = score_response(result["text"], criteria)
        comparison[model_name] = {
            "scores": scores,
            "tokens": result["input_tokens"] + result["output_tokens"],
            "latency_ms": result["latency_ms"],
        }

    ranked = sorted(
        comparison.items(),
        key=lambda x: x[1]["scores"]["composite_score"],
        reverse=True,
    )
    return comparison, ranked


def pass_rates(score_list):
    """For each check, the share of runs that passed it (1.0 = every run)."""
    rates = {}
    if not score_list:
        return rates
    for check, first in score_list[0].items():
        if check != "composite_score" and isinstance(first, (bool, float)):
            passes = sum(1 for s in score_list if s[check] == 1)
            rates[check] = passes / len(score_list)
    return rates
