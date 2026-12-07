import json
import subprocess
import sys

from fastapi.testclient import TestClient
import pytest

from learnloop.api import create_app
from learnloop.domain.grading import grade_band_from_scores


def test_health_is_liveness_not_product_readiness(tmp_path) -> None:
    with TestClient(create_app(db_path=tmp_path / 'reviews.sqlite3', model_id='missing-fixture-model')) as client:
        response = client.get("/health")
        assert response.status_code == 200
        body = response.json()
        assert body["readiness"]["local_ml_model_error"] in {"KeyError", "FileNotFoundError"}
        body["readiness"].pop("local_ml_model_error")
        assert body == {
            "status": "ok", "version": "0.1.0", "stage": "grading_api", "application_ready": False,
            "model_ready": False, "manual_review_ready": True,
            "readiness": {"storage": True, "local_ml_model": False,
                          "teacher_cabinet": True, "director_view": True,
                          "llm_provider": "not_checked_by_health", "final_evaluation": False},
        }
        assert client.get("/").status_code == 200  # Cabinet remains usable for manual review.


def test_installed_cli_works_outside_repository(tmp_path) -> None:
    result = subprocess.run(
        [sys.executable, "-m", "learnloop", "doctor", "--json"],
        cwd=tmp_path, capture_output=True, text=True, check=False,
    )
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["status"] == "ok"
    assert report["application_ready"] is False


def test_evaluate_refuses_test_and_writes_nothing(tmp_path) -> None:
    result = subprocess.run(
        [sys.executable, "-m", "learnloop", "evaluate", "--campaign", "x", "--dataset", "test", "--modes", "local_ml"],
        cwd=tmp_path, capture_output=True, text=True, check=False,
    )
    assert result.returncode == 2
    assert "test set is closed" in result.stderr
    assert not list(tmp_path.iterdir())


@pytest.mark.parametrize("values, expected", [
    ([1, 1, 2, 2], "Not yet"),
    ([1, 2, 2, 2], "Pass"),       # exactly 1.75
    ([2, 2, 2, 3], "Pass"),
    ([2, 2, 3, 3], "Merit"),     # exactly 2.5
    ([3, 3, 3, 4, 3], "Merit"),
    ([3, 3, 3, 4, 4], "Distinction"),  # exactly 3.4
    ([4, 4, 4], "Distinction"),
])
def test_source_grade_band_boundaries(values, expected) -> None:
    assert grade_band_from_scores({f"criterion_{i}": v for i, v in enumerate(values)}) == expected


@pytest.mark.parametrize("scores", [{}, {"a": True}, {"a": 0}, {"a": 5}, {"a": 2.5}, {"a": "2"}, {"": 2}])
def test_invalid_scores_are_rejected(scores) -> None:
    with pytest.raises(ValueError):
        grade_band_from_scores(scores)
