import io

import pytest
from PIL import Image

from abbybot_core.images import ImageEffect
from abbybot_worker.effects import MAX_OUTPUT_SIDE, InvalidImageError, apply_effect


def make_png(
    size: tuple[int, int] = (64, 48), color: tuple[int, ...] = (200, 50, 10, 128)
) -> bytes:
    buffer = io.BytesIO()
    Image.new("RGBA", size, color).save(buffer, format="PNG")
    return buffer.getvalue()


def open_png(data: bytes) -> Image.Image:
    image = Image.open(io.BytesIO(data))
    assert image.format == "PNG"
    return image


@pytest.mark.parametrize("effect", list(ImageEffect))
def test_every_effect_returns_a_png_of_the_same_size(effect: ImageEffect) -> None:
    result = open_png(apply_effect(make_png(), effect))
    assert result.size == (64, 48)
    assert result.mode == "RGBA"
    assert result.getpixel((0, 0))[3] == 128  # transparency preserved


def test_grayscale_and_invert_change_colors() -> None:
    gray = open_png(apply_effect(make_png(color=(200, 50, 10, 255)), ImageEffect.GRAYSCALE))
    r, g, b, _ = gray.getpixel((0, 0))
    assert r == g == b
    inverted = open_png(apply_effect(make_png(color=(200, 50, 10, 255)), ImageEffect.INVERT))
    assert inverted.getpixel((0, 0))[:3] == (55, 205, 245)


def test_large_images_are_scaled_down() -> None:
    result = open_png(apply_effect(make_png(size=(4000, 1000)), ImageEffect.BLUR))
    assert max(result.size) == MAX_OUTPUT_SIDE


def test_animated_gif_uses_the_first_frame() -> None:
    frames = [Image.new("RGB", (10, 10), c) for c in ((255, 0, 0), (0, 0, 255))]
    buffer = io.BytesIO()
    frames[0].save(buffer, format="GIF", save_all=True, append_images=frames[1:])
    result = open_png(apply_effect(buffer.getvalue(), ImageEffect.INVERT))
    assert result.getpixel((5, 5))[:3] == (0, 255, 255)  # inverted red


def test_garbage_is_rejected() -> None:
    with pytest.raises(InvalidImageError):
        apply_effect(b"\x89PNG\r\n\x1a\nnot really a png", ImageEffect.SEPIA)


def test_decompression_bombs_are_rejected(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(Image, "MAX_IMAGE_PIXELS", 100)
    with pytest.raises(InvalidImageError):
        apply_effect(make_png(size=(200, 200)), ImageEffect.SEPIA)
