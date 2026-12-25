from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any
from datetime import datetime

class ContactSchema(BaseModel):
    id: Optional[int] = None
    type: str
    value: str
    source: Optional[str] = None
    verified: bool = False

    class Config:
        from_attributes = True

class SocialProfileSchema(BaseModel):
    id: Optional[int] = None
    platform: str
    url: str

    class Config:
        from_attributes = True

class WebsiteSchema(BaseModel):
    id: Optional[int] = None
    domain: str
    is_reachable: bool = True
    has_ssl: bool = True
    has_mobile_viewport: bool = True
    detected_cms: Optional[str] = None
    title: Optional[str] = None
    meta_description: Optional[str] = None
    has_contact_form: bool = False
    has_booking_system: bool = False
    crawled_pages_count: int = 0
    crawled_urls: Optional[List[str]] = []
    analyzed_at: Optional[datetime] = None

    class Config:
        from_attributes = True

class LeadScoreSchema(BaseModel):
    id: Optional[int] = None
    overall_score: int
    priority: str
    website_opportunity: int
    business_strength: int
    contactability_score: int
    digital_presence_score: int
    score_reasons: Optional[List[str]] = []
    pitch_angles: Optional[List[str]] = []
    calculated_at: Optional[datetime] = None

    class Config:
        from_attributes = True

class BusinessBase(BaseModel):
    name: str
    category: Optional[str] = None
    subcategory: Optional[str] = None
    description: Optional[str] = None
    address: Optional[str] = None
    city: Optional[str] = None
    state: Optional[str] = None
    country: Optional[str] = None
    postal_code: Optional[str] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    phone: Optional[str] = None
    website: Optional[str] = None
    email: Optional[str] = None
    email_source: Optional[str] = None
    google_maps_url: Optional[str] = None
    google_place_id: Optional[str] = None
    rating: Optional[float] = None
    review_count: int = 0
    opening_hours: Optional[Any] = None

class BusinessResponse(BusinessBase):
    id: int
    created_at: datetime
    updated_at: datetime
    lead_score: Optional[LeadScoreSchema] = None
    social_profiles: List[SocialProfileSchema] = []
    contacts: List[ContactSchema] = []
    website_info: Optional[WebsiteSchema] = None

    class Config:
        from_attributes = True

class BusinessDetailResponse(BusinessResponse):
    pass
