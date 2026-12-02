from __future__ import annotations

import re

# Canonical stitch identifiers used throughout validation/compilation
STITCH_SYNONYMS: dict[str, str] = {
    "sc": "sc",
    "single crochet": "sc",
    "singlecrochet": "sc",
    "inc": "inc",
    "increase": "inc",
    "dec": "dec",
    "decrease": "dec",
    "sl st": "slst",
    "sl-st": "slst",
    "slst": "slst",
    "slip stitch": "slst",
    "ch": "ch",
    "chain": "ch",
    "hdc": "hdc",
    "half double crochet": "hdc",
    "dc": "dc",
    "double crochet": "dc",
    "tr": "tr",
    "treble crochet": "tr",
    "fpdc": "fp",
    "front post dc": "fp",
    "bpdc": "bp",
    "back post dc": "bp",
    "hdc2tog": "hdc2tog",
    "hdc dec": "hdc2tog",
    "dc2tog": "dc2tog",
    "dc dec": "dc2tog",
    "tr2tog": "tr2tog",
    "tr dec": "tr2tog",
}

_MAGIC_RING_RE = re.compile(r"^(?P<count>\d+)\s+(?P<stitch>[a-z\s]+?)\s+in\s+(magic\s+ring|mr)$")
_REPEAT_TIMES_RE = re.compile(r"^repeat\s+\((?P<body>.+)\)\s+(?P<count>\d+)\s+times$")
_CHAIN_ONLY_RE = re.compile(r"^(?:ch\s+(?P<count>\d+)|(?P<count_alt>\d+)\s+ch)$")
_SC_EACH_ACROSS_RE = re.compile(r"^sc\s+in\s+each\s+(?:st|stitch)\s+across(?:,?\s*ch\s*1,?\s*turn)?$")
_GENERIC_AROUND_RE = re.compile(r"^(?P<stitch>[a-z\s]+?)\s+around(?:\s+until\s+end)?$")


def canonical_stitch_name(name: str) -> str:
    """Return the canonical stitch identifier for a given human-friendly name."""
    cleaned = re.sub(r"[\s\-]+", " ", name.strip().lower())
    if not cleaned:
        return ""
    if cleaned in STITCH_SYNONYMS:
        return STITCH_SYNONYMS[cleaned]
    collapsed = cleaned.replace(" ", "")
    return STITCH_SYNONYMS.get(collapsed, collapsed)


def normalize_ops_text(raw_ops: str) -> str:
    """Normalize a raw ops string into the canonical grammar expected by parse_ops()."""
    if raw_ops is None:
        return ""
    text = raw_ops.strip().lower()
    if not text:
        return ""

    # Standardize whitespace and separators
    text = text.replace(";", ",")
    text = text.replace("–", "-")
    text = text.replace("—", "-")
    text = re.sub(r"\s+/\s+", "/", text)
    text = re.sub(r"\s+", " ", text)
    text = text.strip(" .")

    # Magic ring style phrases: "6 sc in magic ring"
    magic_match = _MAGIC_RING_RE.match(text)
    if magic_match:
        count = magic_match.group("count")
        stitch = canonical_stitch_name(magic_match.group("stitch"))
        return f"({stitch}) x {count}"

    # Chain-only instructions, e.g., "ch 100"
    chain_match = _CHAIN_ONLY_RE.match(text)
    if chain_match:
        count = chain_match.group("count") or chain_match.group("count_alt")
        return f"(ch) x {count}"

    # "repeat (sc, inc) 6 times"
    repeat_match = _REPEAT_TIMES_RE.match(text)
    if repeat_match:
        body = repeat_match.group("body").strip()
        count = repeat_match.group("count")
        return f"({body}) x {count}"

    # "sc in each st across, ch 1, turn" -> treat as continuous sc round for validation purposes
    if _SC_EACH_ACROSS_RE.match(text):
        return "sc around"

    # Ensure around phrases use canonical stitch names
    around_match = _GENERIC_AROUND_RE.match(text)
    if around_match:
        stitch = canonical_stitch_name(around_match.group("stitch"))
        return f"{stitch} around"

    # Normalize in-line stitch names within parentheses sequences
    def _normalize_token(match: re.Match[str]) -> str:
        token = match.group(0)
        normalized = canonical_stitch_name(token)
        return normalized if normalized else token

    text = re.sub(r"\b[a-z][a-z\s]*\b", lambda m: _normalize_token(m), text)
    return text
