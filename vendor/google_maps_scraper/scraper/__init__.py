"""
Scraper package
"""

from .maps import GoogleMapsScraper, RateLimiter, RetryHandler
from .async_maps import AsyncGoogleMapsScraper, AsyncRateLimiter, run_async_scraper
from .parser import (
    clean_phone,
    clean_address,
    parse_rating,
    parse_reviews_count,
    parse_coordinates_from_url,
    parse_place_id_from_url,
    normalize_business_data,
    filter_businesses,
    deduplicate_businesses,
)

__all__ = [
    # Sync
    "GoogleMapsScraper",
    "RateLimiter",
    "RetryHandler",
    # Async
    "AsyncGoogleMapsScraper",
    "AsyncRateLimiter",
    "run_async_scraper",
    # Parser
    "clean_phone",
    "clean_address",
    "parse_rating",
    "parse_reviews_count",
    "parse_coordinates_from_url",
    "parse_place_id_from_url",
    "normalize_business_data",
    "filter_businesses",
    "deduplicate_businesses",
]
