from typing import List, Dict

# Knowledge base of common business niche variations (Section 7 of scratchpad)
CATEGORY_SYNONYMS: Dict[str, List[str]] = {
    "dentist": ["dentists", "dental clinic", "dental care", "orthodontist", "teeth whitening", "cosmetic dentistry"],
    "gym": ["gyms", "fitness center", "fitness club", "crossfit", "personal training", "workout studio", "strength training"],
    "clinic": ["clinics", "medical center", "polyclinic", "specialist clinic", "health clinic", "family health center"],
    "restaurant": ["restaurants", "cafes", "dining", "bistro", "eatery", "fast food", "grill"],
    "lawyer": ["lawyers", "attorney", "law firm", "advocate", "legal services", "solicitor"],
    "real estate": ["real estate agency", "property dealers", "realtors", "real estate consultants", "property management"],
    "salon": ["beauty salon", "hair salon", "barber shop", "spa and salon", "hairdresser", "skincare clinic"],
    "plumber": ["plumbing services", "emergency plumber", "plumbing contractor", "drain cleaning"],
    "contractor": ["general contractor", "home renovation", "construction company", "building contractor"],
    "hvac": ["hvac services", "air conditioning repair", "heating contractor", "ac repair"],
    "electrician": ["electrical contractor", "emergency electrician", "commercial electrician"],
    "car repair": ["auto repair", "car workshop", "auto mechanic", "auto body shop", "oil change"],
}

class QueryGenerator:
    """
    Expands niche searches into relevant variations for higher lead discovery yield.
    """
    @classmethod
    def generate_variations(cls, category: str, location: str, max_variations: int = 2) -> List[str]:
        cat_clean = category.strip().title()
        loc_clean = location.strip().title()
        primary_query = f"{cat_clean} in {loc_clean}"
        variations = [primary_query]

        cat_lower = category.lower().strip()

        # Search for matching synonym group
        matched_synonyms = []
        for key, synonyms in CATEGORY_SYNONYMS.items():
            if key in cat_lower or any(cat_lower == s.lower() for s in synonyms):
                matched_synonyms = synonyms
                break

        if matched_synonyms:
            for syn in matched_synonyms:
                syn_title = syn.title()
                candidate = f"{syn_title} in {loc_clean}"
                # Case-insensitive check to avoid duplicates like 'Dentists in Islamabad' and 'dentists in Islamabad'
                if candidate.lower() not in [v.lower() for v in variations]:
                    variations.append(candidate)
                    if len(variations) >= max_variations:
                        break
        else:
            # Generic variation if no specific category matched
            alt = f"Best {cat_clean} in {loc_clean}"
            if alt.lower() not in [v.lower() for v in variations]:
                variations.append(alt)

        return variations[:max_variations]
