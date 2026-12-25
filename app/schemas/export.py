from pydantic import BaseModel
from typing import Optional, List
from datetime import datetime

class ExportRequest(BaseModel):
    format: str = "csv"  # csv, xlsx, json
    search_job_id: Optional[str] = None
    priority: Optional[str] = None  # HOT, HIGH, etc.
    no_website_only: bool = False
    has_email_only: bool = False
    business_ids: Optional[List[int]] = None

class ExportResponse(BaseModel):
    export_id: str
    format: str
    filename: str
    total_records: int
    download_url: str
    created_at: datetime
