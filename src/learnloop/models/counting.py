"""Count-preserving criterion models; no targets/identifiers at inference."""
from dataclasses import dataclass
import re

import numpy as np
from scipy.sparse import csr_matrix, hstack
from sklearn.dummy import DummyClassifier
from sklearn.ensemble import ExtraTreesRegressor, HistGradientBoostingClassifier, HistGradientBoostingRegressor
from sklearn.feature_extraction.text import CountVectorizer
from sklearn.feature_selection import f_regression
from sklearn.linear_model import Ridge

from learnloop.models.baseline import LocalBaseline
from learnloop.models.structural import structural_features
from learnloop.domain.inputs import GradingInput
from learnloop.domain.grading import grade_band_from_scores
from learnloop.models.baseline import LocalPrediction

SEED = 1729
CANDIDATES = ('word_count_ridge', 'word_char_count_ridge', 'selected_count_hgb',
              'selected_count_classifier', 'selected_count_extra', 'cue_only_hgb')
# Fixed after inspecting TRAIN examples and rubric descriptors, before fitting/CV.
# These are counts, never hand-assigned grades or post-hoc citation evidence.
CUES = (
    r'\bbecause\b', r'\btherefore\b', r'\bthis is because\b', r'\bi should note\b',
    r'\bit is important to note\b', r'\bfor example\b', r'\bfor instance\b',
    r'\bthe case file shows\b', r'\bin my experience\b',
    r'\bi argue\b', r'\bi will defend\b', r'\bcentral argument\b', r'\bmy recommendation\b',
    r'\bit will be argued\b', r'\bi think\b', r'\bi am convinced\b',
    r'\bof course\b', r'\bhowever\b', r'\bwhile some\b', r'\bmay argue\b',
    r'\bobjection\b', r'\bthat is fair\b', r'\byet\b', r'\bon the other hand\b',
    r'\bobvious\b', r'\beveryone knows\b', r'\bi am sure\b',
    r'\bwill not go into\b', r'\bno one would disagree\b',
    r'\bto sum up\b', r'\bin conclusion\b', r'\bto repeat\b', r'\boverall\b',
    r'\bto begin with\b', r'\bfurthermore\b', r'\bmoreover\b',
    r'\bmy (?:first|second|third|last) point\b', r'\bon both sides\b',
    r'\bthanks for reading\b', r'\bbut that is another topic\b',
    r'\bthe case reminded me\b', r'\bi changed my mind\b', r'\bafter a long shift\b',
)


def cue_features(text):
    lower = text.lower()
    sentences = [x for x in re.split(r'(?<=[.!?])\s+', text) if x.strip()]
    words = re.findall(r'\b\w+\b', text)
    extra = [len(re.findall(pattern, lower)) for pattern in CUES]
    extra += [sum(bool(re.search(r'\d', s)) for s in sentences),
              sum(bool(re.search(r'\b(?:because|therefore|since)\b', s.lower())) for s in sentences),
              sum(w.isupper() for w in words), sum(w[0].isupper() for w in words),
              sum(c.isupper() for c in text) / max(1, len(text)),
              len(re.findall(r'\b\d+(?:[.,]\d+)?%?', text))]
    return structural_features(text) + extra


@dataclass
class CountFeatures:
    kind: str
    blocks: object = None

    def fit_transform(self, texts, labels):
        self.blocks = []
        base = csr_matrix(np.asarray([cue_features(t) for t in texts], dtype=float))
        if self.kind == 'cue_only_hgb':
            return base.toarray()
        analyzers = [('word', (1, 3))]
        if self.kind != 'word_count_ridge':
            analyzers.append(('char_wb', (3, 5)))
        result = [base]
        for analyzer, grams in analyzers:
            vectorizer = CountVectorizer(analyzer=analyzer, ngram_range=grams,
                                         min_df=2, max_features=20000, dtype=np.float64)
            try:
                matrix = vectorizer.fit_transform(texts)
            except ValueError as exc:
                if 'empty vocabulary' not in str(exc) and 'After pruning' not in str(exc):
                    raise
                continue  # Explicit structural-only fallback for tiny/unique vocabularies.
            indices = None
            if self.kind.startswith('selected_'):
                scores, _ = f_regression(matrix, np.asarray(labels, dtype=float), force_finite=True)
                # Stable feature-index tie break; selection fit only on this fold's labels.
                indices = np.argsort(-scores, kind='stable')[:128]
                matrix = matrix[:, indices]
            self.blocks.append((vectorizer, indices))
            result.append(matrix)
        joined = hstack(result).tocsr()
        return joined if self.kind.endswith('ridge') else joined.toarray()

    def transform(self, texts):
        result = [csr_matrix(np.asarray([cue_features(t) for t in texts], dtype=float))]
        for vectorizer, indices in self.blocks:
            matrix = vectorizer.transform(texts)
            result.append(matrix if indices is None else matrix[:, indices])
        joined = hstack(result).tocsr()
        return joined if self.kind.endswith('ridge') else joined.toarray()


@dataclass
class CountHead:
    features: CountFeatures
    estimator: object

    def predict(self, texts):
        values = self.estimator.predict(self.features.transform(texts))
        return np.clip(np.rint(values), 1, 4).astype(int)


def fit_count_baseline(rows, candidate):
    if candidate not in CANDIDATES:
        raise ValueError('Unregistered count-model candidate')
    models, support = {}, {}
    for criterion in sorted({c for _, t in rows for c in t.rubric_scores}):
        applicable = [(v.text, t.rubric_scores[criterion]) for v, t in rows if criterion in t.rubric_scores]
        texts, labels = zip(*applicable)
        features = CountFeatures(candidate)
        matrix = features.fit_transform(texts, labels)
        classes = sorted(set(labels))
        if len(classes) == 1:
            estimator = DummyClassifier(strategy='most_frequent')
        elif candidate.endswith('ridge'):
            estimator = Ridge(alpha=10.0, solver='lsqr', tol=1e-6)
        elif candidate == 'selected_count_extra':
            estimator = ExtraTreesRegressor(n_estimators=300, max_depth=14,
                min_samples_leaf=2, max_features=.8, random_state=SEED, n_jobs=1)
        else:
            cls = HistGradientBoostingClassifier if candidate.endswith('classifier') else HistGradientBoostingRegressor
            estimator = cls(max_iter=200, learning_rate=.05, max_leaf_nodes=9,
                min_samples_leaf=8, l2_regularization=2, early_stopping=False, random_state=SEED)
        estimator.fit(matrix, labels)
        models[criterion] = CountHead(features, estimator)
        support[criterion] = {'n': len(labels), 'classes': classes,
                              'constant_fallback': len(classes) == 1, 'unsupported_reason': None}
    return LocalBaseline(models, support, 'count-v6-' + candidate, feature_schema='text_counts_and_cues_v6')


def predict_many(model, values):
    if any(not isinstance(value, GradingInput) for value in values):
        raise TypeError('Expected validated model inputs')
    if not values:
        return []
    outputs = {c: head.predict([v.text for v in values]) for c, head in model.models.items()}
    predictions = []
    for i, value in enumerate(values):
        required = [c.criterion for c in value.rubric]
        missing = [c for c in required if c not in outputs]
        scores = {c: int(outputs[c][i]) for c in required if c in outputs}
        predictions.append(LocalPrediction(status='unsupported_criterion' if missing else 'ok',
            scores=scores, grade_band=None if missing else grade_band_from_scores(scores),
            unsupported_criteria=missing))
    return predictions
