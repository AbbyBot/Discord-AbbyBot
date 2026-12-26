"""Image effects (pure, CPU-bound: the worker runs them in a thread)."""

import io

from PIL import Image, ImageFilter, ImageOps, UnidentifiedImageError

from abbybot_core.images import ImageEffect

# Refuse absurdly large images (decompression bombs) and keep outputs Discord-friendly.
Image.MAX_IMAGE_PIXELS = 40_000_000
MAX_OUTPUT_SIDE = 2048

_SEPIA = (
    0.393, 0.769, 0.189, 0,
    0.349, 0.686, 0.168, 0,
    0.272, 0.534, 0.131, 0,
)  # fmt: skip


class InvalidImageError(Exception):
    """The input is not a readable image (or is too large to decode safely)."""


def _load(data: bytes) -> Image.Image:
    try:
        with Image.open(io.BytesIO(data)) as source:
            source.seek(0)  # animated GIF/WebP: first frame only
            image = source.convert("RGBA")
    except (UnidentifiedImageError, Image.DecompressionBombError, OSError) as error:
        raise InvalidImageError(str(error)) from error
    image.thumbnail((MAX_OUTPUT_SIDE, MAX_OUTPUT_SIDE))
    return image


def _apply_rgb(image: Image.Image, effect: ImageEffect) -> Image.Image:
    rgb = image.convert("RGB")
    match effect:
        case ImageEffect.GRAYSCALE:
            return ImageOps.grayscale(rgb).convert("RGB")
        case ImageEffect.INVERT:
            return ImageOps.invert(rgb)
        case ImageEffect.SEPIA:
            return rgb.convert("RGB", _SEPIA)
        case ImageEffect.BLUR:
            radius = max(2, min(rgb.size) // 60)
            return rgb.filter(ImageFilter.GaussianBlur(radius))
        case ImageEffect.PIXELATE:
            block = max(4, min(rgb.size) // 32)
            small = rgb.resize(
                (max(1, rgb.width // block), max(1, rgb.height // block)), Image.Resampling.BILINEAR
            )
            return small.resize(rgb.size, Image.Resampling.NEAREST)


def apply_effect(data: bytes, effect: ImageEffect) -> bytes:
    """Apply ``effect`` and return a PNG. Transparency is preserved."""
    image = _load(data)
    result = _apply_rgb(image, effect)
    result.putalpha(image.getchannel("A"))
    output = io.BytesIO()
    result.save(output, format="PNG", optimize=True)
    return output.getvalue()
