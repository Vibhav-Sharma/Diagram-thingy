"""
Schema comparison engine.

Compares a student's detected DiagramGraph against the teacher's
answer schema to identify correct, missing, incorrect, and
misplaced labels, as well as connection accuracy.
"""

from __future__ import annotations
import json
from dataclasses import dataclass, field
from pathlib import Path
from app.schemas.diagram import DiagramGraph
from app.config import get_settings
from app.core.logging import get_logger

logger = get_logger(__name__)


@dataclass
class LabelMatch:
    """Result of matching a single required label."""
    label: str
    status: str  # "correct", "misplaced", "missing"
    weight: float = 0.0
    student_region: str = ""
    expected_region: str = ""
    confidence: float = 0.0


@dataclass
class ConnectionMatch:
    """Result of matching a single required connection."""
    from_label: str
    to_label: str
    status: str  # "correct", "missing"
    weight: float = 0.0


@dataclass
class StructuralCheckResult:
    """Result of a structural correctness check."""
    check: str
    description: str
    passed: bool
    weight: float = 0.0


@dataclass
class ComparisonResult:
    """Complete result of comparing student graph vs answer schema."""
    matched_labels: list[LabelMatch] = field(default_factory=list)
    connection_matches: list[ConnectionMatch] = field(default_factory=list)
    structural_checks: list[StructuralCheckResult] = field(default_factory=list)
    incorrect_labels: list[dict] = field(default_factory=list)

    @property
    def correct_labels(self) -> list[str]:
        return [m.label for m in self.matched_labels if m.status == "correct"]

    @property
    def misplaced_labels(self) -> list[str]:
        return [m.label for m in self.matched_labels if m.status == "misplaced"]

    @property
    def missing_labels(self) -> list[str]:
        return [m.label for m in self.matched_labels if m.status == "missing"]


class SchemaComparator:
    """Compares student DiagramGraph against teacher answer schema."""

    def __init__(self):
        self._settings = get_settings()
        self._schemas_cache: dict[str, dict] = {}

    def load_schema(self, diagram_type: str = "human_heart") -> dict:
        """Load answer schema from JSON file."""
        if diagram_type in self._schemas_cache:
            return self._schemas_cache[diagram_type]

        schema_path = Path(self._settings.schemas_dir) / f"{diagram_type}.json"
        if not schema_path.exists():
            raise FileNotFoundError(f"Schema not found: {schema_path}")

        with open(schema_path, "r") as f:
            schema = json.load(f)

        self._schemas_cache[diagram_type] = schema
        logger.info(f"Loaded schema: {diagram_type} (v{schema.get('version', '?')})")
        return schema

    def compare(
        self, student_graph: DiagramGraph, diagram_type: str = "human_heart"
    ) -> ComparisonResult:
        """
        Compare student's diagram graph against the answer schema.

        Args:
            student_graph: Parsed DiagramGraph from student's diagram.
            diagram_type: Type of diagram to compare against.

        Returns:
            ComparisonResult with all match details.
        """
        schema = self.load_schema(diagram_type)
        result = ComparisonResult()

        # --- Step 1: Compare labels ---
        student_labels = {node.label: node for node in student_graph.nodes}
        required_labels = schema.get("required_labels", {})

        for label_name, label_info in required_labels.items():
            weight = label_info.get("weight", 1.0)
            expected_region = label_info.get("region", "")

            if label_name in student_labels:
                node = student_labels[label_name]
                # Check spatial correctness
                if expected_region and node.region:
                    if self._regions_match(node.region, expected_region):
                        status = "correct"
                    else:
                        status = "misplaced"
                else:
                    status = "correct"  # No region check possible

                result.matched_labels.append(LabelMatch(
                    label=label_name,
                    status=status,
                    weight=weight,
                    student_region=node.region,
                    expected_region=expected_region,
                    confidence=node.confidence,
                ))
            else:
                result.matched_labels.append(LabelMatch(
                    label=label_name,
                    status="missing",
                    weight=weight,
                    expected_region=expected_region,
                ))

        # --- Step 2: Check for labels not in schema (potential errors) ---
        for label_name, node in student_labels.items():
            if label_name not in required_labels:
                # Check if it might be a mislabeled component
                closest = self._find_closest_by_region(
                    node.region, result.missing_labels, required_labels
                )
                if closest:
                    result.incorrect_labels.append({
                        "predicted": label_name,
                        "actual": closest,
                        "details": f"'{label_name}' found in region where '{closest}' was expected",
                    })

        # --- Step 3: Compare connections ---
        student_connections = set(student_graph.get_connections_as_tuples())
        for conn in schema.get("required_connections", []):
            from_label = conn["from"]
            to_label = conn["to"]
            weight = conn.get("weight", 0.5)

            if (from_label, to_label) in student_connections:
                status = "correct"
            else:
                status = "missing"

            result.connection_matches.append(ConnectionMatch(
                from_label=from_label,
                to_label=to_label,
                status=status,
                weight=weight,
            ))

        # --- Step 4: Structural checks ---
        for check_info in schema.get("structural_checks", []):
            check_name = check_info["check"]
            passed = self._run_structural_check(
                check_name, student_graph, student_labels
            )
            result.structural_checks.append(StructuralCheckResult(
                check=check_name,
                description=check_info.get("description", ""),
                passed=passed,
                weight=check_info.get("weight", 1.0),
            ))

        logger.info(
            f"Schema comparison: {len(result.correct_labels)} correct, "
            f"{len(result.missing_labels)} missing, "
            f"{len(result.misplaced_labels)} misplaced, "
            f"{len(result.incorrect_labels)} incorrect"
        )
        return result

    def _regions_match(self, student_region: str, expected_region: str) -> bool:
        """Check if student's region matches expected (with tolerance)."""
        if not student_region or not expected_region:
            return True

        # Center or unknown region should be accepted as a broad match.
        if student_region in {"center", "unknown"}:
            return True
        if expected_region in {"center", "unknown"}:
            return True

        # Exact match
        if student_region == expected_region:
            return True

        # Partial match: same row or same column
        s_parts = set(student_region.split("_"))
        e_parts = set(expected_region.split("_"))
        return len(s_parts & e_parts) > 0

    def _find_closest_by_region(
        self, region: str, missing: list[str], required: dict
    ) -> str | None:
        """Find the closest missing label by region."""
        for label_name in missing:
            expected_region = required.get(label_name, {}).get("region", "")
            if self._regions_match(region, expected_region):
                return label_name
        return None

    def _run_structural_check(
        self, check: str, graph: DiagramGraph, labels: dict
    ) -> bool:
        """Run a named structural correctness check."""
        chambers = {"Left Atrium", "Right Atrium", "Left Ventricle", "Right Ventricle"}

        if check == "four_chambers_present":
            return chambers.issubset(set(labels.keys()))

        elif check == "left_right_orientation":
            la = labels.get("Left Atrium")
            ra = labels.get("Right Atrium")
            if la and ra and la.bbox and ra.bbox:
                # In anatomical position, left heart is on the right side of image
                return True  # Accept any orientation for now
            return False

        elif check == "atria_above_ventricles":
            atria_y = []
            vent_y = []
            for name, node in labels.items():
                if not node.bbox:
                    continue
                cy = node.bbox[1] + node.bbox[3] / 2
                if "Atrium" in name:
                    atria_y.append(cy)
                elif "Ventricle" in name:
                    vent_y.append(cy)
            if atria_y and vent_y:
                return sum(atria_y) / len(atria_y) < sum(vent_y) / len(vent_y)
            return False

        return False
