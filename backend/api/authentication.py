import hashlib

from rest_framework.authentication import BaseAuthentication, get_authorization_header
from rest_framework.exceptions import AuthenticationFailed

from backend.apps.authentication.models import ApiCredential


class HashedTokenAuthentication(BaseAuthentication):
    keyword = b"token"

    def authenticate(self, request):
        parts = get_authorization_header(request).split()
        if not parts or parts[0].lower() != self.keyword:
            return None
        if len(parts) != 2:
            raise AuthenticationFailed("Invalid token header.")

        try:
            token = parts[1].decode("utf-8")
        except UnicodeError as exc:
            raise AuthenticationFailed("Invalid token.") from exc

        token_hash = hashlib.sha256(token.encode("utf-8")).hexdigest()
        try:
            credential = ApiCredential.objects.select_related("user").get(
                token_hash=token_hash,
            )
        except ApiCredential.DoesNotExist as exc:
            raise AuthenticationFailed("Invalid token.") from exc

        if not credential.user.is_active:
            raise AuthenticationFailed("User inactive or deleted.")
        return credential.user, credential

    def authenticate_header(self, request):
        return "Token"
