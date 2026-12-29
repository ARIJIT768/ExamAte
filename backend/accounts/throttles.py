import hashlib

from rest_framework.throttling import SimpleRateThrottle


class DeviceFingerprintThrottle(SimpleRateThrottle):
    """
    Campus-friendly velocity throttle combining user/device fingerprint instead of hard-banning
    shared college hostel/campus NAT IPs.
    """

    scope = "device"

    def get_cache_key(self, request, view):
        fingerprint = (request.headers.get("X-Device-Fingerprint") or "").strip()
        if request.user and request.user.is_authenticated:
            ident = f"user:{request.user.id}"
            if fingerprint:
                fp_hash = hashlib.sha256(fingerprint.encode("utf-8")).hexdigest()[:16]
                ident = f"{ident}:fp:{fp_hash}"
            return self.cache_format % {"scope": self.scope, "ident": ident}

        if fingerprint:
            fp_hash = hashlib.sha256(fingerprint.encode("utf-8")).hexdigest()[:16]
            return self.cache_format % {"scope": self.scope, "ident": f"fp:{fp_hash}"}

        return self.cache_format % {"scope": self.scope, "ident": self.get_ident(request)}


class CampusSoftIPThrottle(SimpleRateThrottle):
    """High-ceiling soft IP throttle to catch automated bursts without blocking NAT campus networks."""

    scope = "campus_ip"

    def get_cache_key(self, request, view):
        return self.cache_format % {"scope": self.scope, "ident": self.get_ident(request)}
