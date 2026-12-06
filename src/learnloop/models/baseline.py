"""Per-criterion TF-IDF classifiers operating on GradingInput, never an ID."""
from dataclasses import dataclass
from typing import Literal
import warnings

from pydantic import Field, model_validator
from sklearn.dummy import DummyClassifier
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression, Ridge
from sklearn.pipeline import FeatureUnion, Pipeline
import numpy as np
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


class RoundedRegressor:
    """Ordinal regression head: predictions are rounded and clipped to strict bands 1-4."""

    def __init__(self, pipeline):
        self.pipeline = pipeline

    def fit(self, texts, labels):
        self.pipeline.fit(texts, [float(y) for y in labels])
        return self

    def predict(self, texts):
        return np.clip(np.rint(self.pipeline.predict(texts)), 1, 4).astype(int)


def v2_estimator(name: str, config: dict):
    """baseline-policy-2 candidates: '<features>-<learner>-<data>'; data handled by the caller."""
    features, learner, _ = name.split('-')
    def tfidf(analyzer, low, high):
        return TfidfVectorizer(analyzer=analyzer, ngram_range=(low, high), max_features=config['max_features'],
                               min_df=config['min_df'], sublinear_tf=True)
    if features == 'word12':
        vectorizer = tfidf('word', 1, 2)
    elif features == 'word12_char35':
        vectorizer = FeatureUnion([('word', tfidf('word', 1, 2)), ('char', tfidf('char', 3, 5))])
    else:
        raise ValueError('Unknown v2 feature set')
    if learner == 'logreg':
        return Pipeline([('tfidf', vectorizer), ('classifier', LogisticRegression(
            C=config['logreg_C'], solver='lbfgs', max_iter=config['max_iter'], tol=config['tol'], random_state=config['seed']))])
    if learner == 'ridge':
        return RoundedRegressor(Pipeline([('tfidf', vectorizer), ('regressor', Ridge(alpha=config['ridge_alpha']))]))
    raise ValueError('Unknown v2 learner')


def fit_baseline(rows, config, candidate=None):
    criteria = sorted({c for _, target in rows for c in target.rubric_scores})
    models, support = {}, {}
    with threadpool_limits(limits=1):
        for criterion in criteria:
            applicable = [(value, target.rubric_scores[criterion]) for value, target in rows if criterion in target.rubric_scores]
            texts, labels = zip(*[(v.text, y) for v, y in applicable])
            classes = sorted(set(labels))
            info = {"examples": len(labels), "classes": classes, "class_counts": {str(c): labels.count(c) for c in classes}, "fallback": None, "warnings": []}
            if isinstance(candidate, str) and len(classes) > 1:
                model = v2_estimator(candidate, config)  # baseline-policy-2; v1 dict candidates unchanged below.
                info["estimator"] = type(model).__name__ + ":" + candidate
            elif candidate is None or len(classes) == 1:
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
    name = "dummy_most_frequent" if candidate is None else candidate if isinstance(candidate, str) else candidate["name"]
    return LocalBaseline(models, support, name)


class OrdinalTextModel:
    """baseline-policy-3 head: shared TF-IDF union, Ridge (optionally averaged with the
    LogisticRegression expected score), rounded and clipped to strict bands 1-4."""

    def __init__(self, candidate: dict, config: dict):
        def tfidf(analyzer, low, high):
            return TfidfVectorizer(analyzer=analyzer, ngram_range=(low, high), max_features=candidate['max_features'],
                                   min_df=config['min_df'], sublinear_tf=True)
        self.vectorizer = FeatureUnion([('word', tfidf('word', *candidate['word'])), ('char', tfidf('char', *candidate['char']))])
        self.ridge = Ridge(alpha=candidate['alpha'])
        self.logreg = (LogisticRegression(C=config['logreg_C'], solver='lbfgs', max_iter=config['max_iter'], tol=config['tol'],
                                          random_state=config['seed']) if candidate['head'] == 'ridge_logreg_mean' else None)
        self.name = candidate['name']

    def fit(self, texts, labels, sample_weight=None):
        features = self.vectorizer.fit_transform(texts)
        self.ridge.fit(features, [float(y) for y in labels], sample_weight=sample_weight)
        if self.logreg is not None:
            self.logreg.fit(features, list(labels), sample_weight=sample_weight)
        return self

    def predict(self, texts):
        features = self.vectorizer.transform(texts)
        value = self.ridge.predict(features)
        if self.logreg is not None:
            value = (value + self.logreg.predict_proba(features) @ self.logreg.classes_.astype(float)) / 2
        return np.clip(np.rint(value), 1, 4).astype(int)


def fit_weighted(rows, config, candidate: dict):
    """rows: (GradingInput, GradingTarget, weight). Same LocalBaseline contract as v1/v2."""
    criteria = sorted({c for _, target, _ in rows for c in target.rubric_scores})
    models, support = {}, {}
    with threadpool_limits(limits=1):
        for criterion in criteria:
            applicable = [(v.text, t.rubric_scores[criterion], w) for v, t, w in rows if criterion in t.rubric_scores]
            texts, labels, weights = zip(*applicable)
            classes = sorted(set(labels))
            info = {"examples": len(labels), "classes": classes, "class_counts": {str(c): labels.count(c) for c in classes},
                    "weighted_examples": float(sum(weights)), "fallback": None, "warnings": []}
            if len(classes) == 1:
                model = DummyClassifier(strategy="most_frequent").fit(list(texts), list(labels))
                info.update(fallback="single_class", estimator="DummyClassifier.most_frequent")
            else:
                with warnings.catch_warnings(record=True) as caught:
                    warnings.simplefilter("always")
                    model = OrdinalTextModel(candidate, config).fit(list(texts), list(labels), sample_weight=list(weights))
                info.update(estimator="OrdinalTextModel:" + candidate["name"],
                            warnings=[f"{type(w.message).__name__}: {w.message}" for w in caught])
            models[criterion], support[criterion] = model, info
    return LocalBaseline(models, support, candidate["name"])
