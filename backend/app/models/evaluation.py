"""
Database model for storing evaluation records.
"""

import datetime
import uuid

from sqlalchemy import Column, DateTime, Float, Integer, String, Text
from sqlalchemy.types import TypeDecorator
import json

from app.db.base import Base


class JSONType(TypeDecorator):
    """
    Custom SQLAlchemy type that stores Python dicts/lists as JSON strings.

    Works with both SQLite and PostgreSQL.
    """

    impl = Text
    cache_ok = True

    def process_bind_param(self, value, dialect):
        if value is not None:
            return json.dumps(value)
        return None

    def process_result_value(self, value, dialect):
        if value is not None:
            return json.loads(value)
        return None


class EvaluationRecord(Base):
    """
    Stores the result of a single diagram evaluation.

    Attributes:
        id: Unique evaluation identifier (UUID).
        filename: Original uploaded filename.
        file_path: Server-side path to the stored image.
        diagram_type: Type of diagram evaluated (e.g., 'human_heart').
        detected_labels: JSON list of labels found by OCR.
        missing_labels: JSON list of labels not found.
        incorrect_labels: JSON list of mislabeled items.
        detected_graph: Full structured graph JSON from diagram parser.
        score: Achieved score.
        max_score: Maximum possible score.
        feedback: JSON list of feedback strings.
        full_result: Complete evaluation response JSON.
        created_at: Timestamp of evaluation.
    """

    __tablename__ = "evaluations"

    id = Column(
        String(36),
        primary_key=True,
        default=lambda: str(uuid.uuid4()),
    )
    filename = Column(String(255), nullable=False)
    file_path = Column(String(512), nullable=False)
    diagram_type = Column(String(100), nullable=False, default="human_heart")
    detected_labels = Column(JSONType, default=list)
    missing_labels = Column(JSONType, default=list)
    incorrect_labels = Column(JSONType, default=list)
    detected_graph = Column(JSONType, default=dict)
    score = Column(Float, nullable=False, default=0.0)
    max_score = Column(Float, nullable=False, default=0.0)
    feedback = Column(JSONType, default=list)
    full_result = Column(JSONType, default=dict)
    created_at = Column(
        DateTime,
        nullable=False,
        default=datetime.datetime.utcnow,
    )

    def __repr__(self) -> str:
        return (
            f"<EvaluationRecord(id={self.id}, "
            f"filename={self.filename}, "
            f"score={self.score}/{self.max_score})>"
        )
