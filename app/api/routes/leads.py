from typing import List, Optional
from fastapi import APIRouter, Depends, Query, HTTPException
from sqlalchemy.orm import Session, selectinload
from sqlalchemy import desc, asc, or_

from app.database import get_db
from app.models.business import Business, BusinessSource
from app.models.lead_score import LeadScore
from app.models.search_job import SearchJob, SearchJobResult
from app.models.website import Website, Contact, SocialProfile
from app.schemas.business import BusinessResponse

router = APIRouter(prefix="/leads", tags=["Leads"])

@router.get("", response_model=List[BusinessResponse])
def get_prioritized_leads(
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=5000),
    priority: Optional[str] = None,  # HOT, HIGH, MEDIUM, LOW
    min_score: Optional[int] = None,
    category: Optional[str] = None,
    city: Optional[str] = None,
    no_website: Optional[bool] = None,
    has_email: Optional[bool] = None,
    has_phone: Optional[bool] = None,
    search: Optional[str] = None,
    include_mock: bool = False,
    sort_by: Optional[str] = "score",  # score, rating, reviews, name, date
    sort_order: Optional[str] = "desc",
    db: Session = Depends(get_db)
):
    """
    Retrieve prioritized leads ranked by lead opportunity score (Section 19).
    Excludes mock data by default so real scraping results are clean.
    """
    query = db.query(Business).outerjoin(LeadScore, Business.id == LeadScore.business_id).options(
        selectinload(Business.lead_score),
        selectinload(Business.social_profiles),
        selectinload(Business.contacts),
        selectinload(Business.website_info),
    )

    # By default, exclude mock businesses
    if not include_mock:
        query = query.filter(
            or_(
                Business.google_place_id.is_(None),
                ~Business.google_place_id.like("mock_%")
            )
        )

    if priority:
        query = query.filter(LeadScore.priority == priority.upper())
    if min_score is not None:
        query = query.filter(LeadScore.overall_score >= min_score)
    if category:
        query = query.filter(Business.category.ilike(f"%{category}%"))
    if city:
        query = query.filter(Business.city.ilike(f"%{city}%"))
    if no_website is True:
        query = query.filter(or_(Business.website.is_(None), Business.website == ""))
    elif no_website is False:
        query = query.filter(Business.website.isnot(None), Business.website != "")
    if has_email is True:
        query = query.filter(Business.email.isnot(None), Business.email != "")
    if has_phone is True:
        query = query.filter(Business.phone.isnot(None), Business.phone != "")
    if search:
        s = f"%{search}%"
        query = query.filter(or_(
            Business.name.ilike(s),
            Business.address.ilike(s),
            Business.category.ilike(s)
        ))

    # Sorting
    if sort_by == "rating":
        order_col = Business.rating
    elif sort_by == "reviews":
        order_col = Business.review_count
    elif sort_by == "name":
        order_col = Business.name
    elif sort_by == "date":
        order_col = Business.created_at
    else:  # Default sort by lead score
        order_col = LeadScore.overall_score

    if sort_order == "asc":
        query = query.order_by(asc(order_col))
    else:
        query = query.order_by(desc(order_col))

    return query.offset(skip).limit(limit).all()

@router.delete("/mock")
def delete_mock_data(db: Session = Depends(get_db)):
    """
    Deletes all mock records from the database.
    """
    mock_businesses = db.query(Business).filter(
        Business.google_place_id.like("mock_%")
    ).all()

    count = len(mock_businesses)
    for b in mock_businesses:
        db.delete(b)

    # Also clean mock jobs
    db.query(SearchJob).filter(SearchJob.provider == "mock").delete()
    db.commit()

    return {"message": f"Successfully deleted {count} mock businesses", "deleted_count": count}

@router.post("/clear")
@router.delete("/all")
def clear_all_leads(db: Session = Depends(get_db)):
    """
    Deletes all business records and search results for a fresh start.
    """
    count = db.query(Business).count()
    db.query(SearchJobResult).delete()
    db.query(Contact).delete()
    db.query(SocialProfile).delete()
    db.query(Website).delete()
    db.query(LeadScore).delete()
    db.query(BusinessSource).delete()
    db.query(Business).delete()
    db.query(SearchJob).delete()
    db.commit()

    return {"message": f"Successfully cleared all {count} businesses", "deleted_count": count}

@router.get("/{business_id}", response_model=BusinessResponse)
def get_lead(business_id: int, db: Session = Depends(get_db)):
    biz = db.query(Business).filter(Business.id == business_id).first()
    if not biz:
        raise HTTPException(status_code=404, detail="Lead not found")
    return biz
