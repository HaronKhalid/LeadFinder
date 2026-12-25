import asyncio
import logging
from urllib.parse import urljoin, urlparse
from typing import Dict, Any, List, Optional
import httpx
from bs4 import BeautifulSoup
from sqlalchemy.orm import Session

from app.models.business import Business
from app.models.website import Website, Contact, SocialProfile
from app.services.enrichment.contact_extractor import ContactExtractor
from app.config import settings

logger = logging.getLogger(__name__)

CMS_PATTERNS = {
    "WordPress": ["wp-content", "wp-includes", "wordpress"],
    "Shopify": ["cdn.shopify.com", "myshopify.com"],
    "Wix": ["wix.com", "wixsite.com", "_wix_"],
    "Squarespace": ["squarespace.com", "static1.squarespace.com"],
    "Webflow": ["webflow.com", "assets.website-files.com"],
    "Next.js": ["/_next/", "__NEXT_DATA__"],
    "React": ["data-reactroot", "react-dom"],
}

PRIORITY_PATHS = [
    "/contact", "/contact-us", "/contactus",
    "/about", "/about-us",
    "/services", "/our-services",
    "/appointment", "/book", "/booking"
]

class WebsiteCrawler:
    """
    Asynchronous website crawler with page budget (Section 13 & 14).
    Extracts contacts, socials, technology stack, and website quality signals.
    """

    def __init__(self, max_pages: int = None, timeout: float = None):
        self.max_pages = max_pages or settings.MAX_CRAWL_PAGES
        self.timeout = timeout or settings.CRAWL_TIMEOUT_SEC

    async def _fetch_page(self, client: httpx.AsyncClient, url: str) -> Optional[tuple]:
        try:
            resp = await client.get(url, follow_redirects=True, timeout=self.timeout)
            if resp.status_code == 200 and "text/html" in resp.headers.get("content-type", ""):
                return resp.text, str(resp.url)
        except Exception as e:
            logger.debug(f"Failed to fetch {url}: {e}")
        return None

    def _detect_cms(self, html: str) -> Optional[str]:
        html_lower = html.lower()
        for cms, signatures in CMS_PATTERNS.items():
            if any(sig.lower() in html_lower for sig in signatures):
                return cms
        return "Custom / HTML"

    async def crawl_and_enrich(self, db: Session, business: Business) -> Dict[str, Any]:
        """
        Crawls the business website and enriches records in the database.
        """
        if not business.website:
            return {"status": "no_website"}

        raw_url = business.website.strip()
        parsed = urlparse(raw_url if "://" in raw_url else f"https://{raw_url}")
        base_domain = f"{parsed.scheme}://{parsed.netloc}"

        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        }

        all_emails: List[str] = []
        all_socials: Dict[str, str] = {}
        all_whatsapps: List[str] = []
        visited_urls: List[str] = []

        is_reachable = False
        has_ssl = parsed.scheme == "https"
        has_mobile_viewport = False
        detected_cms = None
        title = None
        meta_description = None
        has_contact_form = False
        has_booking_system = False

        async with httpx.AsyncClient(headers=headers, verify=False) as client:
            # 1. Fetch Homepage
            home_result = await self._fetch_page(client, base_domain)
            if home_result:
                is_reachable = True
                html, final_url = home_result
                visited_urls.append(final_url)
                soup = BeautifulSoup(html, "html.parser")

                # Parse meta signals
                if soup.title and soup.title.string:
                    title = soup.title.string.strip()[:450]
                
                desc_elem = soup.find("meta", attrs={"name": "description"}) or soup.find("meta", attrs={"property": "og:description"})
                if desc_elem and desc_elem.get("content"):
                    meta_description = desc_elem["content"].strip()[:500]

                viewport = soup.find("meta", attrs={"name": "viewport"})
                has_mobile_viewport = viewport is not None

                detected_cms = self._detect_cms(html)

                # Check forms & booking
                if soup.find("form"):
                    has_contact_form = True
                if any(k in html.lower() for k in ["booking", "calendly", "acuity", "schedule-appointment", "book-online"]):
                    has_booking_system = True

                # Extract links
                links = [a.get("href") for a in soup.find_all("a", href=True)]
                
                # Extract contacts & socials from homepage
                emails = ContactExtractor.extract_emails(soup.get_text(), links)
                all_emails.extend(emails)

                socials = ContactExtractor.extract_socials(links)
                all_socials.update(socials)

                whatsapps = ContactExtractor.extract_whatsapp(links)
                all_whatsapps.extend(whatsapps)

                # 2. Find priority pages to crawl within budget
                candidate_urls = []
                for link in links:
                    full_link = urljoin(final_url, link)
                    link_parsed = urlparse(full_link)
                    if link_parsed.netloc == parsed.netloc:
                        path_lower = link_parsed.path.lower()
                        if any(p in path_lower for p in PRIORITY_PATHS):
                            if full_link not in visited_urls and full_link not in candidate_urls:
                                candidate_urls.append(full_link)

                # Crawl additional candidate pages up to max_pages
                pages_to_crawl = candidate_urls[:self.max_pages - 1]
                sub_results = await asyncio.gather(
                    *(self._fetch_page(client, p_url) for p_url in pages_to_crawl)
                )
                for sub_result in sub_results:
                    if sub_result:
                        s_html, s_url = sub_result
                        visited_urls.append(s_url)
                        s_soup = BeautifulSoup(s_html, "html.parser")
                        s_links = [a.get("href") for a in s_soup.find_all("a", href=True)]

                        all_emails.extend(ContactExtractor.extract_emails(s_soup.get_text(), s_links))
                        all_socials.update(ContactExtractor.extract_socials(s_links))
                        all_whatsapps.extend(ContactExtractor.extract_whatsapp(s_links))

                        if s_soup.find("form"):
                            has_contact_form = True

        # Deduplicate emails
        unique_emails = sorted(list(set(all_emails)))

        # Update or create Website record in DB
        website_record = business.website_info
        if not website_record:
            website_record = Website(business_id=business.id, domain=parsed.netloc)
            db.add(website_record)

        website_record.domain = parsed.netloc
        website_record.is_reachable = is_reachable
        website_record.has_ssl = has_ssl
        website_record.has_mobile_viewport = has_mobile_viewport
        website_record.detected_cms = detected_cms
        website_record.title = title
        website_record.meta_description = meta_description
        website_record.has_contact_form = has_contact_form
        website_record.has_booking_system = has_booking_system
        website_record.crawled_pages_count = len(visited_urls)
        website_record.crawled_urls = visited_urls

        # If business has no email yet, populate with first discovered email
        if unique_emails and not business.email:
            business.email = unique_emails[0]
            business.email_source = "website_crawler"

        # Update Contacts
        existing_contacts = {c.value for c in business.contacts}
        for email in unique_emails:
            if email not in existing_contacts:
                db.add(Contact(
                    business_id=business.id,
                    type="email",
                    value=email,
                    source="website",
                    verified=True
                ))
                existing_contacts.add(email)

        for wa in set(all_whatsapps):
            if wa not in existing_contacts:
                db.add(Contact(
                    business_id=business.id,
                    type="whatsapp",
                    value=wa,
                    source="website",
                    verified=True
                ))
                existing_contacts.add(wa)

        # Update Social Profiles
        existing_platforms = {s.platform for s in business.social_profiles}
        for platform, url in all_socials.items():
            if platform not in existing_platforms:
                db.add(SocialProfile(
                    business_id=business.id,
                    platform=platform,
                    url=url
                ))
                existing_platforms.add(platform)

        db.commit()

        return {
            "is_reachable": is_reachable,
            "emails_found": unique_emails,
            "socials_found": all_socials,
            "crawled_pages": len(visited_urls),
            "cms": detected_cms
        }
