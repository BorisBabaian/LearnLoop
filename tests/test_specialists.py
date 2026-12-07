import pytest
from test_counting import rows
from learnloop.models.counting import fit_count_baseline
from learnloop.models.specialists import select_heads, combine_heads


def metric(matches, mae, n=10):
    return {'matches': matches, 'opportunities': n, 'mae_valid': mae}


def test_head_selection_uses_criterion_accuracy_then_mae_then_fixed_order():
    a = {'criteria': {'evidence': metric(7, .4), 'position': metric(8, .4)}}
    b = {'criteria': {'evidence': metric(8, .6), 'position': metric(8, .3)}}
    c = {'criteria': {'evidence': metric(8, .6), 'position': metric(8, .3)}}
    assert select_heads({'first': a, 'second': b, 'third': c}) == {'evidence': 'second', 'position': 'second'}


def test_incomparable_cv_denominators_are_rejected():
    with pytest.raises(ValueError, match='denominators'):
        select_heads({'a': {'criteria': {'evidence': metric(8, .2)}},
                      'b': {'criteria': {'evidence': metric(8, .2, n=11)}}})


def test_combination_reuses_trained_heads_not_reference_answers():
    data = rows()
    source = fit_count_baseline(data, 'word_count_ridge')
    choices = {c: 'trained' for c in source.models}
    combined = combine_heads({'trained': source}, choices)
    value = data[0][0].model_copy(update={'text': 'A completely new independently authored answer.'})
    assert combined.predict(value) == source.predict(value)
    for criterion in choices:
        assert combined.models[criterion] is source.models[criterion]
    source.models.pop(next(iter(choices)))
    with pytest.raises(ValueError, match='no trained head'):
        combine_heads({'trained': source}, choices)
