import re
from typing import Dict, List, Tuple

from jsonschema import Draft202012Validator
from jsonschema.exceptions import ValidationError as JSONSchemaError

from .errors import ValidationIssue
from .normalization import canonical_stitch_name, normalize_ops_text
from .rules import ALLOWED_STITCHES_BY_LEVEL, DELTA_CAP_BY_LEVEL, STITCH_DELTAS
from .schema_registry import SchemaNotFoundError, load_schema


def parse_ops(ops: str) -> List[Tuple[str, int]]:
    """Parse sequences like '(3 sc, inc) x 6', 'sc around', or '(4 sc, dec) x6'."""
    ops = normalize_ops_text(ops or "")
    # Handle "<stitch> around" as a special marker (no change, unknown count); validated via totals
    around_match = re.match(r"^(?P<stitch>.+?)\s+around$", ops)
    if around_match:
        stitch = canonical_stitch_name(around_match.group("stitch"))
        return [(stitch, 0)]

    # Support repeat syntax: "(seq) x N"
    m = re.match(r"^\((.+)\)\s*x\s*(\d+)\s*$", ops)
    if m:
        seq, rep = m.group(1), int(m.group(2))
        items = [s.strip() for s in seq.split(",")]
        expanded = []
        for _ in range(rep):
            for it in items:
                expanded.append(normalize_step(it))
        return expanded

    # Unwrap single outer grouping parentheses without a repeat suffix: "(4 sc, inc, ...)"
    if ops.startswith("(") and ops.endswith(")") and ops.count("(") == 1 and ops.count(")") == 1:
        ops = ops[1:-1].strip()

    # Otherwise split by commas
    items = [s.strip() for s in re.split(r",", ops)]
    steps: List[Tuple[str, int]] = []
    for it in items:
        if not it:
            continue
        steps.append(normalize_step(it))
    return steps


def normalize_step(token: str) -> Tuple[str, int]:
    """Parse an individual stitch step token like '3 sc', 'sc 3', or 'inc'."""
    token = re.sub(r"\s+", " ", token.strip().lower())

    # Accept formats like "3 sc" or "sc 3"
    leading = re.match(r"^(\d+)\s+(.+)$", token)
    if leading:
        count = int(leading.group(1))
        stitch = canonical_stitch_name(leading.group(2))
        return (stitch, count)

    trailing = re.match(r"^(.+?)\s+(\d+)$", token)
    if trailing:
        stitch = canonical_stitch_name(trailing.group(1))
        count = int(trailing.group(2))
        return (stitch, count)

    stitch = canonical_stitch_name(token)
    if stitch:
        return (stitch, 1)

    # Fall back: unknown stitch -> mark as 'unknown'
    return ("unknown", 1)


def compute_delta(steps: List[Tuple[str, int]]) -> int:
    """Compute the net stitch-count change across a list of (stitch, count) steps."""
    delta = 0
    for stitch, count in steps:
        if stitch in STITCH_DELTAS:
            delta += STITCH_DELTAS[stitch] * count
        else:
            # Unknown -> force recheck upstream
            delta += 0
    return delta


def validate_pattern(pattern: Dict) -> Dict:
    """Validate a pattern dict against JSON Schema, skill rules, stitch math, and topology."""
    issues: List[ValidationIssue] = []
    schema_version = pattern.get("schema_version")
    try:
        schema = load_schema(schema_version)
    except SchemaNotFoundError as exc:
        issue = ValidationIssue(
            code="schema.version",
            message=str(exc),
            path=["schema_version"],
            severity="error",
        )
        issues.append(issue)
        return {
            "ok": False,
            "errors": [issue.message],
            "warnings": [],
            "issues": [issue.to_dict()],
            "topology": None,
        }

    validator = Draft202012Validator(schema)
    for error in validator.iter_errors(pattern):
        if isinstance(error, JSONSchemaError):
            path = [str(part) for part in error.absolute_path]
            issues.append(
                ValidationIssue(
                    code="schema.validation",
                    message=error.message,
                    path=path,
                    severity="error",
                )
            )

    meta = pattern.get("meta", {})
    skill = meta.get("skill", "beginner")
    allowed = ALLOWED_STITCHES_BY_LEVEL.get(skill, ALLOWED_STITCHES_BY_LEVEL["beginner"])
    delta_cap = DELTA_CAP_BY_LEVEL.get(skill, 0.12)

    parts = pattern.get("parts", [])
    for part_index, part in enumerate(parts):
        prev_total = part.get("start_total", 0)
        if prev_total <= 0:
            issues.append(
                ValidationIssue(
                    code="part.start_total",
                    message=f"Part {part.get('id')}: start_total must be > 0",
                    path=["parts", str(part_index), "start_total"],
                    severity="error",
                )
            )
        rounds = part.get("rounds", [])
        for round_index, rnd in enumerate(rounds):
            n = rnd.get("n")
            ops = rnd.get("ops", "")
            total = rnd.get("stitch_total", 0)
            steps = parse_ops(ops)
            unknowns = [s for s, _ in steps if s not in allowed and s != "unknown"]
            if unknowns:
                issues.append(
                    ValidationIssue(
                        code="round.stitch_not_allowed",
                        message=(
                            f"Round {n} in part {part.get('id')}: "
                            f"stitches not allowed at '{skill}' -> {sorted(set(unknowns))}"
                        ),
                        path=["parts", str(part_index), "rounds", str(round_index), "ops"],
                        severity="error",
                    )
                )
            delta = compute_delta(steps)
            expected = prev_total + delta if steps and "around" not in ops else total
            if expected != total:
                issues.append(
                    ValidationIssue(
                        code="round.stitch_total_mismatch",
                        message=(
                            f"Round {n} in part {part.get('id')}: "
                            f"stitch_total {total} does not match computed {expected} "
                            f"from ops '{ops}' (prev {prev_total}, delta {delta})"
                        ),
                        path=["parts", str(part_index), "rounds", str(round_index), "stitch_total"],
                        severity="error",
                    )
                )
            if prev_total > 0:
                change = abs(total - prev_total) / prev_total
                effective_cap = delta_cap

                if prev_total < 24:
                    effective_cap = max(effective_cap, 1.0)
                else:
                    stitches_used = {stitch for stitch, _ in steps}
                    if stitches_used <= {"inc"}:
                        effective_cap = max(effective_cap, 0.75)
                    elif stitches_used <= {"dec"}:
                        effective_cap = max(effective_cap, 0.5)

                if change > effective_cap and "around" not in ops:
                    issues.append(
                        ValidationIssue(
                            code="round.delta_warning",
                            message=(
                                f"Round {n} in part {part.get('id')}: "
                                f"large per-round change {change:.2%} exceeds {delta_cap:.0%} cap for {skill}"
                            ),
                            path=["parts", str(part_index), "rounds", str(round_index), "stitch_total"],
                            severity="warning",
                        )
                    )
            prev_total = total

    topology_dict = None
    try:
        from .topology import build_topology_graph

        topology = build_topology_graph(pattern)
        topology_dict = topology.to_dict()
    except Exception as exc:
        issues.append(
            ValidationIssue(
                code="topology.build_failed",
                message=str(exc),
                path=[],
                severity="warning",
            )
        )

    errors = [issue.message for issue in issues if issue.severity == "error"]
    warnings = [issue.message for issue in issues if issue.severity == "warning"]
    return {
        "ok": len(errors) == 0,
        "errors": errors,
        "warnings": warnings,
        "issues": [issue.to_dict() for issue in issues],
        "topology": topology_dict,
    }
