"""baseline-policy-4 fold mechanics on synthetic arrays; no archive, dev or test data."""
import numpy as np
from pathlib import Path

import pytest

from learnloop.models import improvement_v4 as v4


def test_all_candidates_return_continuous_predictions_that_round_to_bands():
    rng = np.random.default_rng(0)
    texts = [f'claim {i % 4} data {i}' for i in range(60)]
    emb, y = rng.normal(size=(60, 8)), np.array([1 + i % 4 for i in range(60)], dtype=float)
    out = v4.fold_predictions(texts[:50], emb[:50], y[:50], texts[50:], emb[50:])
    assert set(out) == set(v4.CANDIDATES)
    for values in out.values():
        bands = v4._band(values)
        assert len(bands) == 10 and bands.min() >= 1 and bands.max() <= 4
    assert np.allclose(out['e4_mean1'], (out['r0_v2_recipe'] + out['e1_emb_ridge1']) / 2)


def test_protocol_hash_is_enforced(tmp_path):
    changed = tmp_path / 'p.md'; changed.write_text('edited protocol')
    with pytest.raises(ValueError, match='hashed before any embedding'):
        v4.run(tmp_path, tmp_path, tmp_path, changed, tmp_path, tmp_path / 'r')
