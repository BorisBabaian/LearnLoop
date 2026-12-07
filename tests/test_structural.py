import pytest
from test_contracts import request
from learnloop.models.structural import fit_structural,structural_features
from learnloop.domain.inputs import GradingTarget


@pytest.mark.parametrize('candidate',['structure_trees','svd_structure_trees','svd_structure_ordinal'])
def test_structural_model_constant_fallback_new_text_and_no_target_lookup(candidate):
 value=request().to_model_input()
 rows=[(value.model_copy(update={'text':f'Проверочный текст {i}. Например, две группы и контроль результата.' + ' Подробное сравнение.'*(i+1)}),
   GradingTarget(submission_id=f'fixture-{i}',rubric_scores={c.criterion:2 for c in value.rubric},grade_band='Pass')) for i in range(8)]
 model=fit_structural(rows,candidate)
 prediction=model.predict(value.model_copy(update={'text':'Совсем новая работа, другой довод.'}))
 assert prediction.grade_band=='Pass' and set(prediction.scores.values())=={2}
 assert prediction.evidence==[] and prediction.evidence_status=='unavailable_in_local_ml'
 assert all(s['single_class_fallback'] for s in model.support.values())
 model.models.pop(value.rubric[0].criterion)
 partial=model.predict(value)
 assert partial.grade_band is None and partial.status=='unsupported_criterion'
 assert value.rubric[0].criterion in partial.unsupported_criteria
 with pytest.raises(TypeError):model.predict({'submission_id':'fixture-1','rubric_scores':{'position':4}})


def test_structural_features_finite_for_empty_and_unicode():
 import math
 for text in ['', '😀 «Пример»: 42%\n\nОднако, проверим гипотезу.']:
  assert all(math.isfinite(x) for x in structural_features(text))
