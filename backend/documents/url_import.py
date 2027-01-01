import hashlib
import ipaddress
import logging
import os
import socket
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urljoin, urlparse

import httpx
from django.conf import settings
from django.core.exceptions import ValidationError

from .services import EICAR_SIGNATURE, sanitize_filename

logger = logging.getLogger(__name__)


class UrlImportError(Exception):
    """Error raised when importing a PDF from an admin-submitted URL."""

    def __init__(self, message: str, *, permanent: bool = True, error_code: str = "url_import_error"):
        super().__init__(message)
        self.permanent = permanent
        self.error_code = error_code


@dataclass
class UrlDownloadResult:
    canonical_url: str
    filename: str
    sha256: str
    file_size: int
    content_type: str


def _is_forbidden_ip(ip_obj: ipaddress.IPv4Address | ipaddress.IPv6Address) -> bool:
    if ip_obj.is_private or ip_obj.is_loopback or ip_obj.is_link_local:
        return True
    if ip_obj.is_multicast or ip_obj.is_reserved or ip_obj.is_unspecified:
        return True
    if not ip_obj.is_global:
        return True
    return False


def _domain_matches_allowlist(hostname: str, allowlist: list[str]) -> bool:
    if not allowlist:
        return True
    host_l = hostname.lower().rstrip(".")
    for entry in allowlist:
        dom = entry.lower().strip().lstrip(".")
        if not dom:
            continue
        if host_l == dom or host_l.endswith(f".{dom}"):
            return True
    return False


def validate_safe_pdf_url(url: str) -> str:
    """Validate URL scheme, credentials, allowlist, hostname, and resolved DNS IPs against SSRF."""
    raw = (url or "").strip()
    if not raw:
        raise UrlImportError("URL is required.", error_code="empty_url")

    parsed = urlparse(raw)
    if parsed.username or parsed.password:
        raise UrlImportError("URLs containing embedded credentials are not allowed.", error_code="embedded_credentials")

    allow_http = bool(getattr(settings, "INGESTION_ALLOW_HTTP_URLS", False))
    allowed_schemes = {"https", "http"} if allow_http else {"https"}
    if parsed.scheme.lower() not in allowed_schemes:
        raise UrlImportError(
            f"Unsupported URL scheme '{parsed.scheme}'. HTTPS is required.",
            error_code="invalid_scheme",
        )

    hostname = (parsed.hostname or "").strip().lower()
    if not hostname:
        raise UrlImportError("URL is missing a valid hostname.", error_code="missing_host")

    if hostname in {"localhost", "localhost.localdomain"} or hostname.endswith((".local", ".internal", ".localhost")):
        raise UrlImportError("Local or internal hostnames are blocked.", error_code="ssrf_blocked_host")

    allowlist = list(getattr(settings, "INGESTION_URL_DOMAIN_ALLOWLIST", []) or [])
    if not _domain_matches_allowlist(hostname, allowlist):
        raise UrlImportError(
            f"Domain '{hostname}' is not in the configured INGESTION_URL_DOMAIN_ALLOWLIST.",
            error_code="domain_not_allowlisted",
        )

    port = parsed.port or (443 if parsed.scheme.lower() == "https" else 80)

    # Check literal IP first
    try:
        ip_literal = ipaddress.ip_address(hostname)
        if _is_forbidden_ip(ip_literal):
            raise UrlImportError("Target IP address falls in a blocked network range.", error_code="ssrf_blocked_ip")
    except ValueError:
        pass

    try:
        addr_infos = socket.getaddrinfo(hostname, port, type=socket.SOCK_STREAM)
    except OSError as exc:
        raise UrlImportError(f"Could not resolve hostname '{hostname}'.", permanent=False, error_code="dns_failed") from exc

    if not addr_infos:
        raise UrlImportError(f"No network addresses resolved for '{hostname}'.", permanent=False, error_code="dns_empty")

    for info in addr_infos:
        sockaddr = info[4]
        if not sockaddr:
            continue
        ip_str = str(sockaddr[0]).split("%")[0]
        try:
            ip_obj = ipaddress.ip_address(ip_str)
        except ValueError as exc:
            raise UrlImportError("Invalid resolved IP address.", error_code="invalid_resolved_ip") from exc
        if _is_forbidden_ip(ip_obj):
            raise UrlImportError(
                "Resolved IP address falls in a private, loopback, link-local, or reserved range.",
                error_code="ssrf_blocked_ip",
            )

    return raw


def download_pdf_from_url(url: str, dest_path: Path) -> UrlDownloadResult:
    """
    Stream a PDF from a validated URL to dest_path without loading large files into RAM.
    Manually validates every redirect hop against SSRF rules.
    """
    if not getattr(settings, "INGESTION_ALLOW_URL_IMPORT", True):
        raise UrlImportError("URL import is disabled on this server.", error_code="url_import_disabled")

    max_redirects = int(getattr(settings, "INGESTION_MAX_REDIRECTS", 3))
    timeout_sec = float(getattr(settings, "INGESTION_DOWNLOAD_TIMEOUT_SECONDS", 120))
    max_mb = int(getattr(settings, "DOCLING_MAX_FILE_MB", 100))
    max_bytes = max_mb * 1024 * 1024

    current_url = validate_safe_pdf_url(url)
    timeout = httpx.Timeout(connect=10.0, read=timeout_sec, write=15.0, pool=10.0)

    with httpx.Client(follow_redirects=False, timeout=timeout) as client:
        for hop in range(max_redirects + 1):
            validate_safe_pdf_url(current_url)
            try:
                with client.stream("GET", current_url, headers={"Accept": "application/pdf,*/*;q=0.8"}) as resp:
                    if resp.status_code in {301, 302, 303, 307, 308}:
                        location = resp.headers.get("Location")
                        if not location:
                            raise UrlImportError("Redirect response missing Location header.", error_code="invalid_redirect")
                        if hop >= max_redirects:
                            raise UrlImportError("Too many redirects while downloading PDF.", error_code="too_many_redirects")
                        current_url = urljoin(current_url, location)
                        continue

                    if resp.status_code in {408, 429, 500, 502, 503, 504}:
                        raise UrlImportError(
                            f"Remote server temporarily returned HTTP {resp.status_code}.",
                            permanent=False,
                            error_code=f"http_{resp.status_code}",
                        )
                    if resp.status_code >= 400:
                        raise UrlImportError(
                            f"Remote server returned HTTP {resp.status_code}.",
                            permanent=True,
                            error_code=f"http_{resp.status_code}",
                        )

                    content_length = resp.headers.get("Content-Length")
                    if content_length and content_length.isdigit() and int(content_length) > max_bytes:
                        raise UrlImportError(
                            f"Remote PDF exceeds maximum allowed size of {max_mb} MB.",
                            permanent=True,
                            error_code="file_too_large",
                        )

                    content_type = (resp.headers.get("Content-Type") or "").split(";")[0].strip().lower()
                    if content_type and content_type not in {
                        "application/pdf",
                        "application/x-pdf",
                        "application/octet-stream",
                        "binary/octet-stream",
                    }:
                        raise UrlImportError(
                            f"Unexpected content type '{content_type}'. Only PDF downloads are allowed.",
                            permanent=True,
                            error_code="invalid_content_type",
                        )

                    sha = hashlib.sha256()
                    total_bytes = 0
                    first_bytes = bytearray()
                    dest_path.parent.mkdir(parents=True, exist_ok=True)
                    try:
                        with open(dest_path, "wb") as out_fh:
                            for chunk in resp.iter_bytes(chunk_size=65536):
                                if not chunk:
                                    continue
                                total_bytes += len(chunk)
                                if total_bytes > max_bytes:
                                    raise UrlImportError(
                                        f"Remote PDF exceeds maximum allowed size of {max_mb} MB.",
                                        permanent=True,
                                        error_code="file_too_large",
                                    )
                                if len(first_bytes) < 5:
                                    need = 5 - len(first_bytes)
                                    first_bytes.extend(chunk[:need])
                                    if len(first_bytes) >= 5 and bytes(first_bytes[:5]) != b"%PDF-":
                                        raise UrlImportError(
                                            "Downloaded content does not start with a valid %PDF- header.",
                                            permanent=True,
                                            error_code="invalid_pdf_magic",
                                        )
                                if EICAR_SIGNATURE in chunk:
                                    raise UrlImportError(
                                        "Downloaded file failed malware screening.",
                                        permanent=True,
                                        error_code="malware_flagged",
                                    )
                                sha.update(chunk)
                                out_fh.write(chunk)
                    except Exception:
                        if dest_path.exists():
                            dest_path.unlink(missing_ok=True)
                        raise

                    if total_bytes == 0 or bytes(first_bytes[:5]) != b"%PDF-":
                        if dest_path.exists():
                            dest_path.unlink(missing_ok=True)
                        raise UrlImportError(
                            "Downloaded content is empty or not a valid PDF.",
                            permanent=True,
                            error_code="invalid_pdf_magic",
                        )

                    parsed_final = urlparse(current_url)
                    raw_name = os.path.basename(parsed_final.path) or "imported_document.pdf"
                    clean_name = sanitize_filename(raw_name)
                    return UrlDownloadResult(
                        canonical_url=current_url,
                        filename=clean_name,
                        sha256=sha.hexdigest(),
                        file_size=total_bytes,
                        content_type=content_type or "application/pdf",
                    )
            except httpx.TimeoutException as exc:
                raise UrlImportError("Timed out while downloading PDF from URL.", permanent=False, error_code="download_timeout") from exc
            except httpx.HTTPError as exc:
                raise UrlImportError(f"Network error downloading PDF: {exc}", permanent=False, error_code="network_error") from exc

    raise UrlImportError("Failed to download PDF within redirect limit.", error_code="too_many_redirects")
