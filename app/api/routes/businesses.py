from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from sqlalchemy import desc, asc, or_

from app.database import get_db
from app.models.business import Business
from app.models.lead_score import LeadScore
from app.schemas.business import BusinessResponse, BusinessDetailResponse
from app.services.enrichment.website_crawler import WebsiteCrawler
from app.services.scoring.lead_scorer import LeadScorer

router = APIRouter(prefix="/businesses", tags=["Businesses"])

@router.get("", response_model=List[BusinessResponse])
def get_businesses(
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    category: Optional[str] = None,
    city: Optional[str] = None,
    has_website: Optional[bool] = None,
    has_phone: Optional[bool] = None,
    has_email: Optional[bool] = None,
    min_rating: Optional[float] = None,
    min_reviews: Optional[int] = None,
    search: Optional[str] = None,
    sort_by: Optional[str] = "created_at",
    sort_order: Optional[str] = "desc",
    db: Session = Depends(get_db)
):
    query = db.query(Business)

    if category:
        query = query.filter(Business.category.ilike(f"%{category}%"))
    if city:
        query = query.filter(Business.city.ilike(f"%{city}%"))
    if has_website is True:
        query = query.filter(Business.website.isnot(None), Business.website != "")
    elif has_website is False:
        query = query.filter(or_(Business.website.is_(None), Business.website == ""))
    if has_phone is True:
        query = query.filter(Business.phone.isnot(None), Business.phone != "")
    if has_email is True:
        query = query.filter(Business.email.isnot(None), Business.email != "")
    if min_rating:
        query = query.filter(Business.rating >= min_rating)
    if min_reviews:
        query = query.filter(Business.review_count >= min_reviews)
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
    else:
        order_col = Business.created_at

    if sort_order == "asc":
        query = query.order_by(asc(order_col))
    else:
        query = query.order_by(desc(order_col))

    return query.offset(skip).limit(limit).all()

@router.get("/{business_id}", response_model=BusinessDetailResponse)
def get_business(business_id: int, db: Session = Depends(get_db)):
    biz = db.query(Business).filter(Business.id == business_id).first()
    if not biz:
        raise HTTPException(status_code=404, detail="Business not found")
    return biz

@router.post("/{business_id}/enrich", response_model=BusinessDetailResponse)
async def enrich_business(business_id: int, db: Session = Depends(get_db)):
    """
    Triggers on-demand website crawling & contact extraction for this business (Section 13 & 14).
    """
    biz = db.query(Business).filter(Business.id == business_id).first()
    if not biz:
        raise HTTPException(status_code=404, detail="Business not found")

    if not biz.website:
        raise HTTPException(status_code=400, detail="Business has no website to crawl")

    crawler = WebsiteCrawler(max_pages=5, timeout=8.0)
    await crawler.crawl_and_enrich(db, biz)

    # Recalculate lead score with fresh enrichment data
    LeadScorer.score_and_save(db, biz)

    db.refresh(biz)
    return biz

@router.post("/{business_id}/analyze", response_model=BusinessDetailResponse)
def analyze_business(business_id: int, db: Session = Depends(get_db)):
    """
    Recalculates digital presence and opportunity scoring (Section 16).
    """
    biz = db.query(Business).filter(Business.id == business_id).first()
    if not biz:
        raise HTTPException(status_code=404, detail="Business not found")

    LeadScorer.score_and_save(db, biz)
    db.refresh(biz)
    return biz
