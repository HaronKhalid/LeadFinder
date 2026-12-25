import datetime
import uuid
from sqlalchemy import Column, Integer, String, DateTime
from app.database import Base

class ExportRecord(Base):
    __tablename__ = "export_records"

    id = Column(String(50), primary_key=True, default=lambda: str(uuid.uuid4()))
    format = Column(String(20), nullable=False)  # csv, xlsx, json
    filename = Column(String(255), nullable=False)
    file_path = Column(String(500), nullable=False)
    total_records = Column(Integer, default=0)
    created_at = Column(DateTime, default=datetime.datetime.utcnow)
