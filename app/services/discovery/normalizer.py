import re
from urllib.parse import urlparse, parse_qsl, urlencode
from typing import Dict, Any, Optional

class Normalizer:
    """
    Standardizes raw discovery provider responses into canonical business fields.
    """

    @classmethod
    def clean_phone(cls, phone_str: Optional[str]) -> Optional[str]:
        if not phone_str:
            return None
        # Remove unwanted words Google Maps sometimes prefixes
        cleaned = re.sub(r'^(phone|tel|call):\s*', '', phone_str, flags=re.IGNORECASE).strip()
        # Ensure it has basic phone structure
        digits = re.sub(r'\D', '', cleaned)
        if len(digits) < 6:
            return None
        return cleaned

    @classmethod
    def clean_website(cls, url: Optional[str]) -> Optional[str]:
        if not url:
            return None
        url = url.strip()
        if not url.startswith("http://") and not url.startswith("https://"):
            url = f"https://{url}"
        
        parsed = urlparse(url)
        # Filter out Google Maps links mistakenly tagged as business website
        host = parsed.netloc.lower()
        if host.endswith("goo.gl") or ("google." in host and parsed.path.startswith("/maps")):
            return None

        # Standardize: drop trailing slash and tracking parameters, keep meaningful ones
        # (e.g. facebook.com/profile.php?id=123)
        query = urlencode([
            (k, v) for k, v in parse_qsl(parsed.query)
            if not k.lower().startswith("utm_") and k.lower() not in {"fbclid", "gclid"}
        ])
        clean_url = f"{parsed.scheme}://{parsed.netloc}{parsed.path}".rstrip("/")
        if query:
            clean_url = f"{clean_url}?{query}"
        return clean_url if parsed.netloc else None

    @classmethod
    def parse_maps_url(cls, url: Optional[str]) -> Dict[str, Any]:
        """
        Read the stable place identifier and the pin coordinates from a Maps URL.
        The `@lat,lng` part of a URL is the map viewport, not the business.
        """
        url = url or ""
        place = re.search(r"!1s(0x[0-9a-f]+:0x[0-9a-f]+)", url, re.I)
        pin = re.search(r"!3d(-?\d+\.\d+)!4d(-?\d+\.\d+)", url)
        return {
            "place_id": place.group(1) if place else None,
            "latitude": float(pin.group(1)) if pin else None,
            "longitude": float(pin.group(2)) if pin else None,
        }

    @classmethod
    def extract_city_from_address(cls, address: Optional[str], default_location: Optional[str] = None) -> Optional[str]:
        if not address:
            return default_location
        if default_location and default_location.lower() in address.lower():
            return default_location.strip().title()
        parts = [p.strip() for p in address.split(",") if p.strip()]
        if len(parts) >= 2:
            # Usually city is the second to last or last part
            candidate = parts[-2]
            # Strip postal codes from city candidate
            clean_candidate = re.sub(r'\d+', '', candidate).strip()
            if clean_candidate:
                return clean_candidate
        return default_location or (parts[0] if parts else None)

    @classmethod
    def normalize_record(cls, raw: Dict[str, Any], query: str, location: str, provider_name: str) -> Dict[str, Any]:
        """
        Produce a normalized business record dict ready for database ingestion.
        """
        name = (raw.get("name") or "").strip()
        raw_address = raw.get("address")
        
        # Cleaned fields
        phone = cls.clean_phone(raw.get("phone"))
        website = cls.clean_website(raw.get("website"))
        city = cls.extract_city_from_address(raw_address, default_location=location)

        # Numerical fields
        rating = raw.get("rating")
        try:
            rating = float(rating) if rating is not None else None
        except (ValueError, TypeError):
            rating = None

        reviews_count = raw.get("reviews_count") or raw.get("reviews") or 0
        try:
            reviews_count = int(reviews_count)
        except (ValueError, TypeError):
            reviews_count = 0

        # Coordinates
        maps = cls.parse_maps_url(raw.get("google_maps_url"))
        lat = maps["latitude"] if maps["latitude"] is not None else raw.get("latitude")
        lng = maps["longitude"] if maps["longitude"] is not None else raw.get("longitude")
        try:
            lat = float(lat) if lat is not None else None
            lng = float(lng) if lng is not None else None
        except (ValueError, TypeError):
            lat, lng = None, None

        place_id = raw.get("place_id") or raw.get("provider_business_id")
        # The scraper can return a URL segment ("@33.6,73.0,17z" or "data=...") as the ID
        if place_id and str(place_id).startswith(("@", "data=")):
            place_id = None
        place_id = maps["place_id"] or place_id

        country = raw.get("country")
        if not country and any(c in location.lower() for c in ("pakistan", "islamabad", "rawalpindi", "lahore", "karachi")):
            country = "Pakistan"
        
        return {
            "name": name,
            "category": raw.get("category") or query.title(),
            "address": raw_address,
            "city": city,
            "country": country,
            "phone": phone,
            "website": website,
            "email": raw.get("email"),
            "email_source": "google_maps" if raw.get("email") else None,
            "google_maps_url": raw.get("google_maps_url"),
            "google_place_id": place_id,
            "rating": rating,
            "review_count": reviews_count,
            "latitude": lat,
            "longitude": lng,
            "opening_hours": raw.get("opening_hours"),
            "raw_provider_data": raw,
            "provider": provider_name,
            "provider_business_id": place_id,
        }
