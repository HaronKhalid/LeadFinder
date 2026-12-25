from pathlib import Path
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session
from sqlalchemy import or_

from app.database import get_db
from app.models.business import Business
from app.models.lead_score import LeadScore
from app.models.search_job import SearchJobResult
from app.models.export import ExportRecord
from app.schemas.export import ExportRequest, ExportResponse
from app.services.export.exporter import Exporter

router = APIRouter(prefix="/export", tags=["Exports"])

@router.post("", response_model=ExportResponse)
def create_export(request: ExportRequest, db: Session = Depends(get_db)):
    """
    Generate an export file (CSV, XLSX, JSON) for leads (Section 28).
    """
    query = db.query(Business).outerjoin(LeadScore, Business.id == LeadScore.business_id)

    # Filter by specific business IDs if provided
    if request.business_ids:
        query = query.filter(Business.id.in_(request.business_ids))
    elif request.search_job_id:
        query = query.join(SearchJobResult).filter(SearchJobResult.search_job_id == request.search_job_id)

    if request.priority:
        query = query.filter(LeadScore.priority == request.priority.upper())
    if request.no_website_only:
        query = query.filter(or_(Business.website.is_(None), Business.website == ""))
    if request.has_email_only:
        query = query.filter(Business.email.isnot(None), Business.email != "")

    businesses = query.all()
    if not businesses:
        raise HTTPException(status_code=404, detail="No businesses found matching the export criteria")

    record = Exporter.export(db, businesses, export_format=request.format)

    return ExportResponse(
        export_id=record.id,
        format=record.format,
        filename=record.filename,
        total_records=record.total_records,
        download_url=f"/api/export/{record.id}/download",
        created_at=record.created_at,
    )

@router.get("/{export_id}/download")
def download_export(export_id: str, db: Session = Depends(get_db)):
    """
    Download a previously generated export file.
    """
    record = db.query(ExportRecord).filter(ExportRecord.id == export_id).first()
    if not record or not Path(record.file_path).exists():
        raise HTTPException(status_code=404, detail="Export file not found or expired")

    media_type = "text/csv"
    if record.format == "xlsx":
        media_type = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    elif record.format == "json":
        media_type = "application/json"

    return FileResponse(
        path=record.file_path,
        filename=record.filename,
        media_type=media_type
    )
