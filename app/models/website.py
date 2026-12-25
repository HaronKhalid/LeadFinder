import datetime
from sqlalchemy import Column, Integer, String, Boolean, Text, DateTime, ForeignKey, JSON
from sqlalchemy.orm import relationship
from app.database import Base

class Website(Base):
    __tablename__ = "websites"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    business_id = Column(Integer, ForeignKey("businesses.id", ondelete="CASCADE"), unique=True, nullable=False)

    domain = Column(String(255), nullable=False)
    is_reachable = Column(Boolean, default=True)
    has_ssl = Column(Boolean, default=True)
    has_mobile_viewport = Column(Boolean, default=True)
    detected_cms = Column(String(100), nullable=True)  # WordPress, Shopify, Wix, Webflow, Custom, etc.

    title = Column(String(500), nullable=True)
    meta_description = Column(Text, nullable=True)
    has_contact_form = Column(Boolean, default=False)
    has_booking_system = Column(Boolean, default=False)

    crawled_pages_count = Column(Integer, default=0)
    crawled_urls = Column(JSON, default=list)
    analyzed_at = Column(DateTime, default=datetime.datetime.utcnow)

    business = relationship("Business", back_populates="website_info")


class Contact(Base):
    __tablename__ = "contacts"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    business_id = Column(Integer, ForeignKey("businesses.id", ondelete="CASCADE"), nullable=False)

    type = Column(String(50), nullable=False)  # email, phone, whatsapp
    value = Column(String(255), nullable=False)
    source = Column(String(255), nullable=True)  # maps, website/contact, website/footer, etc.
    verified = Column(Boolean, default=False)

    business = relationship("Business", back_populates="contacts")


class SocialProfile(Base):
    __tablename__ = "social_profiles"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    business_id = Column(Integer, ForeignKey("businesses.id", ondelete="CASCADE"), nullable=False)

    platform = Column(String(50), nullable=False)  # facebook, instagram, linkedin, twitter, youtube, tiktok
    url = Column(Text, nullable=False)

    business = relationship("Business", back_populates="social_profiles")
