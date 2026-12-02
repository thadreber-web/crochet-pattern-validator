"""Provider-agnostic neuro-symbolic LLM guardrail and targeted repair loop.

Pipeline:
    LLM generate -> local deterministic auto-correct (0 tokens) -> validate
    -> if still invalid, send ONLY failing parts back to LLM -> merge
    -> local auto-correct -> re-validate.

Decoupled from any specific LLM SDK or API key: supply any callable that takes
a prompt string and returns a parsed dict/list or raw JSON string.
"""

from __future__ import annotations

import copy
import json
import logging
from typing import Any, Callable, Dict, List, Optional, Tuple, Union

from .auto_correct import auto_correct_pattern
from .rules import STITCH_DELTAS
from .schema_registry import load_schema
from .validator import validate_pattern

logger = logging.getLogger(__name__)

LLMCallable = Callable[[str, int], Union[str, Dict[str, Any], List[Dict[str, Any]]]]

ALLOWED_STITCHES: List[str] = list(STITCH_DELTAS.keys())

DEFAULT_OPS_EXAMPLE: List[Dict[str, Any]] = [
    {"n": 1, "ops": "(sc) x 6", "stitch_total": 6},
    {"n": 2, "ops": "(inc) x 6", "stitch_total": 12},
    {"n": 3, "ops": "(sc, inc) x 6", "stitch_total": 18},
]


class RepairLoopError(Exception):
    """Raised when the generation/repair loop fails to produce a valid pattern."""


def strip_markdown_fences(text: str) -> str:
    """Strip surrounding ```json ... ``` markdown fences if an LLM includes them."""
    cleaned = text.strip()
    if cleaned.startswith("```json"):
        cleaned = cleaned[7:]
    elif cleaned.startswith("```"):
        cleaned = cleaned[3:]
    if cleaned.endswith("```"):
        cleaned = cleaned[:-3]
    return cleaned.strip()


def _coerce_json(raw: Union[str, Dict[str, Any], List[Dict[str, Any]]]) -> Any:
    if isinstance(raw, (dict, list)):
        return raw
    if isinstance(raw, str):
        return json.loads(strip_markdown_fences(raw))
    raise RepairLoopError(f"Unsupported LLM output type: {type(raw).__name__}")


def identify_broken_parts(validation_result: Dict[str, Any]) -> List[int]:
    """Extract sorted part indices that have validation errors or warnings."""
    indices = set()
    for issue in validation_result.get("issues", []):
        path = issue.get("path", [])
        if len(path) >= 2 and path[0] == "parts":
            try:
                indices.add(int(path[1]))
            except (ValueError, IndexError):
                pass
    return sorted(indices)


def merge_repaired_parts(
    original_pattern: Dict[str, Any],
    repaired_parts: List[Dict[str, Any]],
) -> Dict[str, Any]:
    """Merge repaired parts back into the original pattern by matching part IDs.

    Returns a new pattern dict; the original is not modified.
    """
    pattern = copy.deepcopy(original_pattern)
    repaired_by_id = {p["id"]: p for p in repaired_parts if isinstance(p, dict) and "id" in p}

    merged = []
    for part in pattern.get("parts", []):
        pid = part.get("id")
        if pid in repaired_by_id:
            merged.append(repaired_by_id[pid])
        else:
            merged.append(part)
    pattern["parts"] = merged
    return pattern


def build_generation_prompt(
    user_prompt: str,
    schema: Optional[Dict[str, Any]] = None,
    ops_example: Optional[List[Dict[str, Any]]] = None,
) -> str:
    """Build a system prompt embedding the schema, stitch delta math, and shaping rules."""
    resolved_schema = schema if schema is not None else load_schema("amig-1.0")
    resolved_example = ops_example if ops_example is not None else DEFAULT_OPS_EXAMPLE

    delta_summary = ", ".join(
        f"{stitch}={'+' if delta > 0 else ''}{delta}" for stitch, delta in STITCH_DELTAS.items()
    )

    return f"""You are an expert crochet pattern designer. Generate a complete crochet pattern in VALID JSON format only.

IMPORTANT: Respond with JSON only — no markdown, no explanations, no code blocks.

The pattern must conform to this JSON schema:
{json.dumps(resolved_schema, indent=2)}

STITCH MATH RULES (the validator enforces these exactly):
- start_total = number of stitches from magic ring or foundation chain.
- For each round: stitch_total = previous_round_total + sum(DELTA[stitch] * count).
- Stitch deltas: {delta_summary}.
- Example: prev_total=18, ops="(2 sc, inc) x 6" -> per repeat delta: 2*0 + 1*1 = +1 -> 6 repeats -> total delta=+6 -> stitch_total=24.

FORMATTING RULES:
- ALWAYS use explicit repeat format: "(sequence) x N" — e.g., "(2 sc, inc) x 6".
- Do NOT use "around" syntax (e.g., "sc around", "inc around"). Always specify the repeat count.
- For even rounds with no shaping use "(sc) x N" where N = previous stitch_total.
- Use only these stitch identifiers in ops: {', '.join(ALLOWED_STITCHES)}.
- Each round: {{"n": round_number, "ops": "string", "stitch_total": number}}.
- "5 sc" means 5 SEPARATE single crochets (one in each of the next 5 stitches).

SHAPING RULE — OFFSET INCREASES/DECREASES:
- NEVER stack increases or decreases in the same position across consecutive rounds. Stacking them creates a hexagon, not a smooth sphere/circle.
- Offset (stagger) the position of increases each round so increases do not align vertically.

Reference round progression (start_total=6):
{json.dumps(resolved_example, indent=2)}

User request: {user_prompt}"""


def build_repair_prompt(
    original_prompt: str,
    pattern: Dict[str, Any],
    validation_result: Dict[str, Any],
) -> Tuple[str, bool]:
    """Build a targeted repair prompt (broken parts only) or full-pattern fallback.

    Returns (prompt_text, is_targeted).
    """
    errors = validation_result.get("errors", [])
    broken_indices = identify_broken_parts(validation_result)
    all_parts = pattern.get("parts", [])
    targeted = bool(broken_indices) and len(broken_indices) < len(all_parts)

    delta_summary = ", ".join(
        f"{stitch}={'+' if delta > 0 else ''}{delta}" for stitch, delta in STITCH_DELTAS.items()
    )

    if targeted:
        broken_parts = [all_parts[i] for i in broken_indices if i < len(all_parts)]
        prompt = f"""Fix the validation errors in these crochet pattern parts. Respond with VALID JSON only.
Return ONLY a JSON array of the fixed parts.

STITCH MATH: stitch_total = prev_round_total + sum(DELTA[stitch] * count).
Deltas: {delta_summary}.
ALWAYS use explicit repeat format "(sequence) x N". Do NOT use "around" syntax.

Skill level: {pattern.get('meta', {}).get('skill', 'beginner')}
Construction: {pattern.get('construction', {}).get('worked_in', 'spiral')}

Parts to fix:
{json.dumps(broken_parts, indent=2)}

Errors (MUST FIX):
{json.dumps(errors, indent=2)}

Return the fixed parts as a JSON array:
"""
        return prompt, True

    prompt = f"""Fix the validation errors in this crochet pattern. Respond with VALID JSON only.

STITCH MATH: stitch_total = prev_round_total + sum(DELTA[stitch] * count).
Deltas: {delta_summary}.
ALWAYS use explicit repeat format "(sequence) x N". Do NOT use "around" syntax.

Original request: {original_prompt}

Current pattern:
{json.dumps(pattern, indent=2)}

Errors (MUST FIX):
{json.dumps(errors, indent=2)}

Fix all errors, keep the pattern structure, respond with JSON only:
"""
    return prompt, False


def generate_with_repair(
    user_prompt: str,
    generate_fn: LLMCallable,
    repair_fn: Optional[LLMCallable] = None,
    max_retries: int = 3,
    validator: Callable[[Dict[str, Any]], Dict[str, Any]] = validate_pattern,
) -> Dict[str, Any]:
    """Run the full neuro-symbolic loop: generate -> auto-correct -> validate -> targeted repair.

    Args:
        user_prompt: Natural-language request for a pattern.
        generate_fn: Callable(prompt_text, attempt_index) -> dict or JSON string.
        repair_fn: Optional callable for repair calls (defaults to generate_fn).
        max_retries: Maximum full generation attempts before raising RepairLoopError.
        validator: Validation function returning a dict with 'ok', 'errors', 'issues'.

    Returns:
        Dict with keys: success, pattern, validation, attempts, auto_corrections, repairs_made.
    """
    active_repair_fn = repair_fn or generate_fn
    system_prompt = build_generation_prompt(user_prompt)

    for attempt in range(max_retries):
        try:
            raw_pattern = generate_fn(system_prompt, attempt)
            pattern = _coerce_json(raw_pattern)

            # Stage 1: Deterministic local math auto-correction (zero LLM cost)
            pattern, corrections = auto_correct_pattern(pattern)
            if corrections:
                logger.info("Auto-corrected %d stitch totals locally", len(corrections))

            # Stage 2: Structural, schema, skill, and math validation
            validation_result = validator(pattern)
            if validation_result.get("ok"):
                return {
                    "success": True,
                    "pattern": pattern,
                    "validation": validation_result,
                    "attempts": attempt + 1,
                    "auto_corrections": corrections,
                    "repairs_made": False,
                }

            # Stage 3: Targeted sub-object LLM repair for non-math errors
            repair_prompt, targeted = build_repair_prompt(user_prompt, pattern, validation_result)
            raw_repaired = active_repair_fn(repair_prompt, attempt)
            parsed_repaired = _coerce_json(raw_repaired)

            if targeted:
                repaired_parts = (
                    parsed_repaired
                    if isinstance(parsed_repaired, list)
                    else parsed_repaired.get("parts", [parsed_repaired])
                )
                pattern = merge_repaired_parts(pattern, repaired_parts)
            else:
                pattern = parsed_repaired

            # Stage 4: Re-run local auto-correct and re-validate
            pattern, repair_corrections = auto_correct_pattern(pattern)
            final_validation = validator(pattern)
            if final_validation.get("ok"):
                return {
                    "success": True,
                    "pattern": pattern,
                    "validation": final_validation,
                    "attempts": attempt + 1,
                    "auto_corrections": corrections + repair_corrections,
                    "repairs_made": True,
                }
        except Exception as exc:
            logger.error("Error in attempt %d/%d: %s", attempt + 1, max_retries, exc)
            if attempt == max_retries - 1:
                raise RepairLoopError(
                    f"Failed to generate valid pattern after {max_retries} attempts: {exc}"
                ) from exc

    raise RepairLoopError(f"Failed to generate valid pattern after {max_retries} attempts")
