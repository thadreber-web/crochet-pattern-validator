import pytest
from pydantic import ValidationError

from crochet_validator import Pattern


def _make_pattern_data(**overrides):
    data = {
        "schema_version": "amig-1.0",
        "meta": {
            "name": "Test",
            "skill": "beginner",
            "terminology": "US",
            "units": "in",
            "gauge": {"per_10cm": 10},
            "hook_mm": 4.0,
            "yarn_weight": "Worsted",
        },
        "construction": {"worked_in": "spiral"},
        "parts": [
            {
                "id": "head",
                "name": "Head",
                "start_total": 6,
                "rounds": [{"n": 1, "ops": "(sc) x 6", "stitch_total": 6}],
            },
            {
                "id": "body",
                "name": "Body",
                "start_total": 6,
                "rounds": [{"n": 1, "ops": "(sc) x 6", "stitch_total": 6}],
            },
        ],
        "assembly": [
            {"action": "sew", "part_id": "head", "target": "body", "note": "Sew head to body"},
        ],
    }
    data.update(overrides)
    return data


class TestDuplicatePartIds:
    def test_unique_ids_pass(self):
        Pattern(**_make_pattern_data())

    def test_duplicate_ids_rejected(self):
        data = _make_pattern_data(
            parts=[
                {
                    "id": "head",
                    "name": "Head",
                    "start_total": 6,
                    "rounds": [{"n": 1, "ops": "(sc) x 6", "stitch_total": 6}],
                },
                {
                    "id": "head",
                    "name": "Head Copy",
                    "start_total": 6,
                    "rounds": [{"n": 1, "ops": "(sc) x 6", "stitch_total": 6}],
                },
            ]
        )
        with pytest.raises((ValidationError, ValueError), match="[Dd]uplicate"):
            Pattern(**data)

    def test_three_parts_one_duplicate(self):
        data = _make_pattern_data(
            parts=[
                {
                    "id": "head",
                    "name": "Head",
                    "start_total": 6,
                    "rounds": [{"n": 1, "ops": "(sc) x 6", "stitch_total": 6}],
                },
                {
                    "id": "body",
                    "name": "Body",
                    "start_total": 6,
                    "rounds": [{"n": 1, "ops": "(sc) x 6", "stitch_total": 6}],
                },
                {
                    "id": "head",
                    "name": "Head Again",
                    "start_total": 6,
                    "rounds": [{"n": 1, "ops": "(sc) x 6", "stitch_total": 6}],
                },
            ]
        )
        with pytest.raises((ValidationError, ValueError), match="[Dd]uplicate"):
            Pattern(**data)


class TestAssemblyPartReferences:
    def test_valid_references_pass(self):
        Pattern(**_make_pattern_data())

    def test_invalid_part_reference_rejected(self):
        data = _make_pattern_data(
            assembly=[
                {"action": "sew", "part_id": "nonexistent", "target": "body", "note": "Sew ghost part"},
            ]
        )
        with pytest.raises((ValidationError, ValueError), match="[Uu]nknown part"):
            Pattern(**data)

    def test_empty_assembly_passes(self):
        Pattern(**_make_pattern_data(assembly=[]))

    def test_multiple_valid_references(self):
        data = _make_pattern_data(
            assembly=[
                {"action": "sew", "part_id": "head", "target": "body", "note": "Sew head"},
                {"action": "sew", "part_id": "body", "target": "head", "note": "Sew body"},
            ]
        )
        Pattern(**data)


class TestCircularReferences:
    def test_sew_part_to_itself_rejected(self):
        data = _make_pattern_data(
            assembly=[
                {"action": "sew", "part_id": "head", "target": "head", "note": "Sew head to head"},
            ]
        )
        with pytest.raises((ValidationError, ValueError), match="[Cc]ircular"):
            Pattern(**data)

    def test_attach_part_to_itself_rejected(self):
        data = _make_pattern_data(
            assembly=[
                {"action": "attach", "part_id": "head", "target": "head", "note": "Attach head to head"},
            ]
        )
        with pytest.raises((ValidationError, ValueError), match="[Cc]ircular"):
            Pattern(**data)

    def test_embroider_on_same_part_allowed(self):
        data = _make_pattern_data(
            assembly=[
                {"action": "embroider", "part_id": "head", "target": "head", "note": "Embroider eyes onto head"},
            ]
        )
        Pattern(**data)

    def test_insert_into_same_part_allowed(self):
        data = _make_pattern_data(
            assembly=[
                {"action": "insert", "part_id": "head", "target": "head", "note": "Insert safety eyes into head"},
            ]
        )
        Pattern(**data)

    def test_sew_to_different_part_passes(self):
        data = _make_pattern_data(
            assembly=[
                {"action": "sew", "part_id": "head", "target": "body", "note": "Sew head to body"},
            ]
        )
        Pattern(**data)

    def test_no_false_positive_on_substring(self):
        data = _make_pattern_data(
            parts=[
                {
                    "id": "ear",
                    "name": "Ear",
                    "start_total": 6,
                    "rounds": [{"n": 1, "ops": "(sc) x 6", "stitch_total": 6}],
                },
                {
                    "id": "body",
                    "name": "Body",
                    "start_total": 6,
                    "rounds": [{"n": 1, "ops": "(sc) x 6", "stitch_total": 6}],
                },
            ],
            assembly=[
                {"action": "sew", "part_id": "ear", "target": "near the body", "note": "Sew ear near the body"},
            ],
        )
        Pattern(**data)
