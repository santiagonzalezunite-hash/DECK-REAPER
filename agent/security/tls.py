"""TLS configuration for DECK REMOTE AI."""

import ssl
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
CERT_DIR = BASE_DIR / "certificates"

CERT_FILE = CERT_DIR / "server.crt"
KEY_FILE = CERT_DIR / "server.key"


def create_server_context() -> ssl.SSLContext:
    """Create a TLS context for HTTPS servers."""

    if not CERT_FILE.is_file() or not KEY_FILE.is_file():
        raise FileNotFoundError(
            "TLS certificate or private key not found. "
            "Generate development certificates first."
        )

    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.minimum_version = ssl.TLSVersion.TLSv1_2
    context.load_cert_chain(
        certfile=str(CERT_FILE),
        keyfile=str(KEY_FILE),
    )

    return context
