import copy
import json

import pytest

from crochet_validator import (
    RepairLoopError,
    build_generation_prompt,
    build_repair_prompt,
    generate_with_repair,
    identify_broken_parts,
    merge_repaired_parts,
)


def _make_pattern(parts, assembly=None):
    return {
        "schema_version": "amig-1.0",
        "meta": {
            "name": "Test Pattern",
            "skill": "beginner",
            "terminology": "US",
            "units": "in",
            "gauge": {"per_10cm": 10},
            "hook_mm": 4.0,
            "yarn_weight": "Worsted",
        },
        "construction": {"worked_in": "spiral"},
        "parts": parts,
        "assembly": assembly or [],
    }


class TestIdentifyBrokenParts:
    def test_single_part_error(self):
        validation = {
            "issues": [
                {
                    "code": "round.stitch_total_mismatch",
                    "path": ["parts", "1", "rounds", "2", "stitch_total"],
                    "severity": "error",
                    "message": "...",
                }
            ]
        }
        assert identify_broken_parts(validation) == [1]

    def test_multiple_parts(self):
        validation = {
            "issues": [
                {
                    "code": "round.stitch_not_allowed",
                    "path": ["parts", "0", "rounds", "1", "ops"],
                    "severity": "error",
                    "message": "...",
                },
                {
                    "code": "round.stitch_total_mismatch",
                    "path": ["parts", "2", "rounds", "3", "stitch_total"],
                    "severity": "error",
                    "message": "...",
                },
            ]
        }
        assert identify_broken_parts(validation) == [0, 2]

    def test_deduplicates(self):
        validation = {
            "issues": [
                {"code": "err1", "path": ["parts", "0", "rounds", "1", "ops"], "severity": "error", "message": "..."},
                {"code": "err2", "path": ["parts", "0", "rounds", "2", "stitch_total"], "severity": "error", "message": "..."},
            ]
        }
        assert identify_broken_parts(validation) == [0]

    def test_non_part_errors_ignored(self):
        validation = {
            "issues": [
                {"code": "schema.validation", "path": ["meta", "skill"], "severity": "error", "message": "..."},
            ]
        }
        assert identify_broken_parts(validation) == []

    def test_empty_issues(self):
        assert identify_broken_parts({"issues": []}) == []

    def test_missing_issues_key(self):
        assert identify_broken_parts({}) == []

    def test_warnings_included(self):
        validation = {
            "issues": [
                {"code": "round.delta_warning", "path": ["parts", "1", "rounds", "3", "stitch_total"], "severity": "warning", "message": "..."},
            ]
        }
        assert identify_broken_parts(validation) == [1]


class TestMergeRepairedParts:
    def test_replaces_broken_part(self):
        original = _make_pattern(
            [
                {"id": "head", "name": "Head", "start_total": 6, "rounds": [{"n": 1, "ops": "(sc) x 6", "stitch_total": 6}]},
                {"id": "body", "name": "Body", "start_total": 6, "rounds": [{"n": 1, "ops": "(sc) x 6", "stitch_total": 99}]},
            ]
        )
        repaired = [
            {"id": "body", "name": "Body", "start_total": 6, "rounds": [{"n": 1, "ops": "(sc) x 6", "stitch_total": 6}]},
        ]
        merged = merge_repaired_parts(original, repaired)
        assert merged["parts"][0]["rounds"][0]["stitch_total"] == 6
        assert merged["parts"][1]["rounds"][0]["stitch_total"] == 6

    def test_preserves_unbroken_parts(self):
        original = _make_pattern(
            [
                {"id": "head", "name": "Head", "start_total": 6, "rounds": [{"n": 1, "ops": "(sc) x 6", "stitch_total": 6}]},
                {"id": "body", "name": "Body", "start_total": 6, "rounds": [{"n": 1, "ops": "(inc) x 6", "stitch_total": 12}]},
                {"id": "tail", "name": "Tail", "start_total": 6, "rounds": [{"n": 1, "ops": "(sc) x 6", "stitch_total": 6}]},
            ]
        )
        repaired = [
            {"id": "body", "name": "Body Fixed", "start_total": 6, "rounds": [{"n": 1, "ops": "(inc) x 6", "stitch_total": 12}]},
        ]
        merged = merge_repaired_parts(original, repaired)
        assert len(merged["parts"]) == 3
        assert merged["parts"][0]["id"] == "head"
        assert merged["parts"][1]["name"] == "Body Fixed"
        assert merged["parts"][2]["id"] == "tail"

    def test_does_not_modify_original(self):
        original = _make_pattern(
            [{"id": "head", "name": "Head", "start_total": 6, "rounds": [{"n": 1, "ops": "(sc) x 6", "stitch_total": 99}]}]
        )
        original_copy = copy.deepcopy(original)
        merge_repaired_parts(
            original,
            [{"id": "head", "name": "Head", "start_total": 6, "rounds": [{"n": 1, "ops": "(sc) x 6", "stitch_total": 6}]}],
        )
        assert original == original_copy

    def test_preserves_meta_and_assembly(self):
        original = _make_pattern(
            [{"id": "head", "name": "Head", "start_total": 6, "rounds": [{"n": 1, "ops": "(sc) x 6", "stitch_total": 6}]}],
            assembly=[{"action": "sew", "part_id": "head", "target": "body", "note": "test"}],
        )
        merged = merge_repaired_parts(
            original,
            [{"id": "head", "name": "Head", "start_total": 6, "rounds": [{"n": 1, "ops": "(inc) x 6", "stitch_total": 12}]}],
        )
        assert merged["meta"]["name"] == "Test Pattern"
        assert merged["assembly"][0]["action"] == "sew"

    def test_no_match_keeps_original(self):
        original = _make_pattern(
            [{"id": "head", "name": "Head", "start_total": 6, "rounds": [{"n": 1, "ops": "(sc) x 6", "stitch_total": 6}]}]
        )
        merged = merge_repaired_parts(
            original,
            [{"id": "unknown_part", "name": "???", "start_total": 6, "rounds": [{"n": 1, "ops": "(sc) x 6", "stitch_total": 6}]}],
        )
        assert merged["parts"][0]["id"] == "head"


class TestPromptAndPipeline:
    def test_generation_prompt_contains_math_rules(self):
        prompt = build_generation_prompt("make a bunny")
        assert "inc=+1" in prompt
        assert "dec=-1" in prompt
        assert "sc=0" in prompt
        assert "stitch_total" in prompt
        assert "(sequence) x N" in prompt
        assert "around" in prompt.lower()

    def test_math_errors_fixed_without_llm_repair(self):
        llm_output = _make_pattern(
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
        repair_called = False

        def repair_fn(prompt, attempt):
            nonlocal repair_called
            repair_called = True
            return {}

        result = generate_with_repair(
            "make a sphere",
            generate_fn=lambda prompt, attempt: llm_output,
            repair_fn=repair_fn,
        )
        assert result["success"] is True
        assert repair_called is False
        assert result["repairs_made"] is False
        assert len(result["auto_corrections"]) == 2
        assert result["pattern"]["parts"][0]["rounds"][1]["stitch_total"] == 12
        assert result["pattern"]["parts"][0]["rounds"][2]["stitch_total"] == 18

    def test_targeted_repair_sends_only_broken_part(self):
        # Part 1 uses 'tr' which is disallowed at beginner skill level -> triggers LLM repair
        llm_output = _make_pattern(
            [
                {"id": "head", "name": "Head", "start_total": 6, "rounds": [{"n": 1, "ops": "(sc) x 6", "stitch_total": 6}]},
                {"id": "body", "name": "Body", "start_total": 6, "rounds": [{"n": 1, "ops": "(tr) x 6", "stitch_total": 6}]},
                {"id": "tail", "name": "Tail", "start_total": 6, "rounds": [{"n": 1, "ops": "(sc) x 6", "stitch_total": 6}]},
            ]
        )
        captured_prompts = []

        def repair_fn(prompt, attempt):
            captured_prompts.append(prompt)
            fixed_body = {
                "id": "body",
                "name": "Body",
                "start_total": 6,
                "rounds": [{"n": 1, "ops": "(sc) x 6", "stitch_total": 6}],
            }
            return json.dumps([fixed_body])

        result = generate_with_repair(
            "make a cat",
            generate_fn=lambda prompt, attempt: llm_output,
            repair_fn=repair_fn,
        )
        assert result["success"] is True
        assert result["repairs_made"] is True
        assert len(captured_prompts) == 1
        assert '"id": "body"' in captured_prompts[0]
        assert '"id": "head"' not in captured_prompts[0]
        assert '"id": "tail"' not in captured_prompts[0]
        assert len(result["pattern"]["parts"]) == 3

    def test_full_pattern_sent_when_all_parts_broken(self):
        pattern = _make_pattern(
            [
                {"id": "head", "name": "Head", "start_total": 6, "rounds": [{"n": 1, "ops": "(sc) x 6", "stitch_total": 99}]},
                {"id": "body", "name": "Body", "start_total": 6, "rounds": [{"n": 1, "ops": "(sc) x 6", "stitch_total": 99}]},
            ]
        )
        validation_result = {
            "ok": False,
            "errors": ["error in head", "error in body"],
            "issues": [
                {"code": "err", "path": ["parts", "0", "rounds", "0", "stitch_total"], "severity": "error", "message": "..."},
                {"code": "err", "path": ["parts", "1", "rounds", "0", "stitch_total"], "severity": "error", "message": "..."},
            ],
        }
        prompt_text, targeted = build_repair_prompt("test", pattern, validation_result)
        assert targeted is False
        assert '"id": "head"' in prompt_text
        assert '"id": "body"' in prompt_text

    def test_exhausted_retries_raises(self):
        broken = _make_pattern(
            [{"id": "head", "name": "Head", "start_total": 6, "rounds": [{"n": 1, "ops": "(tr) x 6", "stitch_total": 6}]}]
        )
        with pytest.raises(RepairLoopError):
            generate_with_repair(
                "make a cat",
                generate_fn=lambda prompt, attempt: broken,
                repair_fn=lambda prompt, attempt: broken,
                max_retries=2,
            )
