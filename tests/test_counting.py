import numpy as np
import pytest
from test_contracts import request
from learnloop.domain.inputs import GradingTarget
from learnloop.models.counting import CANDIDATES, CountFeatures, fit_count_baseline, predict_many


def rows():
    value = request().to_model_input()
    return [(value.model_copy(update={'text': 'A common sentence because data matters. ' + 'For example, 12% of cases. ' * (i+1)}),
             GradingTarget(submission_id=f'synthetic-{i}', rubric_scores={c.criterion: 2 for c in value.rubric}, grade_band='Pass'))
            for i in range(8)]


def test_counts_preserve_repetition_and_do_not_learn_from_transform():
    features = CountFeatures('word_count_ridge')
    features.fit_transform(['because evidence', 'because evidence', 'because evidence because evidence'], [1, 2, 4])
    vectorizer = features.blocks[0][0]
    vocabulary = dict(vectorizer.vocabulary_)
    counts = vectorizer.transform(['because evidence', 'because evidence because evidence']).toarray()
    assert np.array_equal(counts[1], 2*counts[0])
    features.transform(['unseen_nonce_token'])
    assert vocabulary == vectorizer.vocabulary_ and 'unseen_nonce_token' not in vocabulary


@pytest.mark.parametrize('candidate', CANDIDATES)
def test_count_model_safe_input_batch_equivalence_constant_and_missing(candidate):
    data = rows()
    model = fit_count_baseline(data, candidate)
    value = data[0][0].model_copy(update={'text': 'New independently authored text. 😀 Пример.'})
    one = model.predict(value)
    assert one == predict_many(model, [value])[0]
    assert one.grade_band == 'Pass' and one.evidence == []
    criterion = value.rubric[0].criterion
    model.models.pop(criterion)
    partial = predict_many(model, [value])[0]
    assert partial.grade_band is None and criterion in partial.unsupported_criteria
    with pytest.raises(TypeError):
        predict_many(model, [{'rubric_scores': {criterion: 4}}])


def test_supervised_features_and_counts_are_deterministic_without_targets_at_inference():
    texts = ['common evidence ' * (i+1) + ('because reason' if i > 3 else 'obvious claim') for i in range(8)]
    a, b = CountFeatures('selected_count_hgb'), CountFeatures('selected_count_hgb')
    y = [1, 1, 2, 2, 3, 3, 4, 4]
    assert np.array_equal(a.fit_transform(texts, y), b.fit_transform(texts, y))
    assert np.array_equal(a.transform(['new common evidence']), b.transform(['new common evidence']))


def test_empty_vocabulary_has_explicit_structural_fallback():
    f = CountFeatures('word_count_ridge')
    x = f.fit_transform(['a', 'b', 'c'], [1, 2, 3])
    assert f.blocks == [] and np.isfinite(x.toarray()).all()
