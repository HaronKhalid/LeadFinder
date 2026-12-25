from typing import Dict, Any, List
from sqlalchemy.orm import Session
from app.models.business import Business
from app.models.lead_score import LeadScore
from app.config import settings

class LeadScorer:
    """
    Lead Intelligence & Opportunity Scoring Engine (Sections 16, 17, 18, 19).
    Calculates sales opportunity, digital presence, and prioritized lead tier.
    """

    @classmethod
    def calculate_score(cls, business: Business) -> Dict[str, Any]:
        weights = settings.SCORING_WEIGHTS
        high_value_cats = settings.HIGH_VALUE_CATEGORIES

        score = 0
        reasons: List[str] = []
        pitch_angles: List[str] = []

        website_opp = 0
        business_strength = 0
        contactability = 0
        digital_presence = 0

        # 1. Website Opportunity Analysis
        has_website = bool(business.website and business.website.strip())
        website_info = business.website_info

        if not has_website:
            score += weights.get("no_website", 40)
            website_opp = 100
            reasons.append("No active website detected (+40 pts opportunity)")
            pitch_angles.append("Pitch full-suite web design & lead generation landing page")
        else:
            # Analyze website quality if enriched
            if website_info:
                if not website_info.is_reachable:
                    score += 30
                    website_opp = 90
                    reasons.append("Existing website domain is unreachable/broken (+30 pts)")
                    pitch_angles.append("Pitch emergency site rebuild and hosting migration")
                elif not website_info.has_mobile_viewport:
                    score += 20
                    website_opp = 70
                    reasons.append("Website is not mobile-optimized (+20 pts)")
                    pitch_angles.append("Pitch mobile-first responsive redesign")
                elif not website_info.has_contact_form:
                    score += 10
                    website_opp = 50
                    reasons.append("No clear contact/lead capture form on website (+10 pts)")
                    pitch_angles.append("Pitch conversion rate optimization & booking widget")
                else:
                    website_opp = 30
            else:
                website_opp = 40

        # 2. Business Strength (Reviews & Rating)
        review_count = business.review_count or 0
        rating = business.rating or 0.0

        if review_count >= 100:
            score += weights.get("reviews_100_plus", 15)
            business_strength += 55
            reasons.append(f"Highly established business: {review_count} reviews (+15 pts)")
        elif review_count >= 50:
            score += weights.get("reviews_50_plus", 10)
            business_strength += 40
            reasons.append(f"Proven client base: {review_count} reviews (+10 pts)")
        elif review_count >= 10:
            score += 5
            business_strength += 25
            reasons.append(f"Active reviews: {review_count} reviews (+5 pts)")
        else:
            business_strength += 10

        if rating >= 4.0:
            score += weights.get("rating_4_plus", 10)
            business_strength += 45
            reasons.append(f"Strong reputation: {rating} stars rating (+10 pts)")
        elif rating > 0:
            business_strength += 20

        # 3. Contactability
        has_phone = bool(business.phone and business.phone.strip())
        has_email = bool(business.email and business.email.strip())
        has_whatsapp = any(c.type == "whatsapp" for c in business.contacts)

        if has_phone:
            score += weights.get("phone_available", 10)
            contactability += 50
            reasons.append("Direct phone number available for outreach (+10 pts)")

        if has_email:
            score += 10
            contactability += 35
            reasons.append(f"Direct business email available: {business.email} (+10 pts)")

        if has_whatsapp:
            contactability += 15
            reasons.append("WhatsApp channel active for direct sales pitch")

        # 4. Social & Digital Presence
        social_count = len(business.social_profiles)
        if social_count > 0:
            score += weights.get("social_presence", 5)
            digital_presence += min(100, social_count * 30)
            social_names = ", ".join([s.platform.title() for s in business.social_profiles])
            reasons.append(f"Active social profiles detected ({social_names}) (+5 pts)")
        else:
            digital_presence = 15

        # 5. Category Value
        cat_lower = (business.category or "").lower()
        if any(hvc in cat_lower for hvc in high_value_cats):
            score += weights.get("high_value_category", 15)
            reasons.append(f"High-ticket service category '{business.category}' (+15 pts)")
            if not has_website:
                pitch_angles.append(f"High-ROI pitch: Local {business.category} customers search on Google first")

        # Cap overall score between 0 and 100
        overall = min(100, max(0, score))

        # Classification (Section 19)
        if overall >= 90:
            priority = "HOT"
        elif overall >= 70:
            priority = "HIGH"
        elif overall >= 50:
            priority = "MEDIUM"
        else:
            priority = "LOW"

        # Provide fallback pitch angle if empty
        if not pitch_angles:
            pitch_angles.append("Introduce SEO and local map pack optimization to boost ranking")

        return {
            "overall_score": overall,
            "priority": priority,
            "website_opportunity": min(100, website_opp),
            "business_strength": min(100, business_strength),
            "contactability_score": min(100, contactability),
            "digital_presence_score": min(100, digital_presence),
            "score_reasons": reasons,
            "pitch_angles": pitch_angles,
        }

    @classmethod
    def score_and_save(cls, db: Session, business: Business) -> LeadScore:
        """
        Calculates and persists lead score for a given business.
        """
        calc = cls.calculate_score(business)
        
        lead_score = business.lead_score
        if not lead_score:
            lead_score = LeadScore(business_id=business.id)
            db.add(lead_score)

        lead_score.overall_score = calc["overall_score"]
        lead_score.priority = calc["priority"]
        lead_score.website_opportunity = calc["website_opportunity"]
        lead_score.business_strength = calc["business_strength"]
        lead_score.contactability_score = calc["contactability_score"]
        lead_score.digital_presence_score = calc["digital_presence_score"]
        lead_score.score_reasons = calc["score_reasons"]
        lead_score.pitch_angles = calc["pitch_angles"]

        db.commit()
        db.refresh(lead_score)
        return lead_score
