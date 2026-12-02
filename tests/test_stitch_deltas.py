from crochet_validator import (
    ALLOWED_STITCHES_BY_LEVEL,
    STITCH_DELTAS,
    compute_expected_total,
    validate_pattern,
)


class TestStitchDeltaCoverage:
    def test_all_allowed_stitches_have_deltas(self):
        all_allowed = set()
        for stitches in ALLOWED_STITCHES_BY_LEVEL.values():
            all_allowed.update(stitches)

        missing = all_allowed - set(STITCH_DELTAS.keys())
        assert missing == set(), f"Stitches allowed but missing from STITCH_DELTAS: {missing}"

    def test_fp_in_deltas(self):
        assert "fp" in STITCH_DELTAS
        assert STITCH_DELTAS["fp"] == 0

    def test_bp_in_deltas(self):
        assert "bp" in STITCH_DELTAS
        assert STITCH_DELTAS["bp"] == 0


class TestFpBpAutoCorrect:
    def test_fp_repeat(self):
        assert compute_expected_total("(fp) x 24", 24) == 24

    def test_bp_repeat(self):
        assert compute_expected_total("(bp) x 24", 24) == 24

    def test_fp_bp_mixed(self):
        assert compute_expected_total("(fp, bp) x 12", 24) == 24

    def test_sc_fp_inc(self):
        assert compute_expected_total("(sc, fp, inc) x 6", 18) == 24


class TestFpBpValidation:
    def _make_advanced_pattern(self, ops, stitch_total, prev_total=24):
        return {
            "schema_version": "amig-1.0",
            "meta": {
                "name": "Test",
                "skill": "advanced",
                "terminology": "US",
                "units": "in",
                "gauge": {"per_10cm": 10},
                "hook_mm": 4.0,
                "yarn_weight": "Worsted",
            },
            "construction": {"worked_in": "spiral"},
            "parts": [
                {
                    "id": "body",
                    "name": "Body",
                    "start_total": prev_total,
                    "rounds": [{"n": 1, "ops": ops, "stitch_total": stitch_total}],
                }
            ],
            "assembly": [],
        }

    def test_fp_not_flagged_as_disallowed(self):
        pattern = self._make_advanced_pattern("(fp) x 24", 24)
        result = validate_pattern(pattern)
        stitch_errors = [e for e in result["errors"] if "not allowed" in e]
        assert stitch_errors == []

    def test_bp_not_flagged_as_disallowed(self):
        pattern = self._make_advanced_pattern("(bp) x 24", 24)
        result = validate_pattern(pattern)
        stitch_errors = [e for e in result["errors"] if "not allowed" in e]
        assert stitch_errors == []

    def test_fp_math_validated_correctly(self):
        pattern = self._make_advanced_pattern("(fp) x 24", 24)
        result = validate_pattern(pattern)
        math_errors = [e for e in result["errors"] if "mismatch" in e]
        assert math_errors == []
