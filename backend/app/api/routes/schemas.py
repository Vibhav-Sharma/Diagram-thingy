"""
Schema information endpoints.

GET /api/v1/schemas — list available answer schemas
GET /api/v1/schemas/{diagram_type} — get specific schema details
"""

import json
from pathlib import Path

from fastapi import APIRouter, HTTPException

from app.config import get_settings
from app.schemas.evaluation import SchemaInfoResponse

router = APIRouter()


@router.get(
    "/schemas",
    response_model=list[SchemaInfoResponse],
    summary="List available answer schemas",
)
async def list_schemas() -> list[SchemaInfoResponse]:
    """Return information about all available answer schemas."""
    settings = get_settings()
    schemas_dir = Path(settings.schemas_dir)

    if not schemas_dir.exists():
        return []

    results = []
    for schema_file in schemas_dir.glob("*.json"):
        try:
            with open(schema_file, "r") as f:
                schema = json.load(f)
            results.append(SchemaInfoResponse(
                diagram_type=schema.get("diagram_type", schema_file.stem),
                version=schema.get("version", "unknown"),
                total_labels=len(schema.get("required_labels", {})),
                max_score=schema.get("max_score", 0),
                required_labels=list(schema.get("required_labels", {}).keys()),
            ))
        except (json.JSONDecodeError, KeyError):
            continue

    return results


@router.get(
    "/schemas/{diagram_type}",
    summary="Get schema details",
)
async def get_schema(diagram_type: str) -> dict:
    """Return the full answer schema for a diagram type."""
    settings = get_settings()
    schema_path = Path(settings.schemas_dir) / f"{diagram_type}.json"

    if not schema_path.exists():
        raise HTTPException(
            status_code=404,
            detail=f"Schema not found: {diagram_type}",
        )

    with open(schema_path, "r") as f:
        return json.load(f)
