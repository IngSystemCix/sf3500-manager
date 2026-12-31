
from pathlib import Path

import pytest
from PIL import Image, features

from sf3500_manager.infrastructure.images.png_converter import (
    PngCoverConverter,
)


@pytest.fixture
def converter() -> PngCoverConverter:
    return PngCoverConverter()


def create_image(
    path: Path,
    image_format: str,
    mode: str = "RGB",
    color: str | tuple = "red",
) -> Path:
    image = Image.new(mode, (120, 80), color=color)
    image.save(path, format=image_format)
    return path


def assert_valid_rgb_png(path: Path) -> None:
    assert path.is_file()

    with Image.open(path) as result:
        assert result.format == "PNG"
        assert result.mode == "RGB"
        assert result.size == (120, 80)
        result.verify()


def test_converts_valid_jpeg_to_rgb_png(
    converter: PngCoverConverter,
    tmp_path: Path,
):
    source = create_image(tmp_path / "cover.jpg", "JPEG")
    destination = tmp_path / "cover.png"

    result = converter.convert(source, destination)

    assert result == destination
    assert_valid_rgb_png(destination)


def test_converts_valid_webp_to_rgb_png(
    converter: PngCoverConverter,
    tmp_path: Path,
):
    if not features.check("webp"):
        pytest.skip("La instalación de Pillow no tiene soporte WebP")

    source = create_image(tmp_path / "cover.webp", "WEBP")
    destination = tmp_path / "cover.png"

    result = converter.convert(source, destination)

    assert result == destination
    assert_valid_rgb_png(destination)


def test_rejects_non_image_file_with_jpg_extension(
    converter: PngCoverConverter,
    tmp_path: Path,
):
    source = tmp_path / "fake.jpg"
    destination = tmp_path / "cover.png"

    source.write_bytes(b"This is not a valid image")

    with pytest.raises(ValueError):
        converter.convert(source, destination)

    assert not destination.exists()


def test_rejects_truncated_image(
    converter: PngCoverConverter,
    tmp_path: Path,
):
    valid_source = create_image(tmp_path / "valid.jpg", "JPEG")
    source = tmp_path / "truncated.jpg"
    destination = tmp_path / "cover.png"

    image_bytes = valid_source.read_bytes()
    source.write_bytes(image_bytes[: len(image_bytes) // 2])

    with pytest.raises(ValueError):
        converter.convert(source, destination)

    assert not destination.exists()


def test_converts_transparent_png_to_rgb_without_alpha(
    converter: PngCoverConverter,
    tmp_path: Path,
):
    source = create_image(
        tmp_path / "transparent.png",
        "PNG",
        mode="RGBA",
        color=(255, 0, 0, 128),
    )
    destination = tmp_path / "cover.png"

    result = converter.convert(source, destination)

    assert result == destination
    assert_valid_rgb_png(destination)

    with Image.open(destination) as image:
        assert image.mode != "RGBA"
        assert image.getbands() == ("R", "G", "B")
