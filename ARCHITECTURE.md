# Neuro-Symbolic Guardrail Architecture

This repository implements a general-purpose pattern for making LLMs reliable on **constraint-heavy structured outputs**. Although the concrete domain here is crochet amigurumi (`amig-1.0`), the architecture transfers directly to any domain where a model must emit structured specs governed by deterministic math, referential integrity, or domain rules (e.g., project estimates, bills of materials, shift schedules, CAD specs, recipes, or infrastructure configs).

---

## The Core Problem

When asking an LLM to generate a multi-section JSON document with internal constraints:

1. **Models are bad at cumulative arithmetic.** One off-by-one error in item 6 cascades through items 7–20.
2. **Full-document retry loops are wasteful and unstable.** Asking the LLM to "fix the errors in this 400-line JSON" burns input/output tokens and frequently causes the model to hallucinate regressions into sections that were already valid.
3. **Opaque error strings don't localize failures.** Without structured JSON paths on every validation issue, your orchestrator cannot tell *which* sub-object failed.

---

## The 4-Stage Pattern

```mermaid
flowchart TD
    P["1. Constraint-Explicit Prompt<br/>(Schema + Exact Rules + Anti-Patterns)"] --> G["LLM Generation"]
    G --> F["2. Deterministic Local Auto-Correct<br/>(Fix derived/computed fields locally — 0 tokens)"]
    F --> V["3. Path-Indexed Validation<br/>(JSON Schema + Domain Rules + Cross-Refs)"]
    V -- "ok = True" --> OUT["Verified Output"]
    V -- "Errors remain" --> S{"4. Scope Errors by JSON Path"}
    S -- "Subset of items broken" --> T["Targeted Sub-Object Repair<br/>(Send ONLY broken items + merge by ID)"]
    S -- "Global / all items broken" --> R["Full-Document Repair Fallback"]
    T --> F2["Re-run Local Auto-Correct"]
    R --> F2
    F2 --> V2["Final Validation"]
    V2 -- "ok = True" --> OUT
    V2 -- "Still invalid" --> G
```

### Stage 1: Put the Invariants in the Prompt (`repair.py:build_generation_prompt`)
- Embed the exact JSON Schema and the exact deterministic formula the validator checks.
- Explicitly ban ambiguous shorthand (here: `"around"` syntax) so downstream parsers stay simple and exact.

### Stage 2: Deterministic Local Auto-Correct (`auto_correct.py`)
- **Rule of thumb:** Never ask an LLM to fix something code can compute deterministically.
- Separate **creative decisions** (what stitch sequence shapes a turtle shell) from **derived values** (what `stitch_total` results from applying that sequence to the previous round).
- Always deep-copy inputs and emit a structured `corrections` audit log so callers can inspect what changed.

### Stage 3: Path-Indexed Structured Validation (`validator.py`, `errors.py`, `models.py`)
- Every validation issue carries:
  - `code`: machine-readable rule ID (e.g. `round.stitch_total_mismatch`, `round.stitch_not_allowed`)
  - `path`: exact JSON path list (e.g. `["parts", "1", "rounds", "2", "ops"]`)
  - `severity`: `"error"` vs `"warning"`
  - `message`: human/LLM-readable explanation
- Split checks into layers:
  1. **Schema layer** (`jsonschema`): shape, types, enums, required keys.
  2. **Domain ledger layer** (`validator.py`): stateful row-by-row/round-by-round math and policy rules.
  3. **Relational/graph layer** (`models.py`, `topology.py`): unique IDs, valid foreign-key references, cycle detection.

### Stage 4: Targeted Sub-Object Repair (`repair.py`)
- Inspect `issue["path"]` across all validation issues (`identify_broken_parts`).
- If only a strict subset of top-level items (e.g., 1 of 5 parts) has issues:
  - Send **only those items** + the relevant errors + minimal global context (skill level, construction mode) to the LLM.
  - Merge the repaired items back into a deep copy of the original document by stable `id` (`merge_repaired_parts`).
  - Intact sections are **guaranteed untouched** and token spend drops dramatically.
- If errors are global (metadata/schema) or affect every item, fall back cleanly to full-document repair.
- Always re-run Stage 2 (local auto-correct) after Stage 4, because an LLM fixing a structural error may still miscalculate a derived number.

---

## Adapting This Pattern to Another Domain

To port this blueprint to a new project, you only need to swap out **4 domain-specific hooks**:

| Hook | In Crochet Validator | Example: Construction Estimate / BOM |
| :--- | :--- | :--- |
| **1. Canonical Normalizer** | `normalization.py` (stitch aliases & repeat syntax) | Unit normalizer (`sq ft` / `sqft` / `SF`, currency parsing) |
| **2. Derived-Field Auto-Corrector** | `auto_correct.py` (recomputes `stitch_total`) | Recomputes `line_total = qty * unit_cost`, subtotals, tax, grand total |
| **3. Path-Indexed Validator** | `validator.py` + `models.py` (schema, skill allowlist, assembly refs) | Schema, SKU catalog allowlist, valid room/phase IDs, margin floors |
| **4. Sub-Object Slicer & Merger** | `identify_broken_parts` + `merge_repaired_parts` (keyed by `parts[i].id`) | Slice & merge by `sections[i].id` or `rooms[i].id` |

Keep the orchestration loop (`generate_with_repair`) provider-agnostic by passing LLM calls in as plain functions—this keeps unit tests fast, deterministic, and completely offline.
