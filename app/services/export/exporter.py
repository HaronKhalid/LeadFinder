import csv
import json
import uuid
import datetime
from pathlib import Path
from typing import List, Dict, Any
from sqlalchemy.orm import Session
import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment

from app.models.business import Business
from app.models.export import ExportRecord
from app.config import settings

class Exporter:
    """
    Export Engine supporting CSV, XLSX, and JSON formats (Section 28 of scratchpad).
    """

    @staticmethod
    def _safe_cell(value: Any) -> Any:
        """Stop spreadsheet apps from running scraped text as a formula."""
        if isinstance(value, str) and value.startswith(("=", "@", "\t", "\r", "+", "-")):
            # Leave phone numbers such as "+92 300 1234567" untouched
            if not all(ch in "+-() .0123456789" for ch in value):
                return f"'{value}"
        return value

    @classmethod
    def _prepare_export_rows(cls, businesses: List[Business]) -> List[Dict[str, Any]]:
        rows = []
        for b in businesses:
            # Map socials
            socials_map = {sp.platform.lower(): sp.url for sp in b.social_profiles}
            ls = b.lead_score

            row = {
                "Business Name": b.name,
                "Category": b.category or "",
                "Phone": b.phone or "",
                "Email": b.email or "",
                "Email Source": b.email_source or "",
                "Website": b.website or "No Website",
                "Address": b.address or "",
                "City": b.city or "",
                "Country": b.country or "",
                "Rating": b.rating if b.rating is not None else "",
                "Reviews": b.review_count or 0,
                "Google Maps URL": b.google_maps_url or "",
                "Facebook": socials_map.get("facebook", ""),
                "Instagram": socials_map.get("instagram", ""),
                "LinkedIn": socials_map.get("linkedin", ""),
                "Lead Score": ls.overall_score if ls else 0,
                "Priority": ls.priority if ls else "LOW",
                "Website Opportunity": ls.website_opportunity if ls else 0,
                "Business Strength": ls.business_strength if ls else 0,
                "Contactability Score": ls.contactability_score if ls else 0,
                "Recommended Pitch": ls.pitch_angles[0] if (ls and ls.pitch_angles) else "",
            }
            rows.append({k: cls._safe_cell(v) for k, v in row.items()})
        return rows

    @classmethod
    def export(cls, db: Session, businesses: List[Business], export_format: str = "csv") -> ExportRecord:
        export_format = export_format.lower()
        timestamp = datetime.datetime.utcnow().strftime("%Y%m%d_%H%M%S")
        export_id = str(uuid.uuid4())
        filename = f"leadfinder_export_{timestamp}_{export_id[:8]}.{export_format}"
        file_path = settings.EXPORTS_DIR / filename

        rows = cls._prepare_export_rows(businesses)

        if export_format == "json":
            with open(file_path, "w", encoding="utf-8") as f:
                json.dump(rows, f, indent=2, ensure_ascii=False)

        elif export_format == "xlsx":
            wb = openpyxl.Workbook()
            ws = wb.active
            ws.title = "Leads"

            if rows:
                headers = list(rows[0].keys())
                ws.append(headers)

                # Header styling
                header_fill = PatternFill(start_color="1E293B", end_color="1E293B", fill_type="solid")
                header_font = Font(name="Calibri", size=11, bold=True, color="FFFFFF")

                for col_num, _ in enumerate(headers, 1):
                    cell = ws.cell(row=1, column=col_num)
                    cell.fill = header_fill
                    cell.font = header_font
                    cell.alignment = Alignment(horizontal="center", vertical="center")

                # Data rows
                for r_idx, row in enumerate(rows, 2):
                    for c_idx, h in enumerate(headers, 1):
                        val = row[h]
                        cell = ws.cell(row=r_idx, column=c_idx, value=val)
                        if h == "Priority":
                            if val == "HOT":
                                cell.font = Font(color="EF4444", bold=True)
                            elif val == "HIGH":
                                cell.font = Font(color="F59E0B", bold=True)
                            elif val == "MEDIUM":
                                cell.font = Font(color="3B82F6", bold=True)

                # Auto-adjust column widths
                for col in ws.columns:
                    max_len = max(len(str(cell.value or '')) for cell in col)
                    col_letter = col[0].column_letter
                    ws.column_dimensions[col_letter].width = min(40, max(max_len + 3, 12))

            wb.save(file_path)

        else:  # Default CSV
            fieldnames = list(rows[0].keys()) if rows else ["Business Name", "Category", "Phone", "Email", "Website", "Lead Score", "Priority"]
            with open(file_path, "w", newline="", encoding="utf-8-sig") as f:
                writer = csv.DictWriter(f, fieldnames=fieldnames)
                writer.writeheader()
                writer.writerows(rows)

        record = ExportRecord(
            id=export_id,
            format=export_format,
            filename=filename,
            file_path=str(file_path),
            total_records=len(rows),
        )
        db.add(record)
        db.commit()
        db.refresh(record)

        return record
