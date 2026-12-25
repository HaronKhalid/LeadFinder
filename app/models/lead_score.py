import datetime
from sqlalchemy import Column, Integer, String, DateTime, ForeignKey, JSON
from sqlalchemy.orm import relationship
from app.database import Base

class LeadScore(Base):
    __tablename__ = "lead_scores"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    business_id = Column(Integer, ForeignKey("businesses.id", ondelete="CASCADE"), unique=True, nullable=False)

    overall_score = Column(Integer, nullable=False, default=0)  # 0 to 100
    priority = Column(String(20), nullable=False, default="LOW")  # HOT, HIGH, MEDIUM, LOW

    website_opportunity = Column(Integer, default=0)
    business_strength = Column(Integer, default=0)
    contactability_score = Column(Integer, default=0)
    digital_presence_score = Column(Integer, default=0)

    score_reasons = Column(JSON, default=list)
    pitch_angles = Column(JSON, default=list)

    calculated_at = Column(DateTime, default=datetime.datetime.utcnow)

    business = relationship("Business", back_populates="lead_score")
