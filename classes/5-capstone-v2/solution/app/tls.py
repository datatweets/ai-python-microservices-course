"""Trust the corporate root certificate, so HTTPS calls work behind TLS inspection.

Many company networks re-sign HTTPS traffic with their own root CA. Windows and macOS
already trust it, but Python ships its own CA list (certifi) and does not. truststore
makes Python's `ssl` module use the operating-system store instead, which fixes httpx,
the Gemini SDK and the Pinecone SDK in one call. `ca_bundle` is the fallback when the
OS store doesn't have the certificate (for example inside a Linux container).
"""

from __future__ import annotations

import os
import ssl

import truststore

from app.config import Settings
from app.logging import get_logger

logger = get_logger(__name__)

_injected = False


def configure_tls(settings: Settings) -> None:
    """Use the OS certificate store for all HTTPS, plus `ca_bundle` if one is set."""
    global _injected
    if not _injected:
        truststore.inject_into_ssl()  # safe to call once per process; we guard repeats
        _injected = True
    if settings.ca_bundle:
        # Libraries that read these variables (requests, httpx, the Google SDKs) pick it up.
        os.environ.setdefault("SSL_CERT_FILE", settings.ca_bundle)
        os.environ.setdefault("REQUESTS_CA_BUNDLE", settings.ca_bundle)
        logger.info("Using extra CA bundle", extra={"fields": {"caBundle": settings.ca_bundle}})


def ssl_context(settings: Settings) -> ssl.SSLContext:
    """An SSL context that trusts the OS store and, if set, the `ca_bundle` file."""
    context = ssl.create_default_context()  # a truststore context once configure_tls ran
    if settings.ca_bundle:
        context.load_verify_locations(cafile=settings.ca_bundle)
    return context
