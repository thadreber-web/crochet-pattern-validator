# Crochet Pattern Validator

A deterministic **stitch-math validator, local auto-corrector, stitch topology builder, and provider-agnostic LLM repair engine** for structured crochet patterns.

Extracted from a larger amigurumi studio prototype to preserve the core **neuro-symbolic validation architecture** as a clean, standalone Python library and CLI.

## Why This Exists

LLMs can invent creative 3D crochet shapes, but they routinely drift on arithmetic—especially across multi-part patterns where a single miscounted increase cascades through every subsequent round. Sending the entire pattern back to the model to "fix the math" burns tokens and often introduces new errors in parts that were already valid.

This library solves that in four stages:

```mermaid
flowchart LR
    A["LLM Output<br/>(Raw Pattern JSON)"] --> B["Local Auto-Corrector<br/>(0 LLM tokens)"]
    B --> C["Deterministic Validator<br/>(Schema + Skill + Math + Topology)"]
    C -- "ok = True" --> D["Verified Pattern"]
    C -- "Non-math errors" --> E["Targeted Sub-Object Repair<br/>(Send ONLY broken parts)"]
    E --> B
```

1. **Normalize** human or LLM stitch notation (`"6 sc in magic ring"`, `"repeat (sc, inc) 6 times"`, `"sl st"`) into a canonical grammar.
2. **Auto-correct deterministically** (`auto_correct_pattern`) to recompute `stitch_total` locally at **zero token cost**, preventing cascading arithmetic drift.
3. **Validate** against JSON Schema (`amig-1.0` / `tunisian-1.0`), skill-level stitch allowlists, stitch-ledger deltas, per-round shaping caps, strict Pydantic cross-references (unique part IDs, valid assembly targets, no circular `sew`/`attach`), and stitch-level topology.
4. **Repair selectively** (`generate_with_repair`): if non-math errors remain (e.g., disallowed stitches or schema violations), extract **only the failing parts** using error JSON paths, send those parts to any LLM callable, merge them back into the intact pattern, and re-verify.

> For a domain-agnostic breakdown of how to reuse this guardrail architecture in non-crochet projects (estimates, BOMs, schedules, configs), see [ARCHITECTURE.md](ARCHITECTURE.md).

---

## Installation

```bash
# Clone and install in editable mode
pip install -e ".[dev]"
```

Requires Python 3.9+ and only two runtime dependencies: `jsonschema` and `pydantic`.

---

## CLI Quickstart

Validate a clean pattern (including strict Pydantic assembly checks):

```bash
crochet-validate examples/cat_head.json --strict
```

Inspect a broken LLM pattern with cascading math drift:

```bash
crochet-validate examples/broken_llm_output.json
```

Auto-correct the math locally and save the fixed pattern:

```bash
crochet-validate examples/broken_llm_output.json --fix --output fixed.json
```

Machine-readable JSON output (for CI or pipelines):

```bash
crochet-validate examples/cat_head.json --json --include-topology
```

---

## Python API

### 1. Validate & Auto-Correct a Pattern

```python
import json
from pathlib import Path
from crochet_validator import auto_correct_pattern, validate_pattern

pattern = json.loads(Path("examples/broken_llm_output.json").read_text())

# Fix stitch_total math deterministically (original dict is not mutated)
fixed, corrections = auto_correct_pattern(pattern)
print(f"Fixed {len(corrections)} round(s)")

# Run full validation (JSON Schema + skill rules + stitch ledger + topology)
result = validate_pattern(fixed)
assert result["ok"] is True
print(f"Topology nodes: {len(result['topology']['nodes'])}")
```

### 2. Strict Structural / Cross-Reference Validation (Pydantic)

```python
from crochet_validator import Pattern

# Enforces unique part IDs, valid assembly part_id references,
# and rejects circular sew/attach steps (while allowing embroider/insert on self)
validated = Pattern(**fixed)
```

### 3. Provider-Agnostic LLM Generation + Targeted Repair Loop

Plug in **any** LLM client (Gemini, OpenAI, Anthropic, Ollama, etc.) via a simple callable `(prompt: str, attempt: int) -> str | dict | list`:

```python
from crochet_validator import generate_with_repair

def my_llm_call(prompt: str, attempt: int) -> str:
    # Call your preferred model API with JSON mode enabled
    return call_your_model(prompt, temperature=0.7 if attempt == 0 else 0.2)

result = generate_with_repair(
    user_prompt="Create a beginner-friendly amigurumi sea turtle.",
    generate_fn=my_llm_call,
    max_retries=3,
)

print(result["pattern"]["meta"]["name"])
print("Local math fixes:", len(result["auto_corrections"]))
print("LLM targeted repairs needed:", result["repairs_made"])
```

---

## Stitch Rules & Grammar

| Stitch | Canonical ID | Net Delta | Consumes | Minimum Skill |
| :--- | :--- | :---: | :---: | :--- |
| Chain | `ch` | `0` | 1 | `beginner` |
| Slip Stitch | `slst` | `0` | 1 | `beginner` |
| Single Crochet | `sc` | `0` | 1 | `beginner` |
| Increase | `inc` | `+1` | 1 | `beginner` |
| Decrease | `dec` | `-1` | 2 | `beginner` |
| Half Double Crochet | `hdc` | `0` | 1 | `intermediate` |
| Double Crochet | `dc` | `0` | 1 | `intermediate` |
| HDC 2 Together | `hdc2tog` | `-1` | 2 | `intermediate` |
| DC 2 Together | `dc2tog` | `-1` | 2 | `intermediate` |
| Treble Crochet | `tr` | `0` | 1 | `advanced` |
| TR 2 Together | `tr2tog` | `-1` | 2 | `advanced` |
| Front Post DC | `fp` | `0` | 1 | `advanced` |
| Back Post DC | `bp` | `0` | 1 | `advanced` |

Supported `ops` syntax includes explicit repeats (`(2 sc, inc) x 6`), natural phrasing (`6 sc in magic ring`, `repeat (sc, inc) 6 times`), comma-separated sequences, and single-stitch `"<stitch> around"` rounds.

---

## Project Layout

```text
crochet-pattern-validator/
├── ARCHITECTURE.md            # Reusable neuro-symbolic LLM guardrail blueprint
├── pyproject.toml             # PEP 621 package & CLI entry point
├── examples/
│   ├── cat_head.json          # Valid multi-part amigurumi fixture
│   └── broken_llm_output.json # Cascading stitch-math error fixture
├── src/crochet_validator/
│   ├── normalization.py       # Canonical stitch synonyms & ops grammar normalizer
│   ├── rules.py               # Skill allowlists, delta caps, STITCH_DELTAS
│   ├── schema_registry.py     # Bundled JSON Schema loader (amig-1.0, tunisian-1.0)
│   ├── validator.py           # Schema + skill + stitch-ledger validator
│   ├── auto_correct.py        # Deterministic stitch_total recalculator
│   ├── topology.py            # Directed stitch-node & round-anchor graph builder
│   ├── models.py              # Pydantic models with cross-ref & cycle checks
│   ├── repair.py              # Provider-agnostic targeted sub-object repair loop
│   └── cli.py                 # `crochet-validate` CLI
└── tests/                     # Pytest suite covering all modules and CLI
```

---

## Running Tests

```bash
pytest -v
```

---

## Known Boundaries

- `tunisian-1.0.json` is bundled in `schemas/` as a schema definition (`rows` with `forward_ops`/`return_ops`), while the round-ledger validator and topology builder currently target `amig-1.0` (`rounds` with `ops`).
- Compound `"around"` phrases like `"(sc, inc) around"` are intentionally left un-corrected by `auto_correct_pattern` rather than guessed.

## License

MIT
