from functools import lru_cache
from pathlib import Path
from typing import Dict
import json

SCHEMA_FILES: Dict[str, str] = {
    "amig-1.0": "amig-1.0.json",
    "tunisian-1.0": "tunisian-1.0.json",
}

SCHEMA_BASE_PATH = Path(__file__).resolve().parent / "schemas"


class SchemaNotFoundError(Exception):
    """Raised when a requested pattern schema version cannot be loaded."""


@lru_cache(maxsize=8)
def load_schema(schema_version: str) -> Dict:
    if schema_version not in SCHEMA_FILES:
        raise SchemaNotFoundError(f"Unsupported schema version: {schema_version}")

    schema_path = SCHEMA_BASE_PATH / SCHEMA_FILES[schema_version]
    if not schema_path.exists():
        raise SchemaNotFoundError(
            f"Schema file missing for version {schema_version}: {schema_path}"
        )

    with schema_path.open("r", encoding="utf-8") as handle:
        return json.load(handle)
