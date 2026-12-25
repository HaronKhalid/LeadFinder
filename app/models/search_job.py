import datetime
import uuid
from sqlalchemy import Column, Integer, String, Float, Text, DateTime, ForeignKey, JSON
from sqlalchemy.orm import relationship
from app.database import Base

class SearchJob(Base):
    __tablename__ = "search_jobs"

    id = Column(String(50), primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id = Column(String(50), nullable=True)

    query = Column(String(255), nullable=False)
    location = Column(String(255), nullable=False)
    radius = Column(Integer, nullable=True)  # km
    limit = Column(Integer, default=50)

    provider = Column(String(50), default="local_scraper")
    status = Column(String(30), default="QUEUED")  # QUEUED, RUNNING, COMPLETED, FAILED, CANCELLED

    total_found = Column(Integer, default=0)
    processed = Column(Integer, default=0)
    duplicates = Column(Integer, default=0)
    failed = Column(Integer, default=0)
    progress_pct = Column(Float, default=0.0)

    current_action = Column(String(255), nullable=True)
    error_message = Column(Text, nullable=True)
    logs = Column(JSON, default=list)

    started_at = Column(DateTime, nullable=True)
    completed_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=datetime.datetime.utcnow)

    results = relationship("SearchJobResult", back_populates="search_job", cascade="all, delete-orphan")


class SearchJobResult(Base):
    __tablename__ = "search_job_results"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    search_job_id = Column(String(50), ForeignKey("search_jobs.id", ondelete="CASCADE"), nullable=False)
    business_id = Column(Integer, ForeignKey("businesses.id", ondelete="CASCADE"), nullable=False)
    rank = Column(Integer, default=0)

    search_job = relationship("SearchJob", back_populates="results")
    business = relationship("Business", back_populates="search_job_results")
