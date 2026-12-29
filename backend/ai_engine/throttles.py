from rest_framework.throttling import UserRateThrottle


class AIRateThrottle(UserRateThrottle):
    """Rate limit expensive Gemini AI endpoints per authenticated user."""

    scope = "ai"
