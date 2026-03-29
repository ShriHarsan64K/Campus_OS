"""
CampusOS Personalization Engine
================================
Scores events based on student's registration history and preferences.
Stored in DB via student profile — no external service needed.
"""
from typing import List, Dict
from collections import Counter
import logging

logger = logging.getLogger("campusos.personalization")

# Category similarity map — if student likes X, they might like Y
CATEGORY_AFFINITY = {
    "technical":    ["data_science", "research", "hackathon", "networking"],
    "data_science": ["technical", "research", "placement"],
    "hackathon":    ["technical", "data_science", "coding"],
    "networking":   ["technical", "placement", "data_science"],
    "cultural":     ["sports", "softskills"],
    "sports":       ["cultural"],
    "placement":    ["technical", "softskills", "research"],
    "research":     ["technical", "data_science", "library"],
    "softskills":   ["placement", "cultural"],
    "management":   ["placement", "softskills"],
}

# Keyword → category mapping (from event title/description)
KEYWORD_CATEGORIES = {
    "machine learning":  "data_science",
    "deep learning":     "data_science",
    "ai":                "technical",
    "neural":            "data_science",
    "data":              "data_science",
    "python":            "technical",
    "hackathon":         "hackathon",
    "coding":            "technical",
    "cybersecurity":     "technical",
    "iot":               "technical",
    "vlsi":              "technical",
    "robotics":          "technical",
    "networking":        "networking",
    "cisco":             "networking",
    "cultural":          "cultural",
    "music":             "cultural",
    "sports":            "sports",
    "cricket":           "sports",
    "placement":         "placement",
    "interview":         "placement",
    "research":          "research",
    "paper":             "research",
    "soft skills":       "softskills",
    "communication":     "softskills",
    "management":        "management",
    "startup":           "management",
}


class PersonalizationEngine:
    """
    Scores events for a student based on:
    1. Past registration history (category frequency)
    2. Department-based affinity
    3. Registration recency (recent = higher weight)
    """

    def get_recommendations(
        self,
        student: Dict,
        all_events: List[Dict],
        past_registrations: List[Dict],
        limit: int = 5,
    ) -> List[Dict]:
        """
        Return top N recommended events for the student.
        Each event gets a score 0.0-1.0 with explanation.
        """
        # Build preference profile from past registrations
        profile = self._build_profile(student, past_registrations)

        # Get IDs of already-registered events
        registered_ids = {
            r.get("event_id") or r.get("event", {}).get("event_id")
            for r in past_registrations
        }

        # Score each unregistered event
        scored = []
        for event in all_events:
            if event.get("event_id") in registered_ids:
                continue  # Skip already registered
            score, reason = self._score_event(event, profile)
            if score > 0:
                scored.append({
                    **event,
                    "_score":  score,
                    "_reason": reason,
                })

        # Sort by score descending
        scored.sort(key=lambda x: x["_score"], reverse=True)
        return scored[:limit]

    def _build_profile(self, student: Dict, registrations: List[Dict]) -> Dict:
        """Build a preference profile from past registrations + department."""
        category_counts = Counter()
        keyword_counts  = Counter()

        # Count categories from registrations
        for i, reg in enumerate(registrations):
            event = reg.get("event", {}) or {}
            category = event.get("category", "")
            if category:
                # Weight recent registrations higher
                weight = 1.0 + (i * 0.1)
                category_counts[category] += weight

            # Extract keywords from event title/description
            text = f"{event.get('title', '')} {event.get('description', '')}".lower()
            for kw, cat in KEYWORD_CATEGORIES.items():
                if kw in text:
                    keyword_counts[cat] += 0.5

        # Merge keyword signals into category counts
        for cat, count in keyword_counts.items():
            category_counts[cat] += count

        # Add department-based preferences
        dept = (student.get("department", "") or "").lower()
        if any(w in dept for w in ["computing", "cse", "computer"]):
            for cat in ["technical", "data_science", "hackathon"]:
                category_counts[cat] += 1.0
        elif any(w in dept for w in ["data science", "dsbs", "business"]):
            for cat in ["data_science", "management", "placement"]:
                category_counts[cat] += 1.0
        elif any(w in dept for w in ["ece", "electronics", "eee"]):
            for cat in ["technical", "networking"]:
                category_counts[cat] += 1.0
        elif any(w in dept for w in ["mechanical", "mech"]):
            for cat in ["technical", "research"]:
                category_counts[cat] += 1.0
        elif any(w in dept for w in ["mba", "management"]):
            for cat in ["management", "placement", "softskills"]:
                category_counts[cat] += 1.0

        return dict(category_counts)

    def _score_event(self, event: Dict, profile: Dict) -> tuple:
        """
        Score a single event against the student's profile.
        Returns (score 0.0-1.0, reason string)
        """
        category = event.get("category", "")
        title    = event.get("title", "").lower()
        desc     = event.get("description", "").lower()
        score    = 0.0
        reasons  = []

        # Direct category match
        if category in profile and profile[category] > 0:
            cat_score = min(profile[category] / 3.0, 0.5)
            score    += cat_score
            reasons.append(f"matches your interest in {category}")

        # Affinity categories
        for affinity_cat in CATEGORY_AFFINITY.get(category, []):
            if affinity_cat in profile and profile[affinity_cat] > 0:
                score   += 0.2
                reasons.append(f"similar to {affinity_cat} events you've attended")
                break

        # Keyword match in title/description
        text = f"{title} {desc}"
        for kw, cat in KEYWORD_CATEGORIES.items():
            if kw in text and cat in profile and profile[cat] > 0:
                score   += 0.15
                reasons.append(f"contains {kw}")
                break

        # Seats availability bonus (more seats = more accessible)
        seats_available = event.get("seats_total", 0) - event.get("seats_booked", 0)
        if seats_available > 50:
            score += 0.05

        return min(score, 1.0), " · ".join(reasons[:2]) if reasons else ""


# Singleton
personalization_engine = PersonalizationEngine()
