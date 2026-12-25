import math
from difflib import SequenceMatcher
from typing import Optional, Tuple
from sqlalchemy.orm import Session
from app.models.business import Business, BusinessSource

class Deduplicator:
    """
    Implements multi-signal deduplication according to Section 12 of scratchpad.
    Priority:
      1. same Place ID
      2. same phone
      3. same website
      4. same coordinates
      5. fuzzy name / address matching
    """

    @staticmethod
    def _calculate_distance_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
        """Haversine distance formula in kilometers"""
        R = 6371.0
        dlat = math.radians(lat2 - lat1)
        dlon = math.radians(lon2 - lon1)
        a = (math.sin(dlat / 2) ** 2 +
             math.cos(math.radians(lat1)) * math.cos(math.radians(lat2)) * math.sin(dlon / 2) ** 2)
        c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))
        return R * c

    @staticmethod
    def _text_similarity(str1: str, str2: str) -> float:
        if not str1 or not str2:
            return 0.0
        return SequenceMatcher(None, str1.lower().strip(), str2.lower().strip()).ratio()

    @classmethod
    def find_duplicate(cls, db: Session, normalized: dict) -> Tuple[Optional[Business], Optional[str]]:
        """
        Check if business exists. Returns (ExistingBusiness, reason_string) or (None, None).
        """
        place_id = normalized.get("google_place_id")
        phone = normalized.get("phone")
        website = normalized.get("website")
        lat = normalized.get("latitude")
        lng = normalized.get("longitude")
        name = normalized.get("name")
        address = normalized.get("address")

        # 1. Same Place ID
        if place_id:
            match = db.query(Business).filter(Business.google_place_id == place_id).first()
            if match:
                return match, "place_id"

        # 2. Same Phone number
        if phone:
            # Clean digits for comparison
            match = db.query(Business).filter(Business.phone == phone).first()
            if match:
                return match, "phone"

        # 3. Same Website domain
        if website:
            match = db.query(Business).filter(Business.website == website).first()
            # Branches of a chain share one website, so the name must agree too
            if match and cls._text_similarity(match.name, name) > 0.6:
                return match, "website"

        # 4. Same Coordinates within 50 meters (0.05 km)
        if lat is not None and lng is not None:
            # Candidate nearby businesses within bounding box
            candidates = db.query(Business).filter(
                Business.latitude.between(lat - 0.005, lat + 0.005),
                Business.longitude.between(lng - 0.005, lng + 0.005),
            ).all()

            for cand in candidates:
                if cand.latitude and cand.longitude:
                    dist = cls._calculate_distance_km(lat, lng, cand.latitude, cand.longitude)
                    if dist <= 0.05:  # within 50 meters
                        # Also confirm name has some resemblance
                        if cls._text_similarity(cand.name, name) > 0.6:
                            return cand, "coordinates_and_name"

        # 5. Fuzzy Name + Address matching
        if name and address:
            # Find businesses in the same city or with matching prefix
            first_word = name.split()[0] if name else ""
            if len(first_word) >= 3:
                candidates = db.query(Business).filter(Business.name.ilike(f"{first_word}%")).all()
                for cand in candidates:
                    name_sim = cls._text_similarity(cand.name, name)
                    addr_sim = cls._text_similarity(cand.address or "", address)
                    if name_sim >= 0.85 and addr_sim >= 0.65:
                        return cand, "fuzzy_name_address"

        return None, None
