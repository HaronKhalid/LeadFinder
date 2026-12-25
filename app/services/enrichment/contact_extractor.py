import re
from urllib.parse import urlparse, unquote
from typing import Dict, List, Set

EMAIL_REGEX = re.compile(
    r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,7}\b'
)

PHONE_REGEX = re.compile(
    r'(?:\+?\d{1,3}[-.\s]?)?\(?\d{2,4}\)?[-.\s]?\d{3,4}[-.\s]?\d{3,4}'
)

IGNORED_EMAIL_DOMAINS = {
    "example.com", "domain.com", "email.com", "wixpress.com",
    "sentry.io", "w3.org", "schema.org", "googleapis.com"
}

IGNORED_EMAIL_EXTENSIONS = {
    ".png", ".jpg", ".jpeg", ".gif", ".webp", ".svg", ".css", ".js"
}

class ContactExtractor:
    """
    Extracts public emails, phone numbers, WhatsApp links, and social profile links
    from HTML content and URLs (Sections 14 & 15).
    """

    @classmethod
    def extract_emails(cls, html_text: str, links: List[str]) -> List[str]:
        found: Set[str] = set()

        # 1. mailto: links
        for link in links:
            if link.lower().startswith("mailto:"):
                clean = link[7:].split("?")[0].strip().lower()
                clean = unquote(clean)
                if EMAIL_REGEX.match(clean):
                    found.add(clean)

        # 2. Text regex
        for email in EMAIL_REGEX.findall(html_text):
            clean = email.lower().strip()
            # Filter out assets / common invalid matches
            if any(clean.endswith(ext) for ext in IGNORED_EMAIL_EXTENSIONS):
                continue
            domain = clean.split("@")[-1]
            if domain in IGNORED_EMAIL_DOMAINS:
                continue
            found.add(clean)

        return sorted(list(found))

    @classmethod
    def extract_socials(cls, links: List[str]) -> Dict[str, str]:
        """
        Extract major social media links.
        """
        socials = {}
        for link in links:
            lower = link.lower()
            # Links come from third-party pages and are rendered as hrefs
            if not lower.startswith(("http://", "https://", "//")):
                continue
            if "facebook.com/" in lower and not any(x in lower for x in ["sharer", "share.php", "/dialog/"]):
                socials.setdefault("facebook", link)
            elif "instagram.com/" in lower and not any(x in lower for x in ["/p/", "/reel/"]):
                socials.setdefault("instagram", link)
            elif "linkedin.com/company" in lower or "linkedin.com/in/" in lower:
                socials.setdefault("linkedin", link)
            elif "twitter.com/" in lower or "//x.com/" in lower or "www.x.com/" in lower:
                if not any(x in lower for x in ["intent/tweet", "share"]):
                    socials.setdefault("twitter", link)
            elif "youtube.com/" in lower or "youtu.be/" in lower:
                socials.setdefault("youtube", link)
            elif "tiktok.com/@" in lower:
                socials.setdefault("tiktok", link)

        return socials

    @classmethod
    def extract_whatsapp(cls, links: List[str]) -> List[str]:
        wa = []
        for link in links:
            lower = link.lower()
            if lower.startswith("javascript:"):
                continue
            if "wa.me/" in lower or "api.whatsapp.com/send" in lower or "whatsapp://" in lower:
                wa.append(link)
        return wa
