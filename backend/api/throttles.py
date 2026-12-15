from rest_framework.throttling import SimpleRateThrottle


class IpRateThrottle(SimpleRateThrottle):
    def get_cache_key(self, request, view):
        return self.cache_format % {
            "scope": self.scope,
            "ident": self.get_ident(request),
        }


class LoginThrottle(IpRateThrottle):
    scope = "login"


class RegistrationThrottle(IpRateThrottle):
    scope = "registration"
