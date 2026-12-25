"""
Async Google Maps Scraper - Parallel scraping for faster results
"""
from __future__ import annotations

import asyncio
import random
import time
import re
from typing import Optional, Callable
from urllib.parse import quote
from playwright.async_api import async_playwright, Page, Browser
from rich.console import Console
from rich.progress import Progress, SpinnerColumn, TextColumn, BarColumn, TaskProgressColumn

from config import CONFIG, SELECTORS, MAPS_URLS

console = Console()

# User agents rotation
USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:121.0) Gecko/20100101 Firefox/121.0",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.2 Safari/605.1.15",
]


class AsyncRateLimiter:
    """Async rate limiter"""
    
    def __init__(
        self,
        requests_per_minute: int = 20,
        cooldown_after_error: float = 10.0,
    ):
        self.requests_per_minute = requests_per_minute
        self.cooldown_after_error = cooldown_after_error
        self.request_times = []
        self._lock = asyncio.Lock()
        
    async def wait_if_needed(self):
        """Wait if exceeding rate limit"""
        async with self._lock:
            now = time.time()
            self.request_times = [t for t in self.request_times if now - t < 60]
            
            if len(self.request_times) >= self.requests_per_minute:
                wait_time = 60 - (now - self.request_times[0])
                if wait_time > 0:
                    console.print(f"[yellow]Rate limit, waiting {wait_time:.1f}s...[/]")
                    await asyncio.sleep(wait_time)
                    
            self.request_times.append(time.time())


class AsyncGoogleMapsScraper:
    """Async scraper for parallel Google Maps extraction"""
    
    def __init__(
        self,
        headless: bool = True,
        proxy: Optional[str] = None,
        timeout: int = 30000,
        delay_min: float = 1.0,
        delay_max: float = 3.0,
        max_concurrent: int = 5,
        show_progress: bool = True,
    ):
        self.headless = headless
        self.proxy = proxy
        self.timeout = timeout
        self.delay_min = delay_min
        self.delay_max = delay_max
        self.max_concurrent = max_concurrent
        self.show_progress = show_progress
        self.browser: Optional[Browser] = None
        self.playwright = None
        
        # Rate limiter
        rate_config = CONFIG.get("rate_limit", {})
        self.rate_limiter = AsyncRateLimiter(
            requests_per_minute=rate_config.get("requests_per_minute", 20),
            cooldown_after_error=rate_config.get("cooldown_after_error", 10),
        )
        
        # Semaphore for concurrency control
        self._semaphore = asyncio.Semaphore(max_concurrent)
        
    async def __aenter__(self):
        await self.start()
        return self
        
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        await self.stop()
        
    async def start(self):
        """Start browser"""
        console.print("[bold green]🚀 Starting async browser...[/]")
        
        self.playwright = await async_playwright().start()
        
        launch_options = {"headless": self.headless}
        if self.proxy:
            launch_options["proxy"] = {"server": self.proxy}
            
        self.browser = await self.playwright.chromium.launch(**launch_options)
        console.print(f"[bold green]✓ Browser started (max {self.max_concurrent} concurrent pages)[/]")
        
    async def stop(self):
        """Stop browser"""
        if self.browser:
            await self.browser.close()
        if self.playwright:
            await self.playwright.stop()
        console.print("[bold yellow]Browser stopped[/]")
        
    async def _create_page(self) -> Page:
        """Create new page with stealth settings"""
        context = await self.browser.new_context(
            user_agent=random.choice(USER_AGENTS),
            viewport={"width": 1920, "height": 1080},
            locale="en-US",
            geolocation={"latitude": 32.7767, "longitude": -96.7970},
            permissions=["geolocation"],
        )
        page = await context.new_page()
        page.set_default_timeout(self.timeout)
        return page
        
    async def _random_delay(self, min_d: float = None, max_d: float = None):
        """Async random delay"""
        min_delay = min_d or self.delay_min
        max_delay = max_d or self.delay_max
        await asyncio.sleep(random.uniform(min_delay, max_delay))
        
    async def _extract_business_data(self, page: Page) -> dict:
        """Extract business data from page"""
        business = {
            "name": None,
            "address": None,
            "phone": None,
            "website": None,
            "rating": None,
            "reviews_count": None,
            "category": None,
            "opening_hours": None,
            "latitude": None,
            "longitude": None,
            "google_maps_url": None,
            "place_id": None,
        }
        
        try:
            # Name - use specific class selector for business name
            name_elem = page.locator("h1.DUwDvf, h1.fontHeadlineLarge").first
            if await name_elem.is_visible(timeout=2000):
                business["name"] = (await name_elem.inner_text()).strip()
            else:
                # Fallback: get last h1 (usually the business name)
                h1_elements = await page.locator("h1").all()
                for h1 in reversed(h1_elements):
                    try:
                        text = (await h1.inner_text()).strip()
                        if text and text not in ["Wyniki", "Results", "Résultats"]:
                            business["name"] = text
                            break
                    except:
                        continue
                
            # Rating
            try:
                rating_elem = page.locator("span[role='img'][aria-label*='star']").first
                if await rating_elem.is_visible(timeout=1000):
                    rating_text = await rating_elem.get_attribute("aria-label")
                    rating_match = re.search(r"([\d.]+)", rating_text)
                    if rating_match:
                        business["rating"] = float(rating_match.group(1))
            except:
                pass
                
            # Reviews count
            try:
                reviews_elem = page.locator("span:has-text('reviews')").first
                if await reviews_elem.is_visible(timeout=1000):
                    reviews_text = await reviews_elem.inner_text()
                    reviews_match = re.search(r"([\d,]+)", reviews_text)
                    if reviews_match:
                        business["reviews_count"] = int(reviews_match.group(1).replace(",", ""))
            except:
                pass
                
            # Category
            try:
                cat_elem = page.locator("button[jsaction*='category']").first
                if await cat_elem.is_visible(timeout=1000):
                    business["category"] = (await cat_elem.inner_text()).strip()
            except:
                pass
                
            # Address
            try:
                addr_elem = page.locator("button[data-item-id='address']").first
                if await addr_elem.is_visible(timeout=1000):
                    addr_label = await addr_elem.get_attribute("aria-label")
                    business["address"] = addr_label.replace("Address: ", "") if addr_label else None
            except:
                pass
                
            # Phone
            try:
                phone_elem = page.locator("button[data-item-id*='phone']").first
                if await phone_elem.is_visible(timeout=1000):
                    phone_text = await phone_elem.get_attribute("aria-label")
                    business["phone"] = phone_text.replace("Phone: ", "") if phone_text else None
            except:
                pass
                
            # Website
            try:
                web_elem = page.locator("a[data-item-id='authority']").first
                if await web_elem.is_visible(timeout=1000):
                    business["website"] = await web_elem.get_attribute("href")
            except:
                pass
                
            # URL and coordinates
            current_url = page.url
            business["google_maps_url"] = current_url
            
            coord_match = re.search(r"@(-?[\d.]+),(-?[\d.]+)", current_url)
            if coord_match:
                business["latitude"] = float(coord_match.group(1))
                business["longitude"] = float(coord_match.group(2))
                
            place_match = re.search(r"place/[^/]+/([^/]+)", current_url)
            if place_match:
                business["place_id"] = place_match.group(1)
                
        except Exception as e:
            pass
            
        return business
        
    async def _accept_cookies_on_page(self, page: Page):
        """Accept cookies on any page"""
        accept_texts = [
            "Accept all", "Zaakceptuj wszystko", "Akzeptieren",
            "Alle akzeptieren", "Tout accepter", "Aceptar todo",
            "Accetta tutto", "Aceitar tudo", "Alle accepteren",
        ]
        for text in accept_texts:
            try:
                accept_btn = page.locator(f"button:has-text('{text}')").first
                await accept_btn.click(timeout=2000)
                await asyncio.sleep(1)
                return True
            except:
                continue
        return False

    async def _process_single_url(
        self,
        url: str,
        index: int,
        progress: Progress = None,
        task_id = None,
    ) -> Optional[dict]:
        """Process single business URL"""
        async with self._semaphore:
            await self.rate_limiter.wait_if_needed()

            page = None
            try:
                page = await self._create_page()
                await page.goto(url)
                await self._random_delay(1, 2)

                # Accept cookies if consent page appears
                if "consent" in page.url or "Zanim" in await page.title():
                    await self._accept_cookies_on_page(page)
                    # After accepting, the page should redirect to the actual place
                    await self._random_delay(1, 2)

                business = await self._extract_business_data(page)
                
                if progress and task_id:
                    progress.update(task_id, advance=1)
                    
                return business if business.get("name") else None
                
            except Exception as e:
                console.print(f"[red]Error processing URL {index}: {e}[/]")
                return None
            finally:
                if page:
                    await page.context.close()
                    
    async def search(
        self,
        query: str,
        max_results: int = 100,
        progress_callback: Optional[Callable] = None,
    ) -> list[dict]:
        """
        Search Google Maps and extract results in parallel

        Args:
            query: Search query
            max_results: Maximum results to collect
            progress_callback: Optional callback for progress updates.
                               Called with (event_type, **kwargs) where event_type is:
                               - "urls_found": count=N
                               - "progress": current=N, total=M, name=str
                               - "done": count=N

        Returns:
            List of business dictionaries
        """
        console.print(f"[cyan]🔍 Async searching: {query}[/]")

        # First, get list of URLs from search page
        urls = await self._get_search_result_urls(query, max_results)

        if not urls:
            console.print("[red]❌ No results found[/]")
            if progress_callback:
                progress_callback("urls_found", count=0)
            return []

        console.print(f"[green]📍 Found {len(urls)} listings, processing in parallel...[/]")

        # Notify callback about URLs found
        if progress_callback:
            progress_callback("urls_found", count=len(urls))

        # Process URLs in parallel
        results = []
        completed_count = 0

        if self.show_progress:
            with Progress(
                SpinnerColumn(),
                TextColumn("[progress.description]{task.description}"),
                BarColumn(),
                TaskProgressColumn(),
                console=console,
            ) as progress:
                task = progress.add_task(f"[cyan]Extracting data ({self.max_concurrent} parallel)...", total=len(urls))

                tasks = [
                    self._process_single_url(url, i, progress, task)
                    for i, url in enumerate(urls)
                ]

                completed = await asyncio.gather(*tasks, return_exceptions=True)

                for result in completed:
                    if isinstance(result, dict) and result.get("name"):
                        results.append(result)

                progress.update(task, description=f"[green]✓ Extracted {len(results)} businesses")
        else:
            # Process with callback support - use as_completed for parallel with progress
            total_urls = len(urls)
            tasks = [
                self._process_single_url(url, i)
                for i, url in enumerate(urls)
            ]

            for coro in asyncio.as_completed(tasks):
                try:
                    result = await coro
                    completed_count += 1

                    if isinstance(result, dict) and result.get("name"):
                        results.append(result)
                        # Notify progress callback
                        if progress_callback:
                            progress_callback(
                                "progress",
                                current=completed_count,
                                total=total_urls,
                                name=result.get("name", "Unknown"),
                            )
                    elif progress_callback:
                        # Still update progress even if extraction failed
                        progress_callback(
                            "progress",
                            current=completed_count,
                            total=total_urls,
                            name="(extraction failed)",
                        )
                except Exception as e:
                    completed_count += 1
                    if progress_callback:
                        progress_callback(
                            "progress",
                            current=completed_count,
                            total=total_urls,
                            name=f"(error: {str(e)[:30]})",
                        )

        # Notify completion
        if progress_callback:
            progress_callback("done", count=len(results))

        console.print(f"\n[bold green]✅ Total collected: {len(results)} businesses[/]")
        return results
        
    async def _get_search_result_urls(self, query: str, max_results: int) -> list[str]:
        """Get URLs from search results page"""
        urls = []
        page = None
        
        try:
            page = await self._create_page()
            search_url = MAPS_URLS["search"].format(query=quote(query))
            
            await page.goto(search_url)
            await self._random_delay(2, 4)
            
            # Accept cookies (multilingual)
            accept_texts = [
                "Accept all", "Zaakceptuj wszystko", "Akzeptieren",
                "Alle akzeptieren", "Tout accepter", "Aceptar todo",
                "Accetta tutto", "Aceitar tudo", "Alle accepteren",
            ]
            for text in accept_texts:
                try:
                    accept_btn = page.locator(f"button:has-text('{text}')").first
                    await accept_btn.click(timeout=3000)
                    console.print(f"[dim green]✓ Accepted cookies ({text})[/]")
                    await asyncio.sleep(2)
                    break
                except:
                    continue

            # Reload search page after cookies (Google may redirect to main page)
            current_title = await page.title()
            if "search" not in page.url or current_title in ["Mapy Google", "Google Maps"]:
                console.print("[dim]Reloading search page after cookies...[/]")
                await page.goto(search_url)
                await self._random_delay(2, 3)

            # Wait for results
            try:
                await page.wait_for_selector(SELECTORS["results_container"], timeout=15000)
            except:
                return urls
                
            # Scroll to load more results
            results_div = page.locator(SELECTORS["results_container"]).first
            last_element_text = ""
            seen = set()

            while True:
                # Collect unique URLs from current results
                links = await page.locator(SELECTORS["result_link"]).all()

                for link in links:
                    try:
                        href = await link.get_attribute("href")
                        if href and "/maps/place/" in href:
                            if not href.startswith("http"):
                                href = f"https://www.google.com{href}"
                            place_id = href.split("/place/")[1].split("/")[0]
                            if place_id not in seen:
                                seen.add(place_id)
                                urls.append(href)
                    except:
                        continue

                # Stop if we have enough unique URLs
                if len(urls) >= max_results:
                    break

                # Get last element text to detect end
                current_last_text = ""
                if links:
                    try:
                        current_last_text = await links[-1].inner_text()
                    except:
                        pass

                # End reached if last element didn't change
                if current_last_text and current_last_text == last_element_text:
                    console.print(f"[dim yellow]End of results ({len(urls)} unique)[/]")
                    break

                last_element_text = current_last_text

                # Scroll down
                try:
                    await results_div.evaluate("el => el.scrollTop = el.scrollHeight")
                except:
                    break
                await self._random_delay(1.0, 2.0)
                    
        except Exception as e:
            console.print(f"[red]Error getting search results: {e}[/]")
        finally:
            if page:
                await page.context.close()
                
        return urls
        
    async def search_multiple(
        self,
        queries: list[str],
        max_results_per_query: int = 50,
    ) -> dict[str, list[dict]]:
        """
        Search multiple queries in parallel
        
        Args:
            queries: List of search queries
            max_results_per_query: Max results per query
            
        Returns:
            Dict mapping query to results
        """
        console.print(f"[cyan]🔍 Searching {len(queries)} queries in parallel...[/]")
        
        async def search_one(query: str) -> tuple[str, list[dict]]:
            results = await self.search(query, max_results_per_query)
            return query, results
            
        tasks = [search_one(q) for q in queries]
        completed = await asyncio.gather(*tasks, return_exceptions=True)
        
        results_dict = {}
        for item in completed:
            if isinstance(item, tuple):
                query, results = item
                results_dict[query] = results
                
        total = sum(len(r) for r in results_dict.values())
        console.print(f"\n[bold green]✅ Total: {total} businesses from {len(queries)} queries[/]")
        
        return results_dict


async def run_async_scraper(
    query: str,
    max_results: int = 100,
    headless: bool = True,
    max_concurrent: int = 5,
    proxy: str = None,
) -> list[dict]:
    """
    Convenience function to run async scraper
    
    Usage:
        results = asyncio.run(run_async_scraper("restaurants Dallas", max_results=50))
    """
    async with AsyncGoogleMapsScraper(
        headless=headless,
        proxy=proxy,
        max_concurrent=max_concurrent,
    ) as scraper:
        return await scraper.search(query, max_results)
