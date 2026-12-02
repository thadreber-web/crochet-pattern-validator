from typing import Dict, Set

ALLOWED_STITCHES_BY_LEVEL: Dict[str, Set[str]] = {
    "beginner": {"sc", "inc", "dec", "slst", "ch"},
    "intermediate": {"sc", "inc", "dec", "slst", "ch", "hdc", "dc", "hdc2tog", "dc2tog"},
    "advanced": {
        "sc",
        "inc",
        "dec",
        "slst",
        "ch",
        "hdc",
        "dc",
        "tr",
        "fp",
        "bp",
        "hdc2tog",
        "dc2tog",
        "tr2tog",
    },
    "expert": {
        "sc",
        "inc",
        "dec",
        "slst",
        "ch",
        "hdc",
        "dc",
        "tr",
        "fp",
        "bp",
        "hdc2tog",
        "dc2tog",
        "tr2tog",
    },
}

# Max absolute stitch delta per round as a fraction of current total
DELTA_CAP_BY_LEVEL: Dict[str, float] = {
    "beginner": 0.12,
    "intermediate": 0.18,
    "advanced": 0.22,
    "expert": 0.28,
}

# Net change in stitch count when one stitch is worked once:
#   'sc'  consumes 1 stitch and produces 1 ->  0
#   'inc' consumes 1 stitch and produces 2 -> +1
#   'dec' consumes 2 stitches and produces 1 -> -1
STITCH_DELTAS: Dict[str, int] = {
    "sc": 0,
    "inc": +1,
    "dec": -1,
    "slst": 0,
    "ch": 0,
    "hdc": 0,
    "dc": 0,
    "tr": 0,
    "hdc2tog": -1,
    "dc2tog": -1,
    "tr2tog": -1,
    "fp": 0,
    "bp": 0,
}
