"""Upload verification: magic-byte allowlist + ClamAV (clamd) scanning.

Magic-byte checks are always-on. AV is fail-open: if the clamd endpoint is
unavailable or times out, callers continue with a PENDING_SCAN status.
"""
import asyncio
import logging
import struct
from dataclasses import dataclass
from pathlib import Path

from backend.app.core.config import get_settings
from backend.app.models.enums import EVIDENCE_ALLOWED_TYPES

logger = logging.getLogger(__name__)

ALLOWED_EXTENSIONS: dict[str, set[str]] = {
    "image/png": {"png"},
    "image/jpeg": {"jpg", "jpeg"},
    "image/gif": {"gif"},
    "image/webp": {"webp"},
    "application/pdf": {"pdf"},
    "application/zip": {"zip"},
    "text/plain": {"txt", "log", "csv"},
    "video/mp4": {"mp4"},
    "video/quicktime": {"mov"},
}

# (mime, magic) — checked against the start of the file.
MAGIC_SIGNATURES: list[tuple[str, bytes]] = [
    ("image/png", b"\x89PNG\r\n\x1a\n"),
    ("image/jpeg", b"\xff\xd8\xff"),
    ("image/gif", b"GIF87a"),
    ("image/gif", b"GIF89a"),
    ("image/webp", b"RIFF"),
    ("application/pdf", b"%PDF-"),
    ("application/zip", b"PK\x03\x04"),
    ("application/zip", b"PK\x05\x06"),
    ("application/zip", b"PK\x07\x08"),
]

VIDEO_FTYP = {
    "video/mp4": {b"isom", b"mp42", b"avc1", b"mp41", b"M4V "},
    "video/quicktime": {b"qt  "},
}

TEXT_PRINTABLE_RATIO = 0.92
TEXT_SAMPLE_BYTES = 8192


@dataclass
class ScanResult:
    status: str  # CLEAN | INFECTED | ERROR
    signature: str | None = None
    error: str | None = None


class FileRejectedError(Exception):
    def __init__(self, detail: str, status_code: int = 415):
        super().__init__(detail)
        self.detail = detail
        self.status_code = status_code


def _looks_like_text(content: bytes) -> bool:
    sample = content[:TEXT_SAMPLE_BYTES]
    if not sample:
        return True
    printable = sum(
        1 for b in sample if b in (9, 10, 13) or 32 <= b < 127 or b >= 0x80
    )
    return (printable / len(sample)) >= TEXT_PRINTABLE_RATIO


def detect_mime(content: bytes) -> str | None:
    """Sniff the file's real type from magic bytes (extension-independent)."""
    head = content[:16]
    for mime, magic in MAGIC_SIGNATURES:
        if head.startswith(magic):
            if mime == "image/webp" and len(head) >= 12 and head[8:12] == b"WEBP":
                return mime
            return mime
    if len(head) >= 12 and head[4:8] == b"ftyp":
        brand = head[8:12]
        for mime, brands in VIDEO_FTYP.items():
            if brand in brands:
                return mime
    if _looks_like_text(content):
        return "text/plain"
    return None


def check_extension(filename: str, mime: str) -> bool:
    suffix = Path(filename).suffix.lower().lstrip(".")
    return suffix in ALLOWED_EXTENSIONS.get(mime, set())


def validate_upload(filename: str, content_type: str, content: bytes) -> None:
    """Always-on allowlist: declared MIME, extension, and magic must agree.

    Raises FileRejectedError on mismatch.
    """
    if content_type not in EVIDENCE_ALLOWED_TYPES:
        raise FileRejectedError(
            f"File type '{content_type}' not allowed", status_code=415
        )
    if not check_extension(filename, content_type):
        raise FileRejectedError(
            f"Extension of '{filename}' not allowed for {content_type}",
            status_code=415,
        )

    detected = detect_mime(content)
    if detected is None:
        raise FileRejectedError(
            "File content does not match any allowed type", status_code=415
        )
    if detected != content_type:
        raise FileRejectedError(
            f"File content ({detected}) does not match declared type "
            f"({content_type})",
            status_code=415,
        )


async def clamav_scan(
    content: bytes,
    host: str | None = None,
    port: int | None = None,
    timeout: float | None = None,
) -> ScanResult:
    """Scan via ClamAV clamd INSTREAM protocol.

    Fail-open: returns ERROR (never raises) on connection/timeout/protocol
    failures so uploads are not blocked by AV outage.
    """
    settings = get_settings()
    host = host or settings.AV_HOST
    port = port or settings.AV_PORT
    timeout = timeout if timeout is not None else settings.AV_TIMEOUT_SECONDS

    if not content:
        return ScanResult(status="CLEAN")

    try:
        reader, writer = await asyncio.wait_for(
            asyncio.open_connection(host, port), timeout=timeout
        )
    except (OSError, asyncio.TimeoutError) as exc:
        logger.warning("AV endpoint %s:%s unreachable: %s", host, port, exc)
        return ScanResult(status="ERROR", error=str(exc))

    try:
        writer.write(b"zINSTREAM\x00")
        for i in range(0, len(content), 8192):
            chunk = content[i : i + 8192]
            writer.write(struct.pack(">I", len(chunk)) + chunk)
        writer.write(struct.pack(">I", 0))
        await asyncio.wait_for(writer.drain(), timeout=timeout)

        raw = await asyncio.wait_for(reader.read(4096), timeout=timeout)
        response = raw.decode("utf-8", errors="replace").strip()
        writer.close()
        await writer.wait_closed()

        if response.startswith("stream:"):
            detail = response[len("stream:") :].strip()
            if detail == "OK":
                return ScanResult(status="CLEAN")
            return ScanResult(status="INFECTED", signature=detail)
        return ScanResult(status="ERROR", error=f"unexpected response: {response}")
    except (OSError, asyncio.TimeoutError, ConnectionError) as exc:
        logger.warning("AV scan failed (fail-open): %s", exc)
        return ScanResult(status="ERROR", error=str(exc))