"""Image processing domain: effects, limits and input validation (no imaging library here)."""

from enum import StrEnum


class ImageEffect(StrEnum):
    GRAYSCALE = "grayscale"
    INVERT = "invert"
    SEPIA = "sepia"
    BLUR = "blur"
    PIXELATE = "pixelate"


MAX_INPUT_BYTES = 8 * 1024 * 1024
# Seconds a user must wait between two image jobs (checked in the database: multi-node safe).
JOB_COOLDOWN_SECONDS = 10
OUTPUT_CONTENT_TYPE = "image/png"

_SIGNATURES: tuple[tuple[bytes, str], ...] = (
    (b"\x89PNG\r\n\x1a\n", "image/png"),
    (b"\xff\xd8\xff", "image/jpeg"),
    (b"GIF87a", "image/gif"),
    (b"GIF89a", "image/gif"),
)


def sniff_image_type(data: bytes) -> str | None:
    """The real content type from the file's first bytes (never trust names or headers)."""
    for signature, content_type in _SIGNATURES:
        if data.startswith(signature):
            return content_type
    if len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"
    return None


def input_key(job_id: str) -> str:
    return f"images/{job_id}/input"


def output_key(job_id: str) -> str:
    return f"images/{job_id}/output.png"
