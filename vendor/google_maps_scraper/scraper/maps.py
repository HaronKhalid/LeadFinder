"""
Google Maps Scraper - Main scraper logic
"""
from __future__ import annotations

import random
import time
import re
from typing import Optional
from urllib.parse import quote
from playwright.sync_api import sync_playwright, Page, Browser, TimeoutError as PlaywrightTimeout
try:
    from playwright_stealth import stealth_sync
except ImportError:
    try:
        from playwright_stealth import Stealth
        def stealth_sync(page):
            Stealth().apply_stealth_sync(page)
    except Exception:
        stealth_sync = None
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


class RateLimiter:
    """Rate limiter to prevent getting blocked"""
    
    def __init__(
        self,
        requests_per_minute: int = 20,
        cooldown_after_error: float = 10.0,
        max_consecutive_errors: int = 5,
    ):
        self.requests_per_minute = requests_per_minute
        self.cooldown_after_error = cooldown_after_error
        self.max_consecutive_errors = max_consecutive_errors
        self.request_times = []
        self.consecutive_errors = 0
        
    def wait_if_needed(self):
        """Wait if we're exceeding rate limit"""
        now = time.time()
        
        # Remove requests older than 1 minute
        self.request_times = [t for t in self.request_times if now - t < 60]
        
        # If at limit, wait
        if len(self.request_times) >= self.requests_per_minute:
            wait_time = 60 - (now - self.request_times[0])
            if wait_time > 0:
                console.print(f"[yellow]Rate limit reached, waiting {wait_time:.1f}s...[/]")
                time.sleep(wait_time)
                
        self.request_times.append(time.time())
        
    def record_success(self):
        """Record successful request"""
        self.consecutive_errors = 0
        
    def record_error(self):
        """Record error and apply cooldown"""
        self.consecutive_errors += 1
        
        if self.consecutive_errors >= self.max_consecutive_errors:
            raise Exception(f"Too many consecutive errors ({self.consecutive_errors})")
            
        console.print(f"[yellow]Error cooldown: waiting {self.cooldown_after_error}s...[/]")
        time.sleep(self.cooldown_after_error)


class RetryHandler:
    """Handle retries with exponential backoff"""
    
    def __init__(
        self,
        max_retries: int = 3,
        retry_delay: float = 2.0,
        retry_backoff: float = 2.0,
        retry_on_errors: list = None,
    ):
        self.max_retries = max_retries
        self.retry_delay = retry_delay
        self.retry_backoff = retry_backoff
        self.retry_on_errors = retry_on_errors or ["timeout", "navigation", "network"]
        
    def should_retry(self, error: Exception, attempt: int) -> bool:
        """Check if we should retry based on error type and attempt count"""
        if attempt >= self.max_retries:
            return False
            
        error_str = str(error).lower()
        
        for error_type in self.retry_on_errors:
            if error_type.lower() in error_str:
                return True
                
        return False
        
    def get_delay(self, attempt: int) -> float:
        """Get delay for current retry attempt (exponential backoff)"""
        return self.retry_delay * (self.retry_backoff ** attempt)
        
    def execute_with_retry(self, func, *args, **kwargs):
        """Execute function with retry logic"""
        last_error = None
        
        for attempt in range(self.max_retries + 1):
            try:
                return func(*args, **kwargs)
            except Exception as e:
                last_error = e
                
                if not self.should_retry(e, attempt):
                    raise
                    
                delay = self.get_delay(attempt)
                console.print(f"[yellow]Retry {attempt + 1}/{self.max_retries} after {delay:.1f}s: {e}[/]")
                time.sleep(delay)
                
        raise last_error


class GoogleMapsScraper:
    """Scraper for Google Maps business listings"""
    
    def __init__(
        self,
        headless: bool = True,
        proxy: Optional[str] = None,
        timeout: int = 30000,
        delay_min: float = 1.0,
        delay_max: float = 3.0,
        show_progress: bool = True,
    ):
        self.headless = headless
        self.proxy = proxy
        self.timeout = timeout
        self.delay_min = delay_min
        self.delay_max = delay_max
        self.show_progress = show_progress
        self.browser: Optional[Browser] = None
        self.page: Optional[Page] = None
        self.playwright = None
        
        # Initialize rate limiter
        rate_config = CONFIG.get("rate_limit", {})
        self.rate_limiter = RateLimiter(
            requests_per_minute=rate_config.get("requests_per_minute", 20),
            cooldown_after_error=rate_config.get("cooldown_after_error", 10),
            max_consecutive_errors=rate_config.get("max_consecutive_errors", 5),
        )
        
        # Initialize retry handler
        retry_config = CONFIG.get("retry", {})
        self.retry_handler = RetryHandler(
            max_retries=retry_config.get("max_retries", 3),
            retry_delay=retry_config.get("retry_delay", 2.0),
            retry_backoff=retry_config.get("retry_backoff", 2.0),
            retry_on_errors=retry_config.get("retry_on_errors", ["timeout", "navigation", "network"]),
        )
        
    def __enter__(self):
        self.start()
        return self
        
    def __exit__(self, exc_type, exc_val, exc_tb):
        self.stop()
        
    def start(self):
        """Start browser with stealth mode"""
        console.print("[bold green]🚀 Starting browser...[/]")
        
        self.playwright = sync_playwright().start()
        
        launch_options = {
            "headless": self.headless,
        }
        
        if self.proxy:
            launch_options["proxy"] = {"server": self.proxy}
            
        self.browser = self.playwright.chromium.launch(**launch_options)
        
        context = self.browser.new_context(
            user_agent=random.choice(USER_AGENTS),
            viewport={"width": 1920, "height": 1080},
            locale="en-US",
            geolocation={"latitude": 32.7767, "longitude": -96.7970},  # Dallas
            permissions=["geolocation"],
            extra_http_headers={"Accept-Language": "en-US,en;q=0.9"},
        )
        
        self.page = context.new_page()
        self.page.set_default_timeout(self.timeout)
        
        # stealth_sync(self.page)
        
        console.print("[bold green]✓ Browser started with stealth mode[/]")
        
    def stop(self):
        """Stop browser"""
        if self.browser:
            self.browser.close()
        if self.playwright:
            self.playwright.stop()
        console.print("[bold yellow]Browser stopped[/]")
        
    def random_delay(self, min_delay: float = None, max_delay: float = None):
        """Add random delay to mimic human behavior"""
        min_d = min_delay or self.delay_min
        max_d = max_delay or self.delay_max
        delay = random.uniform(min_d, max_d)
        time.sleep(delay)
        
    def scroll_results(self, scroll_count: int = 5, progress = None, task_id = None):
        """Scroll through results to load more"""
        results_div = self.page.locator(SELECTORS["results_container"]).first
        
        for i in range(scroll_count):
            try:
                results_div.evaluate("el => el.scrollTop = el.scrollHeight")
                self.random_delay(0.5, 1.0)
                
                if progress and task_id:
                    progress.update(task_id, advance=1, description=f"[cyan]Scrolling... {i + 1}/{scroll_count}")
            except Exception as e:
                console.print(f"[dim red]Scroll error: {e}[/]")
                break
                
    def accept_cookies(self):
        """Accept cookies dialog if present (supports multiple languages)"""
        accept_texts = [
            "Accept all",
            "Zaakceptuj wszystko",  # Polish
            "Akzeptieren",  # German
            "Alle akzeptieren",  # German alt
            "Tout accepter",  # French
            "Aceptar todo",  # Spanish
            "Aceptar todas",  # Spanish alt
            "Accetta tutto",  # Italian
            "Aceitar tudo",  # Portuguese
            "Alle accepteren",  # Dutch
            "Accepteer alles",  # Dutch alt
            "Godkänn alla",  # Swedish
            "Hyväksy kaikki",  # Finnish
            "Принять все",  # Russian
            "全部接受",  # Chinese
            "すべて同意",  # Japanese
        ]
        for text in accept_texts:
            try:
                accept_btn = self.page.locator(f"button:has-text('{text}')").first
                accept_btn.click(timeout=3000)
                console.print(f"[dim green]✓ Accepted cookies ({text})[/]")
                # Wait for page to reload after accepting cookies
                try:
                    self.page.wait_for_load_state("networkidle", timeout=10000)
                except:
                    pass
                self.random_delay(2, 3)
                return
            except:
                continue
            
    def _navigate_with_retry(self, url: str):
        """Navigate to URL with retry logic"""
        def navigate():
            self.rate_limiter.wait_if_needed()
            self.page.goto(url)
            self.rate_limiter.record_success()
            
        try:
            self.retry_handler.execute_with_retry(navigate)
        except Exception as e:
            self.rate_limiter.record_error()
            raise
            
    def search(self, query: str, max_results: int = 100) -> list[dict]:
        """
        Search Google Maps and extract business listings
        
        Args:
            query: Search query (e.g., "restaurants in Dallas, TX")
            max_results: Maximum number of results to collect
            
        Returns:
            List of business dictionaries
        """
        results = []
        
        # Build search URL
        search_url = MAPS_URLS["search"].format(query=quote(query))
        console.print(f"[cyan]🔍 Searching: {query}[/]")
        
        self._navigate_with_retry(search_url)
        self.random_delay(1, 2)

        # Accept cookies (must be done before results can load)
        self.accept_cookies()

        # After accepting cookies, Google may redirect to main page - navigate again
        if "search" not in self.page.url or self.page.title() == "Mapy Google" or self.page.title() == "Google Maps":
            console.print("[dim]Reloading search page after cookies...[/]")
            self._navigate_with_retry(search_url)
            self.random_delay(2, 3)

        # Wait for results to load
        try:
            self.page.wait_for_selector(SELECTORS["results_container"], timeout=15000)
        except:
            console.print("[red]❌ No results found or page didn't load[/]")
            return results
            
        # Scroll to load more results
        scroll_count = min(max_results // 10, 20)
        
        if self.show_progress:
            with Progress(
                SpinnerColumn(),
                TextColumn("[progress.description]{task.description}"),
                BarColumn(),
                TaskProgressColumn(),
                console=console,
            ) as progress:
                scroll_task = progress.add_task("[cyan]Loading results...", total=scroll_count)
                self.scroll_results(scroll_count, progress, scroll_task)
                progress.update(scroll_task, description="[green]✓ Results loaded")
        else:
            self.scroll_results(scroll_count)
        
        # Get all result links
        links = self.page.locator(SELECTORS["result_link"]).all()
        total_links = min(len(links), max_results)
        console.print(f"[green]📍 Found {len(links)} listings, processing {total_links}...[/]")
        
        # Extract data from each listing with progress bar
        if self.show_progress:
            with Progress(
                SpinnerColumn(),
                TextColumn("[progress.description]{task.description}"),
                BarColumn(),
                TaskProgressColumn(),
                console=console,
            ) as progress:
                task = progress.add_task("[cyan]Extracting data...", total=total_links)
                
                for i, link in enumerate(links[:max_results]):
                    business = self._process_listing(link, i, total_links)
                    if business:
                        results.append(business)
                    progress.update(task, advance=1, description=f"[cyan]Processing {i + 1}/{total_links}")
                    
                progress.update(task, description=f"[green]✓ Extracted {len(results)} businesses")
        else:
            for i, link in enumerate(links[:max_results]):
                business = self._process_listing(link, i, total_links)
                if business:
                    results.append(business)
                
        console.print(f"\n[bold green]✅ Total collected: {len(results)} businesses[/]")
        return results
        
    def _process_listing(self, link, index: int, total: int) -> Optional[dict]:
        """Process a single listing with retry logic"""
        try:
            def click_and_extract():
                self.rate_limiter.wait_if_needed()
                link.click()
                self.random_delay(1.5, 2.5)
                return self._extract_business_data()
                
            try:
                business = self.retry_handler.execute_with_retry(click_and_extract)
                self.rate_limiter.record_success()
                
                if business and business.get("name"):
                    if not self.show_progress:
                        console.print(f"[green]✓ {business['name']}[/]")
                    return business
                    
            except Exception as e:
                self.rate_limiter.record_error()
                if not self.show_progress:
                    console.print(f"[red]✗ Error: {e}[/]")
                    
        except Exception as e:
            console.print(f"[red]✗ Fatal error processing listing: {e}[/]")
            
        return None
        
    def _extract_business_data(self) -> dict:
        """Extract business data from the details panel"""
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
            # Name - use specific class selector for business name panel
            name_elem = self.page.locator("h1.DUwDvf, h1.fontHeadlineLarge").first
            if name_elem.is_visible(timeout=2000):
                business["name"] = name_elem.inner_text().strip()
            else:
                # Fallback: get last h1 (usually the business name)
                h1_elements = self.page.locator("h1").all()
                for h1 in reversed(h1_elements):
                    try:
                        text = h1.inner_text().strip()
                        if text and text not in ["Wyniki", "Results", "Résultats"]:
                            business["name"] = text
                            break
                    except:
                        continue
                
            # Rating
            try:
                rating_elem = self.page.locator("span[role='img'][aria-label*='star']").first
                if rating_elem.is_visible(timeout=1000):
                    rating_text = rating_elem.get_attribute("aria-label")
                    rating_match = re.search(r"([\d.]+)", rating_text)
                    if rating_match:
                        business["rating"] = float(rating_match.group(1))
            except:
                pass
                
            # Reviews count
            try:
                reviews_elem = self.page.locator("span:has-text('reviews')").first
                if reviews_elem.is_visible(timeout=1000):
                    reviews_text = reviews_elem.inner_text()
                    reviews_match = re.search(r"([\d,]+)", reviews_text)
                    if reviews_match:
                        business["reviews_count"] = int(reviews_match.group(1).replace(",", ""))
            except:
                pass
                
            # Category
            try:
                cat_elem = self.page.locator("button[jsaction*='category']").first
                if cat_elem.is_visible(timeout=1000):
                    business["category"] = cat_elem.inner_text().strip()
            except:
                pass
                
            # Address
            try:
                addr_elem = self.page.locator("button[data-item-id='address']").first
                if addr_elem.is_visible(timeout=1000):
                    business["address"] = addr_elem.get_attribute("aria-label").replace("Address: ", "")
            except:
                try:
                    addr_elem = self.page.locator("button[aria-label*='Address']").first
                    if addr_elem.is_visible(timeout=1000):
                        business["address"] = addr_elem.get_attribute("aria-label").replace("Address: ", "")
                except:
                    pass
                    
            # Phone
            try:
                phone_elem = self.page.locator("button[data-item-id*='phone']").first
                if phone_elem.is_visible(timeout=1000):
                    phone_text = phone_elem.get_attribute("aria-label")
                    business["phone"] = phone_text.replace("Phone: ", "") if phone_text else None
            except:
                try:
                    phone_elem = self.page.locator("button[aria-label*='Phone']").first
                    if phone_elem.is_visible(timeout=1000):
                        phone_text = phone_elem.get_attribute("aria-label")
                        business["phone"] = phone_text.replace("Phone: ", "") if phone_text else None
                except:
                    pass
                    
            # Website
            try:
                web_elem = self.page.locator("a[data-item-id='authority']").first
                if web_elem.is_visible(timeout=1000):
                    business["website"] = web_elem.get_attribute("href")
            except:
                try:
                    web_elem = self.page.locator("a[aria-label*='Website']").first
                    if web_elem.is_visible(timeout=1000):
                        business["website"] = web_elem.get_attribute("href")
                except:
                    pass
                    
            # Opening hours
            try:
                hours_elem = self.page.locator("div[aria-label*='hours'], button[aria-label*='hours']").first
                if hours_elem.is_visible(timeout=1000):
                    business["opening_hours"] = hours_elem.get_attribute("aria-label")
            except:
                pass
                
            # URL and coordinates
            current_url = self.page.url
            business["google_maps_url"] = current_url
            
            # Extract coordinates from URL
            coord_match = re.search(r"@(-?[\d.]+),(-?[\d.]+)", current_url)
            if coord_match:
                business["latitude"] = float(coord_match.group(1))
                business["longitude"] = float(coord_match.group(2))
                
            # Extract place ID from URL
            place_match = re.search(r"place/[^/]+/([^/]+)", current_url)
            if place_match:
                business["place_id"] = place_match.group(1)
                
        except Exception as e:
            console.print(f"[dim red]Extraction error: {e}[/]")
            
        return business
    
    def search_area(
        self,
        query: str,
        latitude: float,
        longitude: float,
        max_results: int = 100
    ) -> list[dict]:
        """
        Search Google Maps in a specific area
        
        Args:
            query: Search query (e.g., "restaurants")
            latitude: Center latitude
            longitude: Center longitude
            max_results: Maximum results to collect
            
        Returns:
            List of business dictionaries
        """
        # Build URL with coordinates
        search_url = f"https://www.google.com/maps/search/{quote(query)}/@{latitude},{longitude},13z"
        
        console.print(f"[cyan]🔍 Searching: {query}[/]")
        console.print(f"[dim]📍 Area: {latitude}, {longitude}[/]")
        
        self._navigate_with_retry(search_url)
        self.random_delay(2, 4)
        
        self.accept_cookies()
        
        # Continue with normal search flow
        try:
            self.page.wait_for_selector(SELECTORS["results_container"], timeout=10000)
        except:
            console.print("[red]❌ No results found[/]")
            return []
            
        return self._collect_results(max_results)
        
    def _collect_results(self, max_results: int) -> list[dict]:
        """Collect results from current search page"""
        results = []
        
        scroll_count = min(max_results // 10, 20)
        self.scroll_results(scroll_count)
        
        links = self.page.locator(SELECTORS["result_link"]).all()
        total_links = min(len(links), max_results)
        console.print(f"[green]📍 Found {len(links)} listings[/]")
        
        if self.show_progress:
            with Progress(
                SpinnerColumn(),
                TextColumn("[progress.description]{task.description}"),
                BarColumn(),
                TaskProgressColumn(),
                console=console,
            ) as progress:
                task = progress.add_task("[cyan]Extracting...", total=total_links)
                
                for i, link in enumerate(links[:max_results]):
                    business = self._process_listing(link, i, total_links)
                    if business:
                        results.append(business)
                    progress.update(task, advance=1)
        else:
            for i, link in enumerate(links[:max_results]):
                business = self._process_listing(link, i, total_links)
                if business:
                    results.append(business)
                
        return results
