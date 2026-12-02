"""Auto-correct stitch totals in LLM-generated or hand-authored patterns.

Instead of sending math errors back to an LLM (which costs tokens and often
fails), recompute stitch_total deterministically from the ops string.
"""

import copy
import re
from typing import List, Optional, Tuple

from .normalization import normalize_ops_text
from .rules import STITCH_DELTAS
from .validator import compute_delta, parse_ops

_DECREASE_STITCHES = frozenset({"dec", "hdc2tog", "dc2tog", "tr2tog"})


def compute_expected_total(ops_str: str, prev_total: int) -> Optional[int]:
    """Compute expected stitch total from an ops string and previous round total.

    Returns the computed total, or None if the ops can't be parsed reliably.
    """
    normalized = normalize_ops_text(ops_str or "")
    if not normalized:
        return None

    # Handle "<stitch> around" — single stitch applied to every stitch in prev round
    if "around" in normalized:
        m = re.match(r"^([a-z][a-z0-9]*)\s+around$", normalized)
        if m:
            stitch = m.group(1)
            delta_per = STITCH_DELTAS.get(stitch)
            if delta_per is None:
                return None
            consumes = 2 if stitch in _DECREASE_STITCHES else 1
            if prev_total <= 0:
                return None
            repeats = prev_total // consumes
            return prev_total + (delta_per * repeats)
        # Compound around like "(sc, inc) around" — can't compute reliably
        return None

    # Explicit ops like "(sc, inc) x 6" or "6 sc in magic ring"
    steps = parse_ops(ops_str)
    if not steps:
        return None

    for stitch, _ in steps:
        if stitch not in STITCH_DELTAS:
            return None  # unknown stitch — can't compute

    delta = compute_delta(steps)
    return prev_total + delta


def auto_correct_pattern(pattern: dict) -> Tuple[dict, List[dict]]:
    """Walk a pattern and recompute stitch_total for every round.

    Returns (corrected_pattern, corrections_log).
    The pattern is deep-copied; the original is not modified.
    """
    pattern = copy.deepcopy(pattern)
    corrections: List[dict] = []

    for part in pattern.get("parts", []):
        prev_total = part.get("start_total", 0)
        for rnd in part.get("rounds", []):
            ops = rnd.get("ops", "")
            declared = rnd.get("stitch_total", 0)

            expected = compute_expected_total(ops, prev_total)
            if expected is not None and expected != declared:
                corrections.append(
                    {
                        "part_id": part.get("id"),
                        "round": rnd.get("n"),
                        "ops": ops,
                        "was": declared,
                        "corrected_to": expected,
                        "prev_total": prev_total,
                    }
                )
                rnd["stitch_total"] = expected

            # Advance prev_total using the (possibly corrected) value
            prev_total = rnd["stitch_total"]

    return pattern, corrections
