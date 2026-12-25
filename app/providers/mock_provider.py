import asyncio
import random
import re
import uuid
from typing import List, Dict, Any, Optional, Callable
from app.providers.base import DiscoveryProvider

class MockProvider(DiscoveryProvider):
    """
    Mock discovery provider for instant testing, rapid verification, and offline demos.
    Generates realistic local business lead data.
    """

    @property
    def name(self) -> str:
        return "mock"

    @property
    def display_name(self) -> str:
        return "Simulated / Mock Discovery Provider (Fast)"

    async def search(
        self,
        query: str,
        location: str,
        radius: Optional[int] = None,
        max_results: int = 20,
        progress_callback: Optional[Callable[[str, Dict[str, Any]], None]] = None
    ) -> List[Dict[str, Any]]:
        # The worker passes "<niche> in <location>"; keep only the niche for names
        query = re.split(r"\s+in\s+", query, maxsplit=1, flags=re.IGNORECASE)[0]
        results_count = min(max_results, random.randint(12, 25))
        
        if progress_callback:
            progress_callback("urls_found", {"count": results_count})

        results = []
        prefixes = ["Elite", "Prime", "Apex", "Nova", "Al-Razi", "Capital", "Metro", "Royal", "Silver", "Imperial", "Aesthetic", "Modern", "Beacon", "Crescent", "Zenith"]
        categories = [query.title(), f"{query.title()} Specialist", f"General {query.title()} Center"]

        for i in range(results_count):
            await asyncio.sleep(0.15)  # Slight delay to simulate progress
            name = f"{random.choice(prefixes)} {query.title()} {random.choice(['Clinic', 'Care', 'Associates', 'Studio', 'Hub', 'Group', 'Center', 'Pvt'])}"
            has_website = random.random() > 0.45  # ~55% have no website (great for high opportunity!)
            domain_name = name.lower().replace(" ", "").replace("&", "and")[:12] + ".com"
            has_phone = random.random() > 0.1
            rating = round(random.uniform(3.8, 5.0), 1)
            reviews = random.randint(15, 480)
            phone = f"+92 {random.randint(300, 349)} {random.randint(1000000, 9999999)}" if has_phone else None
            
            item = {
                "name": name,
                "category": random.choice(categories),
                "address": f"Sector {random.choice(['F-6', 'F-7', 'F-8', 'G-9', 'G-11', 'Blue Area', 'DHA Phase 2', 'Gulberg', 'Bahria Town'])}, {location}",
                "phone": phone,
                "website": f"https://www.{domain_name}" if has_website else None,
                "rating": rating,
                "reviews_count": reviews,
                "google_maps_url": f"https://maps.google.com/?cid={random.randint(1000000000, 9999999999)}",
                "place_id": f"mock_pid_{uuid.uuid4().hex[:12]}",
                "latitude": round(33.6844 + random.uniform(-0.05, 0.05), 5),
                "longitude": round(73.0479 + random.uniform(-0.05, 0.05), 5),
                "opening_hours": {
                    "Monday": "09:00 - 18:00",
                    "Tuesday": "09:00 - 18:00",
                    "Wednesday": "09:00 - 18:00",
                    "Thursday": "09:00 - 18:00",
                    "Friday": "09:00 - 13:00, 15:00 - 18:00",
                    "Saturday": "10:00 - 15:00",
                    "Sunday": "Closed"
                }
            }
            results.append(item)

            if progress_callback:
                progress_callback("progress", {
                    "current": i + 1,
                    "total": results_count,
                    "name": name
                })

        if progress_callback:
            progress_callback("done", {"count": len(results)})

        return results

    async def get_details(self, provider_business_id: str) -> Optional[Dict[str, Any]]:
        return None
