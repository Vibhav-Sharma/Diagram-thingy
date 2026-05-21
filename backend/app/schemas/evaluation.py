"""
Pydantic models for API request/response validation.

Defines the evaluation response format matching the project specification.
"""

from __future__ import annotations

import datetime

from pydantic import BaseModel, Field

from app.schemas.diagram import DiagramGraph


class EvaluationSummary(BaseModel):
    """Teacher-style presentation evaluation summary."""

    diagram_structure: str = Field(
        "",
        description="Assessment of the anatomical layout and structure of the diagram",
    )
    labeling: str = Field(
        "",
        description="Assessment of how accurately the diagram has been labeled",
    )
    neatness: str = Field(
        "",
        description="Assessment of handwriting and line clarity",
    )
    cleanliness: str = Field(
        "",
        description="Assessment of visual noise and stray marks",
    )
    proportions: str = Field(
        "",
        description="Assessment of size balance and orientation",
    )
    comments: list[str] = Field(
        default_factory=list,
        description="Short summary comments for the student",
    )


class IncorrectLabel(BaseModel):
    """A label that was detected but assigned to the wrong component."""

    predicted: str = Field(..., description="What the student wrote / where it was placed")
    actual: str = Field(..., description="What the correct label should be")
    details: str = Field("", description="Explanation of the error")


class ScoreBreakdownItem(BaseModel):
    """Individual scoring component with weight and earned points."""

    component: str = Field(..., description="Name of the scored component")
    weight: float = Field(..., description="Maximum points for this component")
    earned: float = Field(..., description="Points actually earned")
    status: str = Field(
        ...,
        description="Status: 'correct', 'incorrect', 'missing', 'partial'",
    )
    note: str = Field("", description="Additional detail")


class StructuralCheck(BaseModel):
    """Result of a structural correctness check."""

    check: str = Field(..., description="Check identifier")
    description: str = Field(..., description="Human-readable description")
    passed: bool = Field(..., description="Whether the check passed")
    weight: float = Field(0.0, description="Points for this check")
    earned: float = Field(0.0, description="Points earned")


class EvaluationResponse(BaseModel):
    """
    Complete evaluation result returned by the API.

    This is the primary output of the evaluation pipeline,
    containing all detected data, scoring, and feedback.
    """

    # --- Detection Results ---
    detected_labels: list[str] = Field(
        default_factory=list,
        description="Labels successfully identified in the diagram",
    )
    missing_labels: list[str] = Field(
        default_factory=list,
        description="Required labels not found in the diagram",
    )
    incorrect_labels: list[IncorrectLabel] = Field(
        default_factory=list,
        description="Labels detected but placed incorrectly or misidentified",
    )

    # --- Structured Graph ---
    detected_graph: DiagramGraph = Field(
        default_factory=DiagramGraph,
        description="Full structured graph representation",
    )

    # --- Scoring ---
    score: float = Field(0.0, description="Total score achieved")
    max_score: float = Field(0.0, description="Maximum possible score")
    percentage: float = Field(0.0, description="Score as percentage")
    grade: str = Field("", description="Letter/word grade")

    # --- Detailed Breakdown ---
    score_breakdown: list[ScoreBreakdownItem] = Field(
        default_factory=list,
        description="Per-component scoring breakdown",
    )
    structural_checks: list[StructuralCheck] = Field(
        default_factory=list,
        description="Structural correctness check results",
    )

    # --- Feedback ---
    feedback: list[str] = Field(
        default_factory=list,
        description="Human-readable feedback messages",
    )
    accuracy: str = Field(
        "",
        description="High-level accuracy assessment of the diagram",
    )
    evaluation_summary: EvaluationSummary = Field(
        default_factory=EvaluationSummary,
        description="Teacher-style summary of diagram presentation",
    )

    # --- Metadata ---
    evaluation_id: str = Field("", description="Unique evaluation ID")
    diagram_type: str = Field("human_heart", description="Type of diagram evaluated")
    filename: str = Field("", description="Original uploaded filename")


class EvaluationJobCreateResponse(BaseModel):
    """Response returned when a background evaluation job starts."""

    job_id: str = Field(..., description="ID for polling evaluation job status")
    status: str = Field(..., description="Current job status")
    message: str = Field(..., description="Human-readable confirmation message")


class EvaluationJobStatusResponse(BaseModel):
    """Status payload for a background evaluation job."""

    job_id: str = Field(..., description="Evaluation job identifier")
    status: str = Field(..., description="Job status: pending, running, completed, failed")
    error_message: str | None = Field(
        None,
        description="Error message when evaluation fails",
    )
    result: EvaluationResponse | None = Field(
        None,
        description="Completed evaluation result when available",
    )
    created_at: datetime.datetime = Field(
        default_factory=datetime.datetime.utcnow,
        description="Job creation timestamp",
    )
    updated_at: datetime.datetime | None = Field(
        None,
        description="Last time the job status was updated",
    )


class HealthResponse(BaseModel):
    """Health check endpoint response."""

    status: str = "ok"
    version: str = "0.1.0"
    services: dict[str, bool] = Field(
        default_factory=dict,
        description="Status of individual services",
    )


class SchemaInfoResponse(BaseModel):
    """Information about an available answer schema."""

    diagram_type: str
    version: str
    total_labels: int
    max_score: float
    required_labels: list[str]
