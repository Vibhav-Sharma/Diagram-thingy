"""
Database model for background evaluation jobs.
"""

import datetime
import uuid

from sqlalchemy import Column, DateTime, String, Text

from app.db.base import Base
from app.models.evaluation import JSONType


class EvaluationJob(Base):
    """
    Tracks asynchronous evaluation jobs for uploaded diagrams.
    """

    __tablename__ = "evaluation_jobs"

    id = Column(
        String(36),
        primary_key=True,
        default=lambda: str(uuid.uuid4()),
    )
    filename = Column(String(255), nullable=False)
    file_path = Column(String(512), nullable=False)
    diagram_type = Column(String(100), nullable=False, default="human_heart")
    status = Column(String(32), nullable=False, default="pending")
    error_message = Column(Text, nullable=True)
    result = Column(JSONType, default=dict)
    created_at = Column(DateTime, nullable=False, default=datetime.datetime.utcnow)
    updated_at = Column(DateTime, nullable=True)

    def __repr__(self) -> str:
        return (
            f"<EvaluationJob(id={self.id}, status={self.status}, "
            f"filename={self.filename})>"
        )
