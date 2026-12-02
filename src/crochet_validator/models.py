from enum import Enum
from typing import List, Optional

from pydantic import BaseModel, Field, model_validator


class SchemaVersion(str, Enum):
    AMIG_1_0 = "amig-1.0"
    TUNISIAN_1_0 = "tunisian-1.0"


class SkillLevel(str, Enum):
    BEGINNER = "beginner"
    INTERMEDIATE = "intermediate"
    ADVANCED = "advanced"
    EXPERT = "expert"


class Terminology(str, Enum):
    US = "US"
    UK = "UK"


class Units(str, Enum):
    INCHES = "in"
    CENTIMETERS = "cm"


class ConstructionType(str, Enum):
    SPIRAL = "spiral"
    JOINED = "joined"
    FLAT = "flat"


class AssemblyAction(str, Enum):
    SEW = "sew"
    ATTACH = "attach"
    EMBROIDER = "embroider"
    INSERT = "insert"


class Gauge(BaseModel):
    per_10cm: int = Field(ge=6, le=50, description="Stitches per 10cm, must be between 6-50")


class Meta(BaseModel):
    name: str = Field(min_length=1, max_length=200, description="Pattern name, required, 1-200 chars")
    skill: SkillLevel
    terminology: Terminology
    units: Units
    gauge: Gauge
    hook_mm: float = Field(gt=0, le=25, description="Hook size in mm, must be >0 and <=25")
    yarn_weight: str = Field(min_length=1, max_length=100, description="Yarn weight description, required")


class Construction(BaseModel):
    worked_in: ConstructionType


class Round(BaseModel):
    n: int = Field(ge=1, description="Round number, must be >=1")
    ops: str = Field(min_length=1, max_length=500, description="Operations string, required, 1-500 chars")
    stitch_total: int = Field(ge=0, description="Total stitches after this round, must be >=0")


class Part(BaseModel):
    id: str = Field(
        min_length=1,
        max_length=50,
        pattern=r"^[a-zA-Z0-9_-]+$",
        description="Part ID, alphanumeric + underscore/hyphen only",
    )
    name: str = Field(min_length=1, max_length=100, description="Part name, required")
    start_total: int = Field(ge=1, description="Starting stitch count, must be >=1")
    notes: Optional[str] = Field(None, max_length=1000, description="Optional notes, max 1000 chars")
    rounds: List[Round] = Field(min_length=1, description="Must have at least one round")


class AssemblyStep(BaseModel):
    action: AssemblyAction
    part_id: str = Field(min_length=1, max_length=50, description="Referenced part ID")
    target: str = Field(min_length=1, max_length=200, description="Target description")
    note: str = Field(min_length=1, max_length=500, description="Assembly note")


class Pattern(BaseModel):
    schema_version: SchemaVersion
    meta: Meta
    construction: Construction
    parts: List[Part] = Field(min_length=1, description="Must have at least one part")
    assembly: List[AssemblyStep]

    @model_validator(mode="before")
    @classmethod
    def validate_unique_part_ids(cls, values):
        """Ensure all part IDs are unique."""
        parts = values.get("parts", [])
        if not parts:
            return values

        ids = []
        for part in parts:
            if isinstance(part, dict) and "id" in part:
                part_id = part["id"]
                if part_id in ids:
                    raise ValueError(f"Duplicate part ID found: {part_id}")
                ids.append(part_id)
        return values

    @model_validator(mode="before")
    @classmethod
    def validate_assembly_part_references(cls, values):
        """Ensure all assembly steps reference valid part IDs."""
        parts = values.get("parts", [])
        assembly = values.get("assembly", [])

        if not parts or not assembly:
            return values

        part_ids = {part["id"] for part in parts if isinstance(part, dict) and "id" in part}

        for step in assembly:
            if isinstance(step, dict) and "part_id" in step:
                if step["part_id"] not in part_ids:
                    raise ValueError(f"Assembly step references unknown part ID: {step['part_id']}")

        return values

    @model_validator(mode="before")
    @classmethod
    def validate_no_circular_references(cls, values):
        """Reject sew/attach of a part to itself (embroider/insert on self is valid)."""
        assembly = values.get("assembly", [])
        if not assembly:
            return values

        for step in assembly:
            if isinstance(step, dict):
                action = step.get("action", "")
                part_id = step.get("part_id", "")
                target = step.get("target", "")
                if action in ("sew", "attach") and part_id and target:
                    if part_id.lower() == target.lower():
                        raise ValueError(
                            f"Circular reference: cannot {action} '{part_id}' to itself"
                        )

        return values
