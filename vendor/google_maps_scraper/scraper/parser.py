"""
Parser utilities for Google Maps data
"""
from __future__ import annotations

import re
from typing import Optional

# Multilingual category mappings (English -> translations)
CATEGORY_TRANSLATIONS = {
    "restaurant": [
        "restaurant", "restauracja", "restaurante", "ristorante", "gaststätte",
        "kuchnia", "cuisine", "cucina", "cocina", "küche",
    ],
    "cafe": [
        "cafe", "café", "kawiarnia", "caffè", "cafetería", "kaffeehaus",
        "coffee", "kawa", "kaffee", "caffè",
    ],
    "bar": [
        "bar", "pub", "tavern", "tawerna", "taverna", "kneipe",
    ],
    "hotel": [
        "hotel", "hostel", "motel", "inn", "pensjonat", "albergo", "gasthaus",
    ],
    "store": [
        "store", "shop", "sklep", "negozio", "tienda", "laden", "geschäft",
        "market", "supermarket", "centrum handlowe",
    ],
    "pizza": [
        "pizza", "pizzeria", "pizzerie",
    ],
    "fast_food": [
        "fast food", "fast-food", "szybka obsługa", "comida rápida", "schnellrestaurant",
    ],
    "bakery": [
        "bakery", "piekarnia", "panadería", "bäckerei", "panetteria", "forno",
    ],
}


def clean_phone(phone: str) -> Optional[str]:
    """Clean and format phone number"""
    if not phone:
        return None
    # Remove non-numeric characters except +
    cleaned = re.sub(r"[^\d+]", "", phone)
    return cleaned if cleaned else None


def clean_address(address: str) -> Optional[str]:
    """Clean address string"""
    if not address:
        return None
    # Remove "Address: " prefix if present
    address = re.sub(r"^Address:\s*", "", address, flags=re.IGNORECASE)
    return address.strip()


def parse_rating(rating_text: str) -> Optional[float]:
    """Parse rating from text like '4.5 stars'"""
    if not rating_text:
        return None
    match = re.search(r"([\d.]+)", rating_text)
    if match:
        try:
            return float(match.group(1))
        except ValueError:
            return None
    return None


def parse_reviews_count(reviews_text: str) -> Optional[int]:
    """Parse reviews count from text like '(234 reviews)'"""
    if not reviews_text:
        return None
    match = re.search(r"([\d,]+)", reviews_text)
    if match:
        try:
            return int(match.group(1).replace(",", ""))
        except ValueError:
            return None
    return None


def parse_coordinates_from_url(url: str) -> tuple[Optional[float], Optional[float]]:
    """Extract latitude and longitude from Google Maps URL"""
    if not url:
        return None, None
    match = re.search(r"@(-?[\d.]+),(-?[\d.]+)", url)
    if match:
        try:
            lat = float(match.group(1))
            lon = float(match.group(2))
            return lat, lon
        except ValueError:
            return None, None
    return None, None


def parse_place_id_from_url(url: str) -> Optional[str]:
    """Extract place ID from Google Maps URL"""
    if not url:
        return None
    # Try different URL patterns
    patterns = [
        r"place/[^/]+/([^/?]+)",
        r"place_id=([^&]+)",
        r"!1s([^!]+)",
    ]
    for pattern in patterns:
        match = re.search(pattern, url)
        if match:
            return match.group(1)
    return None


def normalize_business_data(business: dict) -> dict:
    """Normalize and clean business data"""
    return {
        "name": business.get("name", "").strip() if business.get("name") else None,
        "address": clean_address(business.get("address")),
        "phone": clean_phone(business.get("phone")),
        "website": business.get("website"),
        "rating": business.get("rating"),
        "reviews_count": business.get("reviews_count"),
        "category": business.get("category", "").strip() if business.get("category") else None,
        "opening_hours": business.get("opening_hours"),
        "latitude": business.get("latitude"),
        "longitude": business.get("longitude"),
        "google_maps_url": business.get("google_maps_url"),
        "place_id": business.get("place_id"),
    }


def get_category_keywords(category_type: str) -> list[str]:
    """Get all multilingual keywords for a category type"""
    category_lower = category_type.lower()

    # Check if it's a known category type
    if category_lower in CATEGORY_TRANSLATIONS:
        return CATEGORY_TRANSLATIONS[category_lower]

    # Check if the input matches any translation and return all related keywords
    for cat_type, translations in CATEGORY_TRANSLATIONS.items():
        if category_lower in translations:
            return translations

    # Return just the original if no match found
    return [category_lower]


def filter_businesses(
    businesses: list[dict],
    min_rating: Optional[float] = None,
    min_reviews: Optional[int] = None,
    has_website: bool = False,
    has_phone: bool = False,
    category_contains: Optional[str] = None,
) -> list[dict]:
    """
    Filter businesses by criteria (multilingual support)

    Args:
        businesses: List of business dictionaries
        min_rating: Minimum rating filter
        min_reviews: Minimum reviews count filter
        has_website: Only include businesses with website
        has_phone: Only include businesses with phone
        category_contains: Filter by category (supports English types like 'restaurant', 'cafe', etc.)

    Returns:
        Filtered list of businesses
    """
    filtered = []

    # Get multilingual keywords for category filter
    category_keywords = []
    if category_contains:
        category_keywords = get_category_keywords(category_contains)

    for biz in businesses:
        # Rating filter (skip only if rating exists and is below threshold)
        if min_rating is not None and min_rating > 0:
            rating = biz.get("rating")
            if rating is not None and rating < min_rating:
                continue

        # Reviews filter (skip only if reviews exist and are below threshold)
        if min_reviews is not None and min_reviews > 0:
            reviews = biz.get("reviews_count")
            if reviews is not None and reviews < min_reviews:
                continue

        # Website filter
        if has_website and not biz.get("website"):
            continue

        # Phone filter
        if has_phone and not biz.get("phone"):
            continue

        # Category filter (multilingual)
        if category_keywords:
            if not biz.get("category"):
                continue
            category_lower = biz["category"].lower()
            if not any(keyword in category_lower for keyword in category_keywords):
                continue

        filtered.append(biz)

    return filtered


def deduplicate_businesses(businesses: list[dict]) -> list[dict]:
    """Remove duplicate businesses based on name and address"""
    seen = set()
    unique = []
    
    for biz in businesses:
        # Create unique key from name and address
        key = (
            (biz.get("name") or "").lower().strip(),
            (biz.get("address") or "").lower().strip(),
        )
        
        if key not in seen and key != ("", ""):
            seen.add(key)
            unique.append(biz)
            
    return unique
