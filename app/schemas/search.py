from pydantic import BaseModel, Field
from typing import Optional, List, Any
from datetime import datetime
from app.schemas.business import BusinessResponse

class SearchRequest(BaseModel):
    query: str = Field(..., description="Business category or niche, e.g. 'Dentists'")
    location: str = Field(..., description="City or geographic region, e.g. 'Islamabad'")
    radius: Optional[int] = Field(25, description="Search radius in kilometers")
    limit: int = Field(50, ge=1, le=5000, description="Target number of leads to discover (supports manual count or Max)")
    provider: Optional[str] = Field("local_scraper", description="Provider: local_scraper or mock")
    
    expand_queries: bool = True  # Generate synonym/variation queries

class SearchJobResponse(BaseModel):
    id: str
    query: str
    location: str
    radius: Optional[int] = None
    limit: int
    provider: str
    status: str
    total_found: int
    processed: int
    duplicates: int
    failed: int
    progress_pct: float
    current_action: Optional[str] = None
    error_message: Optional[str] = None
    logs: List[str] = []
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    created_at: datetime

    class Config:
        from_attributes = True

class SearchJobDetailResponse(SearchJobResponse):
    results: List[BusinessResponse] = []
