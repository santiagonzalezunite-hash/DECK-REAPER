import ipaddress
import os
from urllib.parse import urlsplit


def get_bind_address():
    value = os.getenv("DECK_AGENT_BIND_ADDRESS", "127.0.0.1").strip()
    try:
        address = ipaddress.IPv4Address(value)
    except ipaddress.AddressValueError as exc:
        raise ValueError("DECK_AGENT_BIND_ADDRESS debe ser una dirección IPv4") from exc
    if address.is_unspecified or address.is_multicast or not (address.is_loopback or address.is_private):
        raise ValueError("Usa loopback o una IPv4 privada; no se permite enlazar interfaces públicas o wildcard")
    return str(address)


def build_service_url(public_base_url, bind_address, port, token, suffix=""):
    if not token or "/" in token or suffix not in ("", "/", "/stream"):
        raise ValueError("Token o ruta de servicio inválidos")
    if public_base_url:
        parsed = urlsplit(public_base_url)
        if (
            parsed.scheme != "https"
            or not parsed.hostname
            or parsed.username
            or parsed.password
            or parsed.path not in ("", "/")
            or parsed.query
            or parsed.fragment
        ):
            raise ValueError("La URL pública del agente debe ser un origen HTTPS")
        base_url = public_base_url.rstrip("/")
    else:
        base_url = f"https://{bind_address}:{port}"
    return f"{base_url}/{token}{suffix}"


def redact_token(value, token):
    return value.replace(token, "[redacted]") if token else value


def is_allowed_browser_origin(origin, request_host, public_base_url=""):
    def origin_key(value):
        try:
            parsed = urlsplit(value)
            if (
                parsed.scheme != "https"
                or not parsed.hostname
                or parsed.username
                or parsed.password
                or parsed.path not in ("", "/")
                or parsed.query
                or parsed.fragment
            ):
                return None
            return (parsed.hostname.lower().rstrip("."), parsed.port or 443)
        except ValueError:
            return None

    received = origin_key(origin or "")
    if received is None:
        return False

    if public_base_url:
        return received == origin_key(public_base_url)

    expected = origin_key(f"https://{request_host or ''}")
    if received != expected:
        return False
    try:
        address = ipaddress.ip_address(urlsplit(f"https://{request_host}").hostname)
    except (ValueError, TypeError):
        return False
    return address.is_loopback or address.is_private
