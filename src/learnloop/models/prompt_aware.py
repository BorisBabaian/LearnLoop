"""Experimental rubric-aware criterion model; not a production default."""
from dataclasses import dataclass

from learnloop.domain.grading import grade_band_from_scores
from learnloop.models.baseline import LocalPrediction, v2_estimator


def feature(value, criterion):
    levels = next(c.levels for c in value.rubric if c.criterion == criterion)
    descriptors = " ".join(level.descriptor for level in levels)
    return value.text + " Assignment: " + value.assignment.prompt + " Rubric: " + descriptors


@dataclass
class PromptAwareModel:
    heads: dict

    def predict(self, value):
        scores = {c.criterion: int(self.heads[c.criterion].predict([feature(value, c.criterion)])[0])
                  for c in value.rubric}
        return LocalPrediction(status="ok", scores=scores, grade_band=grade_band_from_scores(scores))


def fit(rows, config):
    heads = {}
    for criterion in sorted({k for _, target in rows for k in target.rubric_scores}):
        selected = [(feature(value, criterion), target.rubric_scores[criterion])
                    for value, target in rows if criterion in target.rubric_scores]
        texts, scores = zip(*selected)
        heads[criterion] = v2_estimator("word12_char35-ridge-an", config).fit(texts, scores)
    return PromptAwareModel(heads)
