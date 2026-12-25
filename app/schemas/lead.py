from pydantic import BaseModel
from typing import Optional, List, Dict, Any
from app.schemas.business import BusinessResponse

class LeadFilterParams(BaseModel):
    category: Optional[str] = None
    location: Optional[str] = None
    priority: Optional[str] = None  # HOT, HIGH, MEDIUM, LOW
    has_website: Optional[bool] = None
    has_phone: Optional[bool] = None
    has_email: Optional[bool] = None
    min_rating: Optional[float] = None
    min_reviews: Optional[int] = None
    min_score: Optional[int] = None
    search: Optional[str] = None  # Text search on business name / address
    skip: int = 0
    limit: int = 50
    sort_by: Optional[str] = "score"  # score, rating, reviews, name, date
    sort_order: Optional[str] = "desc"

class LeadStatsResponse(BaseModel):
    total_businesses: int
    hot_leads: int
    high_leads: int
    medium_leads: int
    low_leads: int
    no_website_count: int
    emails_found_count: int
    phones_found_count: int
    avg_score: float
    total_searches: int
