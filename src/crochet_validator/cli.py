"""Command-line interface for validating and auto-correcting crochet pattern JSON."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import List, Optional

from pydantic import ValidationError

from .auto_correct import auto_correct_pattern
from .models import Pattern
from .validator import validate_pattern


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="crochet-validate",
        description="Validate, auto-correct stitch math, and inspect topology of crochet pattern JSON.",
    )
    parser.add_argument("pattern_file", type=Path, help="Path to a crochet pattern JSON file.")
    parser.add_argument(
        "--fix",
        action="store_true",
        help="Run deterministic stitch-total auto-correction before validating.",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=None,
        help="Write the auto-corrected pattern JSON to this file (requires --fix).",
    )
    parser.add_argument(
        "--strict",
        action="store_true",
        help="Also run strict Pydantic cross-reference checks (unique part IDs, assembly refs, circular refs).",
    )
    parser.add_argument(
        "--json",
        dest="as_json",
        action="store_true",
        help="Output machine-readable JSON.",
    )
    parser.add_argument(
        "--include-topology",
        action="store_true",
        help="Include full stitch topology graph in JSON output (omitted by default for readability).",
    )
    return parser


def main(argv: Optional[List[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.output and not args.fix:
        parser.error("--output requires --fix")

    if not args.pattern_file.exists():
        print(f"Error: file not found: {args.pattern_file}", file=sys.stderr)
        return 2

    try:
        pattern = json.loads(args.pattern_file.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        print(f"Error: invalid JSON in {args.pattern_file}: {exc}", file=sys.stderr)
        return 2

    corrections = []
    if args.fix:
        pattern, corrections = auto_correct_pattern(pattern)
        if args.output:
            args.output.write_text(json.dumps(pattern, indent=2) + "\n", encoding="utf-8")

    result = validate_pattern(pattern)

    strict_errors: List[str] = []
    if args.strict:
        try:
            Pattern(**pattern)
        except ValidationError as exc:
            for err in exc.errors():
                loc = ".".join(str(x) for x in err.get("loc", []))
                msg = err.get("msg", str(err))
                strict_errors.append(f"{loc}: {msg}" if loc else msg)
            result["errors"].extend(strict_errors)
            result["ok"] = False

    topology = result.get("topology") or {}
    node_count = len(topology.get("nodes", []))
    edge_count = len(topology.get("edges", []))

    if args.as_json:
        payload = {
            "ok": result["ok"],
            "errors": result["errors"],
            "warnings": result["warnings"],
            "issues": result["issues"],
            "auto_corrections": corrections,
            "topology_summary": {"nodes": node_count, "edges": edge_count},
        }
        if args.include_topology:
            payload["topology"] = result["topology"]
        print(json.dumps(payload, indent=2))
    else:
        status = "VALID" if result["ok"] else "INVALID"
        name = pattern.get("meta", {}).get("name", args.pattern_file.name)
        print(f"[{status}] {name}")
        if corrections:
            print(f"  Auto-corrected {len(corrections)} round total(s):")
            for c in corrections:
                print(
                    f"    - {c['part_id']} round {c['round']}: "
                    f"{c['was']} -> {c['corrected_to']} (ops: '{c['ops']}')"
                )
            if args.output:
                print(f"  Wrote corrected pattern to {args.output}")
        if result["errors"]:
            print(f"  Errors ({len(result['errors'])}):")
            for err in result["errors"]:
                print(f"    - {err}")
        if result["warnings"]:
            print(f"  Warnings ({len(result['warnings'])}):")
            for warn in result["warnings"]:
                print(f"    - {warn}")
        print(f"  Topology: {node_count} stitch nodes, {edge_count} edges")

    return 0 if result["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
