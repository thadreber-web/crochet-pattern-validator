import json
from copy import deepcopy
from pathlib import Path

import pytest

from crochet_validator import validate_pattern

SAMPLE_PATTERN_PATH = Path(__file__).resolve().parents[1] / "examples" / "cat_head.json"


@pytest.fixture(scope="module")
def sample_pattern() -> dict:
    return json.loads(SAMPLE_PATTERN_PATH.read_text(encoding="utf-8"))


def test_validate_pattern_success(sample_pattern):
    result = validate_pattern(sample_pattern)
    assert result["ok"] is True
    assert result["errors"] == []
    warnings = result["warnings"]
    assert isinstance(warnings, list)
    for warning in warnings:
        assert isinstance(warning, str)
    issues = result["issues"]
    assert isinstance(issues, list)
    for issue in issues:
        assert "code" in issue
        assert "message" in issue
        assert isinstance(issue["code"], str)
        assert isinstance(issue["message"], str)
    assert isinstance(result["topology"], dict)
    assert len(result["topology"].get("nodes", [])) > 0


def test_validate_pattern_schema_version_error(sample_pattern):
    pattern = deepcopy(sample_pattern)
    pattern["schema_version"] = "unknown-0.1"

    result = validate_pattern(pattern)
    assert result["ok"] is False
    assert any(issue["code"] == "schema.version" for issue in result["issues"])
    assert result["topology"] is None


def test_validate_pattern_round_mismatch(sample_pattern):
    pattern = deepcopy(sample_pattern)
    pattern["parts"][0]["rounds"][0]["stitch_total"] = 999

    result = validate_pattern(pattern)
    assert result["ok"] is False
    assert any(issue["code"] == "round.stitch_total_mismatch" for issue in result["issues"])
    assert any("stitch_total" in error for error in result["errors"])
