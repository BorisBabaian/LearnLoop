"""Per-criterion TF-IDF classifiers operating on GradingInput, never an ID."""
from dataclasses import dataclass
from typing import Literal
import warnings

from pydantic import Field, model_validator
from sklearn.dummy import DummyClassifier
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline
from threadpoolctl import threadpool_limits

from learnloop.domain.grading import GradeBand, grade_band_from_scores
from learnloop.domain.inputs import Band, CriterionName, GradingInput, StrictRecord


class LocalPrediction(StrictRecord):
    mode: Literal["local_ml"] = "local_ml"
    status: Literal["ok", "unsupported_criterion"]
    scores: dict[CriterionName, Band]
    grade_band: GradeBand | None
    unsupported_criteria: list[CriterionName] = Field(default_factory=list)
    manual_review_required: bool = True
    evidence: list = Field(default_factory=list, max_length=0)
    evidence_status: Literal["unavailable_in_local_ml"] = "unavailable_in_local_ml"

    @model_validator(mode="after")
    def consistent(self):
        if self.status == "ok":
            if self.unsupported_criteria or self.grade_band != grade_band_from_scores(self.scores):
                raise ValueError("Incomplete or inconsistent prediction")
        elif not self.unsupported_criteria or self.grade_band is not None:
            raise ValueError("Unsupported criteria require manual review without aggregate")
        if set(self.scores) & set(self.unsupported_criteria) or not self.manual_review_required:
            raise ValueError("Invalid manual-review result")
        return self


@dataclass
class LocalBaseline:
    models: dict
    support: dict
    candidate: str
    feature_schema: str = "submission_text_only_v1"

    def predict(self, value: GradingInput) -> LocalPrediction:
        if not isinstance(value, GradingInput):
            raise TypeError("predict requires validated GradingInput, not an ID or record")
        scores, unsupported = {}, []
        with threadpool_limits(limits=1):
            for criterion in value.rubric:
                model = self.models.get(criterion.criterion)
                if model is None:
                    unsupported.append(criterion.criterion)
                else:
                    scores[criterion.criterion] = int(model.predict([value.text])[0])
        return LocalPrediction(status="unsupported_criterion" if unsupported else "ok", scores=scores,
                               grade_band=None if unsupported else grade_band_from_scores(scores),
                               unsupported_criteria=unsupported)


def fit_baseline(rows, config, candidate=None):
    criteria = sorted({c for _, target in rows for c in target.rubric_scores})
    models, support = {}, {}
    with threadpool_limits(limits=1):
        for criterion in criteria:
            applicable = [(value, target.rubric_scores[criterion]) for value, target in rows if criterion in target.rubric_scores]
            texts, labels = zip(*[(v.text, y) for v, y in applicable])
            classes = sorted(set(labels))
            info = {"examples": len(labels), "classes": classes, "class_counts": {str(c): labels.count(c) for c in classes}, "fallback": None, "warnings": []}
            if candidate is None or len(classes) == 1:
                model = DummyClassifier(strategy="most_frequent")
                info["fallback"] = "single_class" if len(classes) == 1 else None
                info["estimator"] = "DummyClassifier.most_frequent"
            else:
                model = Pipeline([
                    ("tfidf", TfidfVectorizer(analyzer=candidate["analyzer"], ngram_range=(candidate["ngram_min"], candidate["ngram_max"]),
                                            max_features=config["max_features"], min_df=config["min_df"], sublinear_tf=True)),
                    ("classifier", LogisticRegression(C=candidate["C"], solver="lbfgs", max_iter=config["max_iter"],
                                                      tol=config["tol"], random_state=config["seed"]))])
                info["estimator"] = "TfidfVectorizer+LogisticRegression"
            with warnings.catch_warnings(record=True) as caught:
                warnings.simplefilter("always")
                try:
                    model.fit(list(texts), list(labels))
                except ValueError as exc:
                    if "empty vocabulary" not in str(exc):
                        raise
                    info["unsupported_reason"] = "empty_vocabulary"
                    model = None
                info["warnings"] = [f"{type(w.message).__name__}: {w.message}" for w in caught]
            if model is not None:
                models[criterion] = model
            support[criterion] = info
    return LocalBaseline(models, support, "dummy_most_frequent" if candidate is None else candidate["name"])
