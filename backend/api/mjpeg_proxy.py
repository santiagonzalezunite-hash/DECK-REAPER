import http.client
import logging
import re
import ssl
import time
from pathlib import Path
from urllib.parse import urlsplit

from django.conf import settings


logger = logging.getLogger(__name__)
STREAM_PATH = re.compile(r"/[A-Za-z0-9_-]{20,128}/stream\Z")
MJPEG_CONTENT_TYPE = re.compile(
    r"multipart/x-mixed-replace\s*;\s*boundary=(?:\"deckframe\"|deckframe)\Z",
    re.IGNORECASE,
)
UPSTREAM_CONNECT_TIMEOUT = 8


class MjpegProxyError(Exception):
    pass


class MjpegUpstream:
    def __init__(self, connection, response):
        self.connection = connection
        self.response = response
        self.headers = response.headers

    def read1(self, size):
        return self.response.read1(size)

    def read(self, size=-1):
        return self.response.read(size)

    def close(self):
        try:
            self.response.close()
        finally:
            self.connection.close()


def _validated_stream_path(source_url):
    try:
        parsed = urlsplit(source_url)
        hostname = (parsed.hostname or "").lower().rstrip(".")
        port = parsed.port
    except (TypeError, ValueError):
        return None

    if (
        parsed.scheme != "https"
        or hostname != "127.0.0.1"
        or port != 8765
        or parsed.username
        or parsed.password
        or parsed.query
        or parsed.fragment
        or not STREAM_PATH.fullmatch(parsed.path)
    ):
        return None
    return parsed.path


def open_local_mjpeg_upstream(source_url):
    stream_path = _validated_stream_path(source_url)
    if stream_path is None:
        logger.warning("Rejected invalid MJPEG upstream configuration.")
        raise MjpegProxyError("invalid upstream")

    certificate = Path(settings.BASE_DIR).parent / "agent/security/certificates/server.crt"
    tls_context = ssl.create_default_context(cafile=str(certificate))
    # The pinned development certificate identifies the LAN IP, not loopback.
    tls_context.check_hostname = False
    connection = http.client.HTTPSConnection(
        "127.0.0.1",
        8765,
        context=tls_context,
        timeout=UPSTREAM_CONNECT_TIMEOUT,
    )
    started_at = time.monotonic()
    try:
        connection.connect()
        upstream_socket = connection.sock
        if upstream_socket is None:
            raise MjpegProxyError("upstream connection closed during setup")
        connection.request(
            "GET",
            stream_path,
            headers={"Accept": "multipart/x-mixed-replace"},
        )
        response = connection.getresponse()
        if response.status != 200:
            logger.warning("MJPEG agent rejected the proxy request (HTTP %s).", response.status)
            raise MjpegProxyError("upstream rejected request")
        upstream_socket.settimeout(None)
        upstream = MjpegUpstream(connection, response)
    except MjpegProxyError:
        connection.close()
        raise
    except (http.client.HTTPException, OSError, ValueError) as exc:
        connection.close()
        logger.warning("MJPEG agent connection failed (%s).", type(exc).__name__)
        raise MjpegProxyError("upstream unavailable") from exc

    content_type = upstream.headers.get("Content-Type", "")
    if not MJPEG_CONTENT_TYPE.fullmatch(content_type):
        upstream.close()
        logger.warning("MJPEG agent returned an unexpected content type.")
        raise MjpegProxyError("invalid upstream content type")
    logger.info(
        "MJPEG proxy upstream connected in %.3f seconds.",
        time.monotonic() - started_at,
    )
    return upstream, content_type


def iter_upstream_chunks(upstream, chunk_size=65536):
    read_chunk = getattr(upstream, "read1", upstream.read)
    started_at = time.monotonic()
    bytes_forwarded = 0
    chunks_forwarded = 0
    end_reason = "eof"
    try:
        while True:
            chunk = read_chunk(chunk_size)
            if not chunk:
                break
            bytes_forwarded += len(chunk)
            chunks_forwarded += 1
            yield chunk
    except GeneratorExit:
        end_reason = "downstream_closed"
        raise
    except (OSError, http.client.HTTPException) as exc:
        end_reason = type(exc).__name__
        logger.warning("MJPEG upstream stream ended (%s).", type(exc).__name__)
    finally:
        upstream.close()
        logger.info(
            "MJPEG proxy stream ended after %.3f seconds: %s bytes in %s chunks (%s).",
            time.monotonic() - started_at,
            bytes_forwarded,
            chunks_forwarded,
            end_reason,
        )
