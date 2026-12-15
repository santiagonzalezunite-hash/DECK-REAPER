import hashlib
import secrets

from backend.apps.authentication.models import ApiCredential


def issue_api_token(user):
    token = secrets.token_urlsafe(32)
    token_hash = hashlib.sha256(token.encode("utf-8")).hexdigest()
    ApiCredential.objects.update_or_create(
        user=user,
        defaults={"token_hash": token_hash},
    )
    return token
