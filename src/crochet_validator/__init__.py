"""Deterministic crochet pattern validation, stitch-math auto-correction, and LLM repair."""

from .auto_correct import auto_correct_pattern, compute_expected_total
from .errors import ValidationIssue
from .models import (
    AssemblyAction,
    AssemblyStep,
    Construction,
    ConstructionType,
    Gauge,
    Meta,
    Part,
    Pattern,
    Round,
    SchemaVersion,
    SkillLevel,
    Terminology,
    Units,
)
from .normalization import STITCH_SYNONYMS, canonical_stitch_name, normalize_ops_text
from .repair import (
    RepairLoopError,
    build_generation_prompt,
    build_repair_prompt,
    generate_with_repair,
    identify_broken_parts,
    merge_repaired_parts,
)
from .rules import ALLOWED_STITCHES_BY_LEVEL, DELTA_CAP_BY_LEVEL, STITCH_DELTAS
from .schema_registry import SchemaNotFoundError, load_schema
from .topology import TopologyEdge, TopologyGraph, TopologyNode, build_topology_graph
from .validator import compute_delta, normalize_step, parse_ops, validate_pattern

__all__ = [
    "ALLOWED_STITCHES_BY_LEVEL",
    "AssemblyAction",
    "AssemblyStep",
    "Construction",
    "ConstructionType",
    "DELTA_CAP_BY_LEVEL",
    "Gauge",
    "Meta",
    "Part",
    "Pattern",
    "RepairLoopError",
    "Round",
    "STITCH_DELTAS",
    "STITCH_SYNONYMS",
    "SchemaNotFoundError",
    "SchemaVersion",
    "SkillLevel",
    "Terminology",
    "TopologyEdge",
    "TopologyGraph",
    "TopologyNode",
    "Units",
    "ValidationIssue",
    "auto_correct_pattern",
    "build_generation_prompt",
    "build_repair_prompt",
    "build_topology_graph",
    "canonical_stitch_name",
    "compute_delta",
    "compute_expected_total",
    "generate_with_repair",
    "identify_broken_parts",
    "load_schema",
    "merge_repaired_parts",
    "normalize_ops_text",
    "normalize_step",
    "parse_ops",
    "validate_pattern",
]

__version__ = "0.1.0"
