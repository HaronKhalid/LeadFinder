"""
Configuration for Google Maps Scraper
"""

CONFIG = {
    # Browser settings
    "headless": True,
    "timeout": 30000,  # milliseconds
    
    # Delays (anti-detection)
    "delay_min": 1.0,  # seconds
    "delay_max": 3.0,  # seconds
    "scroll_delay": 0.5,  # seconds between scrolls
    
    # Rate limiting
    "rate_limit": {
        "requests_per_minute": 20,  # max requests per minute
        "cooldown_after_error": 10,  # seconds to wait after error
        "max_consecutive_errors": 5,  # stop after this many errors in a row
    },
    
    # Retry settings
    "retry": {
        "max_retries": 3,  # max retry attempts per request
        "retry_delay": 2.0,  # seconds between retries
        "retry_backoff": 2.0,  # multiplier for each retry (exponential backoff)
        "retry_on_errors": [
            "timeout",
            "navigation",
            "network",
        ],
    },
    
    # Cache settings
    "cache": {
        "enabled": True,
        "cache_dir": ".cache",
        "ttl_hours": 24,  # cache expiration time
    },
    
    # Async settings
    "async": {
        "max_concurrent": 5,  # max concurrent browser pages
        "batch_size": 10,  # process URLs in batches
    },
    
    # Scraping settings
    "max_results": 100,  # max businesses to collect
    "language": "en",
    "region": "us",
    
    # Proxy settings
    "use_proxy": False,
    "proxy_file": "proxies.txt",
    
    # Export settings
    "export_format": "csv",  # csv, json, sheets
    "output_dir": "data",
    
    # Google Sheets (if using sheets export)
    "google_sheets": {
        "credentials_file": "credentials.json",
        "spreadsheet_name": "Google Maps Data",
    },
    
    # Progress display
    "show_progress": True,
}

# Google Maps URL templates
MAPS_URLS = {
    "search": "https://www.google.com/maps/search/{query}",
    "place": "https://www.google.com/maps/place/?q=place_id:{place_id}",
}

# Selectors for Google Maps
SELECTORS = {
    # Search results
    "results_container": "div[role='feed']",
    "result_item": "div[role='feed'] > div > div[jsaction]",
    "result_link": "a[href*='/maps/place/']",
    
    # Business details
    "name": "h1",
    "rating": "span[role='img'][aria-label*='stars']",
    "reviews_count": "span[aria-label*='reviews']",
    "category": "button[jsaction*='category']",
    "address": "button[data-item-id='address']",
    "phone": "button[data-item-id*='phone']",
    "website": "a[data-item-id='authority']",
    "hours": "div[aria-label*='hours']",
    
    # Alternative selectors (Google changes these often)
    "alt_address": "button[aria-label*='Address']",
    "alt_phone": "button[aria-label*='Phone']",
    "alt_website": "a[aria-label*='Website']",
}
