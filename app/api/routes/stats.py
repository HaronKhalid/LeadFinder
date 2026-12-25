from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from sqlalchemy import func, or_, desc

from app.database import get_db
from app.models.business import Business
from app.models.lead_score import LeadScore
from app.models.search_job import SearchJob
from app.schemas.lead import LeadStatsResponse

router = APIRouter(prefix="/stats", tags=["Stats"])

@router.get("", response_model=LeadStatsResponse)
def get_dashboard_stats(include_mock: bool = False, db: Session = Depends(get_db)):
    """
    Returns aggregated metrics for the dashboard summary header (Section 24).
    """
    # Count the same set of businesses the leads table shows
    visible = []
    if not include_mock:
        visible.append(or_(
            Business.google_place_id.is_(None),
            ~Business.google_place_id.like("mock_%"),
        ))

    def count_businesses(*conditions) -> int:
        return db.query(func.count(Business.id)).filter(*visible, *conditions).scalar() or 0

    total = count_businesses()
    no_website = count_businesses(or_(Business.website.is_(None), Business.website == ""))
    emails_found = count_businesses(Business.email.isnot(None), Business.email != "")
    phones_found = count_businesses(Business.phone.isnot(None), Business.phone != "")

    scores = db.query(LeadScore).join(Business, Business.id == LeadScore.business_id).filter(*visible)
    by_priority = dict(
        scores.with_entities(LeadScore.priority, func.count(LeadScore.id)).group_by(LeadScore.priority).all()
    )
    hot = by_priority.get("HOT", 0)
    high = by_priority.get("HIGH", 0)
    med = by_priority.get("MEDIUM", 0)
    low = by_priority.get("LOW", 0)

    avg_score = scores.with_entities(func.avg(LeadScore.overall_score)).scalar() or 0.0
    total_searches = db.query(func.count(SearchJob.id)).scalar() or 0

    return LeadStatsResponse(
        total_businesses=total,
        hot_leads=hot,
        high_leads=high,
        medium_leads=med,
        low_leads=low,
        no_website_count=no_website,
        emails_found_count=emails_found,
        phones_found_count=phones_found,
        avg_score=round(float(avg_score), 1),
        total_searches=total_searches,
    )
