import datetime
from sqlalchemy import Column, Integer, String, Float, Text, DateTime, ForeignKey, JSON
from sqlalchemy.orm import relationship
from app.database import Base

class Business(Base):
    __tablename__ = "businesses"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    name = Column(String(255), nullable=False, index=True)
    description = Column(Text, nullable=True)
    category = Column(String(100), nullable=True, index=True)
    subcategory = Column(String(100), nullable=True)

    address = Column(String(500), nullable=True)
    city = Column(String(100), nullable=True, index=True)
    state = Column(String(100), nullable=True)
    country = Column(String(100), nullable=True)
    postal_code = Column(String(50), nullable=True)

    latitude = Column(Float, nullable=True)
    longitude = Column(Float, nullable=True)

    phone = Column(String(100), nullable=True, index=True)
    website = Column(String(500), nullable=True, index=True)
    email = Column(String(255), nullable=True, index=True)
    email_source = Column(String(100), nullable=True)

    google_maps_url = Column(Text, nullable=True)
    google_place_id = Column(String(255), nullable=True, index=True)

    rating = Column(Float, nullable=True)
    review_count = Column(Integer, default=0)
    opening_hours = Column(JSON, nullable=True)

    created_at = Column(DateTime, default=datetime.datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.datetime.utcnow, onupdate=datetime.datetime.utcnow)

    # Relationships
    sources = relationship("BusinessSource", back_populates="business", cascade="all, delete-orphan")
    search_job_results = relationship("SearchJobResult", back_populates="business", cascade="all, delete-orphan")
    website_info = relationship("Website", back_populates="business", uselist=False, cascade="all, delete-orphan")
    contacts = relationship("Contact", back_populates="business", cascade="all, delete-orphan")
    social_profiles = relationship("SocialProfile", back_populates="business", cascade="all, delete-orphan")
    lead_score = relationship("LeadScore", back_populates="business", uselist=False, cascade="all, delete-orphan")


class BusinessSource(Base):
    __tablename__ = "business_sources"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    business_id = Column(Integer, ForeignKey("businesses.id", ondelete="CASCADE"), nullable=False)

    provider = Column(String(50), nullable=False)  # open_source_scraper, apify, etc.
    provider_business_id = Column(String(255), nullable=True)
    source_url = Column(Text, nullable=True)

    # Section 8: Raw Data Preservation
    raw_data = Column(JSON, nullable=True)

    first_seen_at = Column(DateTime, default=datetime.datetime.utcnow)
    last_seen_at = Column(DateTime, default=datetime.datetime.utcnow)

    business = relationship("Business", back_populates="sources")
