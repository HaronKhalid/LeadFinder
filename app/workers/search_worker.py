import asyncio
import datetime
import logging
import traceback
from typing import Dict, Any, List
from sqlalchemy.orm import Session

from app.database import SessionLocal
from app.models.business import Business, BusinessSource
from app.models.search_job import SearchJob, SearchJobResult
from app.providers.registry import provider_registry
from app.services.discovery.query_generator import QueryGenerator
from app.services.discovery.normalizer import Normalizer
from app.services.discovery.deduplicator import Deduplicator
from app.services.scoring.lead_scorer import LeadScorer

logger = logging.getLogger(__name__)

class SearchWorker:
    """
    Background worker orchestrating the discovery, normalization, deduplication,
    scoring, and enrichment pipeline (Sections 6, 21, 22 of scratchpad).
    """

    @classmethod
    def _add_log(cls, job: SearchJob, message: str, db: Session):
        try:
            ts = datetime.datetime.utcnow().strftime("%H:%M:%S")
            log_entry = f"[{ts}] {message}"
            logs = list(job.logs or [])
            logs.append(log_entry)
            job.logs = logs[-60:]  # Keep last 60 logs
            job.current_action = message[:250]
            db.commit()
        except Exception as log_err:
            try:
                db.rollback()
            except Exception:
                pass
            logger.debug(f"Log commit suppressed: {log_err}")

    @classmethod
    async def run_job(cls, job_id: str, request_data: dict):
        db: Session = SessionLocal()
        job = None
        try:
            job = db.query(SearchJob).filter(SearchJob.id == job_id).first()
            if not job:
                logger.error(f"SearchJob {job_id} not found")
                return

            job.status = "RUNNING"
            job.started_at = datetime.datetime.utcnow()
            cls._add_log(job, f"Job started: Searching for '{job.query}' in '{job.location}' using {job.provider}", db)

            # 1. Query Generation / Variations (Section 7)
            primary_query = f"{job.query.strip().title()} in {job.location.strip().title()}"
            queries = [primary_query]
            if request_data.get("expand_queries", True):
                variations = QueryGenerator.generate_variations(job.query, job.location, max_variations=2)
                for v in variations:
                    if v.lower() not in [q.lower() for q in queries]:
                        queries.append(v)
                cls._add_log(job, f"Query plan: {', '.join(queries)}", db)

            # 2. Select Provider
            provider = provider_registry.get(job.provider)
            cls._add_log(job, f"Initialized provider: {provider.display_name}", db)

            # 3. Discovery Provider Search
            all_raw_results: List[Dict[str, Any]] = []

            def on_progress(event_type: str, data: Dict[str, Any]):
                try:
                    # Verify job still exists in db
                    current_job = db.query(SearchJob).filter(SearchJob.id == job_id).first()
                    if not current_job:
                        return
                    if event_type == "urls_found":
                        count = data.get("count", 0)
                        current_job.total_found = count
                        cls._add_log(current_job, f"Discovered {count} initial listings from map search", db)
                    elif event_type == "progress":
                        curr = data.get("current", 0)
                        tot = data.get("total", 1)
                        name = data.get("name", "")
                        current_job.processed = curr
                        current_job.progress_pct = round((curr / max(tot, 1)) * 85.0, 1)
                        if curr % 2 == 0 or curr == tot:
                            cls._add_log(current_job, f"Extracting [{curr}/{tot}]: {name}", db)
                    elif event_type == "done":
                        cls._add_log(current_job, f"Extraction phase completed: {data.get('count', 0)} businesses collected", db)
                except Exception as p_err:
                    try:
                        db.rollback()
                    except Exception:
                        pass
                    logger.debug(f"Progress event suppressed: {p_err}")

            target_limit = job.limit or 20
            for idx, q in enumerate(queries):
                if len(all_raw_results) >= target_limit:
                    break
                remaining = target_limit - len(all_raw_results)
                cls._add_log(job, f"Executing discovery: '{q}' (target: {remaining})", db)
                raw_items = await provider.search(
                    query=q,
                    location=job.location,
                    radius=job.radius,
                    max_results=remaining,
                    progress_callback=on_progress
                )
                all_raw_results.extend(raw_items)
                # If primary query satisfied target, don't execute secondary queries
                if len(all_raw_results) >= target_limit:
                    break

            cls._add_log(job, f"Total raw records collected: {len(all_raw_results)}", db)

            # 4. Processing Pipeline: Normalize -> Deduplicate -> Score
            processed_count = 0
            duplicate_count = 0
            saved_count = 0
            rank = 1

            for raw in all_raw_results:
                processed_count += 1
                job.processed = processed_count
                job.progress_pct = 85.0 + round((processed_count / max(len(all_raw_results), 1)) * 14.0, 1)

                normalized = Normalizer.normalize_record(
                    raw=raw,
                    query=job.query,
                    location=job.location,
                    provider_name=job.provider
                )

                if not normalized.get("name"):
                    continue

                # Deduplication check (Section 12)
                existing, dup_reason = Deduplicator.find_duplicate(db, normalized)

                if existing:
                    duplicate_count += 1
                    job.duplicates = duplicate_count
                    cls._add_log(job, f"Duplicate detected ({dup_reason}): '{normalized['name']}' -> linking source", db)
                    
                    # Section 8: Store additional raw source for existing business
                    source = BusinessSource(
                        business_id=existing.id,
                        provider=job.provider,
                        provider_business_id=normalized.get("provider_business_id"),
                        source_url=normalized.get("google_maps_url"),
                        raw_data=raw
                    )
                    db.add(source)

                    # Link to this search job
                    link_exists = db.query(SearchJobResult).filter(
                        SearchJobResult.search_job_id == job.id,
                        SearchJobResult.business_id == existing.id
                    ).first()
                    if not link_exists:
                        db.add(SearchJobResult(
                            search_job_id=job.id,
                            business_id=existing.id,
                            rank=rank
                        ))
                        rank += 1
                    db.commit()
                    business_to_score = existing
                else:
                    # New Business record
                    new_biz = Business(
                        name=normalized["name"],
                        category=normalized["category"],
                        address=normalized["address"],
                        city=normalized["city"],
                        country=normalized["country"],
                        phone=normalized["phone"],
                        website=normalized["website"],
                        email=normalized["email"],
                        email_source=normalized["email_source"],
                        google_maps_url=normalized["google_maps_url"],
                        google_place_id=normalized["google_place_id"],
                        rating=normalized["rating"],
                        review_count=normalized["review_count"],
                        latitude=normalized["latitude"],
                        longitude=normalized["longitude"],
                        opening_hours=normalized["opening_hours"],
                    )
                    db.add(new_biz)
                    db.flush()

                    # Save raw provider source (Section 8)
                    source = BusinessSource(
                        business_id=new_biz.id,
                        provider=job.provider,
                        provider_business_id=normalized.get("provider_business_id"),
                        source_url=normalized.get("google_maps_url"),
                        raw_data=raw
                    )
                    db.add(source)

                    # Link result
                    db.add(SearchJobResult(
                        search_job_id=job.id,
                        business_id=new_biz.id,
                        rank=rank
                    ))
                    rank += 1
                    saved_count += 1
                    db.commit()
                    business_to_score = new_biz

                # Calculate Lead Intelligence & Opportunity Score
                LeadScorer.score_and_save(db, business_to_score)

            # Mark Completed
            job.status = "COMPLETED"
            job.progress_pct = 100.0
            job.completed_at = datetime.datetime.utcnow()
            total_leads_in_job = rank - 1
            cls._add_log(job, f"Search completed! Saved {total_leads_in_job} leads ({duplicate_count} duplicates merged)", db)

        except Exception as e:
            err = traceback.format_exc()
            logger.error(f"SearchJob {job_id} failed: {err}")
            if job:
                job.status = "FAILED"
                job.error_message = str(e)
                cls._add_log(job, f"Job failed: {str(e)}", db)
        finally:
            db.close()
