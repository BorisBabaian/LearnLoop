"""Shared score accounting; missing predictions remain in all-work denominators."""
from collections import Counter


def score_predictions(rows, predictions):
    if len(rows) != len(predictions):
        raise ValueError("Every submission must have a result")
    n, valid, correct = len(rows), 0, 0
    criteria, failures = {}, Counter()
    for (_, target), prediction in zip(rows, predictions, strict=True):
        if prediction.status == "ok":
            valid += 1
            correct += prediction.grade_band == target.grade_band
        else:
            failures[prediction.status] += 1
        for criterion, truth in target.rubric_scores.items():
            item = criteria.setdefault(criterion, {"opportunities": 0, "valid_pairs": 0, "matches": 0, "absolute_error_sum": 0})
            item["opportunities"] += 1
            if criterion in prediction.scores:
                score = prediction.scores[criterion]
                item["valid_pairs"] += 1
                item["matches"] += score == truth
                item["absolute_error_sum"] += abs(score - truth)
    for item in criteria.values():
        item["accuracy_all"] = item["matches"] / item["opportunities"]
        item["coverage"] = item["valid_pairs"] / item["opportunities"]
        item["mae_valid"] = item["absolute_error_sum"] / item["valid_pairs"] if item["valid_pairs"] else None
    opportunities = sum(x["opportunities"] for x in criteria.values())
    return {"works": n, "valid_works": valid, "band_matches": correct,
            "band_accuracy_all": correct / n if n else None,
            "band_accuracy_valid": correct / valid if valid else None,
            "coverage": valid / n if n else None, "failure_reasons": dict(failures),
            "criterion_accuracy_all": sum(x["matches"] for x in criteria.values()) / opportunities if opportunities else None,
            "criterion_opportunities": opportunities, "criteria": dict(sorted(criteria.items()))}
