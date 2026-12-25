import sys
import re
import asyncio
import logging
from pathlib import Path
from typing import List, Dict, Any, Optional, Callable
from app.providers.base import DiscoveryProvider
from app.config import settings

logger = logging.getLogger(__name__)

class LocalScraperProvider(DiscoveryProvider):
    """
    High-Performance Open-Source Google Maps Discovery Provider.
    Integrates directly with the downloaded google-maps-scraper-main Playwright scraper
    with concurrency tuning, media interception, domcontentloaded navigation,
    and optimized throughput.
    """

    @property
    def name(self) -> str:
        return "local_scraper"

    @property
    def display_name(self) -> str:
        return "Open-Source Google Maps Engine (Playwright)"

    def _ensure_scraper_imported(self):
        scraper_dir = Path(settings.SCRAPER_DIR).resolve()
        if not scraper_dir.exists():
            raise FileNotFoundError(f"Scraper directory not found at: {scraper_dir}")

        str_path = str(scraper_dir)
        if str_path not in sys.path:
            sys.path.insert(0, str_path)

        try:
            from scraper.async_maps import AsyncGoogleMapsScraper, AsyncRateLimiter
            return AsyncGoogleMapsScraper, AsyncRateLimiter
        except ImportError as e:
            logger.error(f"Failed to import AsyncGoogleMapsScraper: {e}")
            raise

    async def search(
        self,
        query: str,
        location: str,
        radius: Optional[int] = None,
        max_results: int = 50,
        progress_callback: Optional[Callable[[str, Dict[str, Any]], None]] = None
    ) -> List[Dict[str, Any]]:
        BaseScraperClass, RateLimiterClass = self._ensure_scraper_imported()

        search_query = f"{query} in {location}" if location and location.lower() not in query.lower() else query

        logger.info(f"Starting optimized LocalScraper search: '{search_query}' (limit={max_results})")

        # Create optimized subclass with resource interception and fast DOM navigation
        class FastGoogleMapsScraper(BaseScraperClass):
            def __init__(self, *args, **kwargs):
                super().__init__(*args, **kwargs)
                # Boost rate limit from default 20 to 120 req/min for parallel speed
                self.rate_limiter = RateLimiterClass(
                    requests_per_minute=120,
                    cooldown_after_error=2.0,
                )

            async def _get_search_result_urls(self, query: str, max_results: int) -> list:
                # Scrolling loads listings in batches; don't open more than were asked for
                urls = await super()._get_search_result_urls(query, max_results)
                return urls[:max_results]

            async def _create_page(self):
                page = await super()._create_page()
                # Intercept and abort heavy images/fonts/media to load business details 3x faster
                try:
                    await page.route(
                        re.compile(r"(\.png|\.jpg|\.jpeg|\.webp|\.gif|\.svg|\.woff|\.woff2|\.ttf|google-analytics|doubleclick)", re.I),
                        lambda route: route.abort()
                    )
                except Exception:
                    pass
                return page

            async def _process_single_url(self, url: str, index: int, progress=None, task_id=None) -> Optional[dict]:
                """Override with wait_until='domcontentloaded' to avoid long asset timeouts"""
                async with self._semaphore:
                    await self.rate_limiter.wait_if_needed()
                    page = None
                    try:
                        page = await self._create_page()
                        # Use domcontentloaded for fast responsive page ready state
                        await page.goto(url, wait_until="domcontentloaded", timeout=self.timeout)
                        await self._random_delay(0.3, 0.8)

                        # Accept cookies if consent page appears
                        if "consent" in page.url or "Zanim" in await page.title():
                            await self._accept_cookies_on_page(page)
                            await self._random_delay(0.5, 1.0)

                        # The details panel renders after DOMContentLoaded
                        try:
                            await page.wait_for_selector("h1.DUwDvf", timeout=10000)
                        except Exception:
                            logger.debug(f"Name heading slow to appear for URL {index}")

                        business = await self._extract_business_data(page)

                        if progress and task_id:
                            progress.update(task_id, advance=1)

                        return business if business.get("name") else None
                    except Exception as e:
                        logger.warning(f"Error processing URL {index}: {e}")
                        return None
                    finally:
                        if page:
                            try:
                                await page.context.close()
                            except Exception:
                                pass

        # Adapter for progress callback
        def internal_callback(event_type: str, **kwargs):
            if progress_callback:
                try:
                    progress_callback(event_type, kwargs)
                except Exception as cb_err:
                    logger.warning(f"Error in progress callback: {cb_err}")

        # Concurrency 6, lower delay jitter (0.3 - 0.8s), 20s timeout
        scraper = FastGoogleMapsScraper(
            headless=True,
            timeout=20000,
            delay_min=0.3,
            delay_max=0.8,
            max_concurrent=6,
            show_progress=False,
        )

        try:
            await scraper.start()
            results = await scraper.search(
                query=search_query,
                max_results=max_results,
                progress_callback=internal_callback,
            )
            return results or []
        finally:
            try:
                await scraper.stop()
            except Exception as stop_err:
                logger.warning(f"Error stopping browser: {stop_err}")

    async def get_details(self, provider_business_id: str) -> Optional[Dict[str, Any]]:
        return None
