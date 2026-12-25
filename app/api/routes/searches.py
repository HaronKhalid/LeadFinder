import asyncio
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, BackgroundTasks
from sqlalchemy.orm import Session
from sqlalchemy import desc

from app.database import get_db
from app.models.search_job import SearchJob, SearchJobResult
from app.models.business import Business
from app.schemas.search import SearchRequest, SearchJobResponse, SearchJobDetailResponse
from app.schemas.business import BusinessResponse
from app.workers.search_worker import SearchWorker

router = APIRouter(prefix="/search", tags=["Searches"])

@router.post("", response_model=SearchJobResponse)
async def create_search(
    request: SearchRequest,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db)
):
    """
    Initiate an asynchronous business search job (Section 21 & 22).
    Returns immediately with job_id so frontend can track progress.
    """
    job = SearchJob(
        query=request.query.strip(),
        location=request.location.strip(),
        radius=request.radius,
        limit=request.limit,
        provider=request.provider or "local_scraper",
        status="QUEUED",
        logs=["[00:00:00] Job created and queued for execution"]
    )
    db.add(job)
    db.commit()
    db.refresh(job)

    # Launch background worker
    background_tasks.add_task(
        SearchWorker.run_job,
        job.id,
        request.model_dump()
    )

    return job

@router.get("/{job_id}", response_model=SearchJobResponse)
def get_search_status(job_id: str, db: Session = Depends(get_db)):
    """
    Get real-time status, progress percentage, and logs for a search job.
    """
    job = db.query(SearchJob).filter(SearchJob.id == job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Search job not found")
    return job

@router.get("/{job_id}/results", response_model=List[BusinessResponse])
def get_search_results(job_id: str, db: Session = Depends(get_db)):
    """
    Get all businesses discovered by a specific search job.
    """
    job = db.query(SearchJob).filter(SearchJob.id == job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Search job not found")

    results = db.query(Business).join(SearchJobResult).filter(
        SearchJobResult.search_job_id == job_id
    ).order_by(SearchJobResult.rank).all()

    return results

@router.get("es", response_model=List[SearchJobResponse])
def list_searches(limit: int = 20, db: Session = Depends(get_db)):
    """
    List recent searches.
    """
    jobs = db.query(SearchJob).order_by(desc(SearchJob.created_at)).limit(limit).all()
    return jobs
