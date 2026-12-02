from crochet_validator import auto_correct_pattern, compute_expected_total


def _make_pattern(parts):
    return {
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
        "parts": parts,
        "assembly": [],
    }


class TestComputeExpectedTotalExplicit:
    def test_sc_repeat(self):
        assert compute_expected_total("(sc) x 6", 6) == 6

    def test_inc_repeat(self):
        assert compute_expected_total("(inc) x 6", 6) == 12

    def test_sc_inc_repeat(self):
        assert compute_expected_total("(sc, inc) x 6", 12) == 18

    def test_2sc_inc_repeat(self):
        assert compute_expected_total("(2 sc, inc) x 6", 18) == 24

    def test_3sc_inc_repeat(self):
        assert compute_expected_total("(3 sc, inc) x 6", 24) == 30

    def test_sc_dec_repeat(self):
        assert compute_expected_total("(4 sc, dec) x 6", 36) == 30

    def test_dec_only_repeat(self):
        assert compute_expected_total("(dec) x 3", 6) == 3

    def test_magic_ring(self):
        assert compute_expected_total("6 sc in magic ring", 6) == 6

    def test_large_sc_repeat(self):
        assert compute_expected_total("(sc) x 48", 48) == 48


class TestComputeExpectedTotalAround:
    def test_sc_around(self):
        assert compute_expected_total("sc around", 36) == 36

    def test_inc_around(self):
        assert compute_expected_total("inc around", 6) == 12

    def test_dec_around(self):
        assert compute_expected_total("dec around", 12) == 6

    def test_dec_around_odd(self):
        assert compute_expected_total("dec around", 11) == 6

    def test_hdc2tog_around(self):
        assert compute_expected_total("hdc2tog around", 18) == 9

    def test_slst_around(self):
        assert compute_expected_total("slst around", 24) == 24


class TestComputeExpectedTotalEdgeCases:
    def test_empty_ops(self):
        assert compute_expected_total("", 6) is None

    def test_none_ops(self):
        assert compute_expected_total(None, 6) is None

    def test_unknown_stitch(self):
        assert compute_expected_total("(bobble) x 6", 6) is None

    def test_compound_around(self):
        assert compute_expected_total("(sc, inc) around", 12) is None

    def test_zero_prev_total_around(self):
        assert compute_expected_total("sc around", 0) is None


class TestAutoCorrectPattern:
    def test_correct_pattern_unchanged(self):
        pattern = _make_pattern(
            [
                {
                    "id": "head",
                    "name": "Head",
                    "start_total": 6,
                    "rounds": [
                        {"n": 1, "ops": "(sc) x 6", "stitch_total": 6},
                        {"n": 2, "ops": "(inc) x 6", "stitch_total": 12},
                        {"n": 3, "ops": "(sc, inc) x 6", "stitch_total": 18},
                    ],
                }
            ]
        )
        corrected, corrections = auto_correct_pattern(pattern)
        assert corrections == []
        assert corrected["parts"][0]["rounds"][1]["stitch_total"] == 12

    def test_fixes_wrong_total(self):
        pattern = _make_pattern(
            [
                {
                    "id": "head",
                    "name": "Head",
                    "start_total": 6,
                    "rounds": [
                        {"n": 1, "ops": "(sc) x 6", "stitch_total": 6},
                        {"n": 2, "ops": "(inc) x 6", "stitch_total": 18},
                    ],
                }
            ]
        )
        corrected, corrections = auto_correct_pattern(pattern)
        assert len(corrections) == 1
        assert corrections[0]["was"] == 18
        assert corrections[0]["corrected_to"] == 12
        assert corrections[0]["part_id"] == "head"
        assert corrections[0]["round"] == 2
        assert corrected["parts"][0]["rounds"][1]["stitch_total"] == 12

    def test_cascading_fix(self):
        pattern = _make_pattern(
            [
                {
                    "id": "head",
                    "name": "Head",
                    "start_total": 6,
                    "rounds": [
                        {"n": 1, "ops": "(sc) x 6", "stitch_total": 6},
                        {"n": 2, "ops": "(inc) x 6", "stitch_total": 18},
                        {"n": 3, "ops": "(sc, inc) x 6", "stitch_total": 24},
                    ],
                }
            ]
        )
        corrected, corrections = auto_correct_pattern(pattern)
        assert len(corrections) == 2
        assert corrected["parts"][0]["rounds"][1]["stitch_total"] == 12
        assert corrected["parts"][0]["rounds"][2]["stitch_total"] == 18

    def test_does_not_modify_original(self):
        pattern = _make_pattern(
            [
                {
                    "id": "head",
                    "name": "Head",
                    "start_total": 6,
                    "rounds": [{"n": 1, "ops": "(inc) x 6", "stitch_total": 99}],
                }
            ]
        )
        auto_correct_pattern(pattern)
        assert pattern["parts"][0]["rounds"][0]["stitch_total"] == 99

    def test_multi_part(self):
        pattern = _make_pattern(
            [
                {
                    "id": "head",
                    "name": "Head",
                    "start_total": 6,
                    "rounds": [
                        {"n": 1, "ops": "(sc) x 6", "stitch_total": 6},
                        {"n": 2, "ops": "(inc) x 6", "stitch_total": 99},
                    ],
                },
                {
                    "id": "body",
                    "name": "Body",
                    "start_total": 6,
                    "rounds": [
                        {"n": 1, "ops": "(sc) x 6", "stitch_total": 6},
                        {"n": 2, "ops": "(sc, inc) x 6", "stitch_total": 6},
                    ],
                },
            ]
        )
        corrected, corrections = auto_correct_pattern(pattern)
        assert len(corrections) == 2
        assert corrected["parts"][0]["rounds"][1]["stitch_total"] == 12
        assert corrected["parts"][1]["rounds"][1]["stitch_total"] == 12

    def test_around_correction(self):
        pattern = _make_pattern(
            [
                {
                    "id": "head",
                    "name": "Head",
                    "start_total": 6,
                    "rounds": [
                        {"n": 1, "ops": "(sc) x 6", "stitch_total": 6},
                        {"n": 2, "ops": "inc around", "stitch_total": 18},
                    ],
                }
            ]
        )
        corrected, corrections = auto_correct_pattern(pattern)
        assert len(corrections) == 1
        assert corrected["parts"][0]["rounds"][1]["stitch_total"] == 12

    def test_skips_unknown_stitch(self):
        pattern = _make_pattern(
            [
                {
                    "id": "head",
                    "name": "Head",
                    "start_total": 6,
                    "rounds": [{"n": 1, "ops": "(bobble) x 6", "stitch_total": 99}],
                }
            ]
        )
        corrected, corrections = auto_correct_pattern(pattern)
        assert corrections == []
        assert corrected["parts"][0]["rounds"][0]["stitch_total"] == 99

    def test_decrease_rounds(self):
        pattern = _make_pattern(
            [
                {
                    "id": "head",
                    "name": "Head",
                    "start_total": 6,
                    "rounds": [
                        {"n": 1, "ops": "(sc) x 6", "stitch_total": 6},
                        {"n": 2, "ops": "(inc) x 6", "stitch_total": 12},
                        {"n": 3, "ops": "(sc, inc) x 6", "stitch_total": 18},
                        {"n": 4, "ops": "(2 sc, inc) x 6", "stitch_total": 24},
                        {"n": 5, "ops": "sc around", "stitch_total": 24},
                        {"n": 6, "ops": "(2 sc, dec) x 6", "stitch_total": 18},
                        {"n": 7, "ops": "(sc, dec) x 6", "stitch_total": 12},
                        {"n": 8, "ops": "(dec) x 6", "stitch_total": 6},
                        {"n": 9, "ops": "(dec) x 3", "stitch_total": 3},
                    ],
                }
            ]
        )
        corrected, corrections = auto_correct_pattern(pattern)
        assert corrections == []

    def test_real_world_llm_error(self):
        pattern = _make_pattern(
            [
                {
                    "id": "shell",
                    "name": "Shell",
                    "start_total": 6,
                    "rounds": [
                        {"n": 1, "ops": "(sc) x 6", "stitch_total": 6},
                        {"n": 2, "ops": "(inc) x 6", "stitch_total": 12},
                        {"n": 3, "ops": "(sc, inc) x 6", "stitch_total": 18},
                        {"n": 4, "ops": "(2 sc, inc) x 6", "stitch_total": 24},
                        {"n": 5, "ops": "(3 sc, inc) x 6", "stitch_total": 30},
                        {"n": 6, "ops": "(4 sc, inc) x 6", "stitch_total": 42},
                        {"n": 7, "ops": "(sc) x 42", "stitch_total": 42},
                    ],
                }
            ]
        )
        corrected, corrections = auto_correct_pattern(pattern)
        assert len(corrections) >= 1
        assert corrected["parts"][0]["rounds"][5]["stitch_total"] == 36
        assert corrected["parts"][0]["rounds"][6]["stitch_total"] == 36
