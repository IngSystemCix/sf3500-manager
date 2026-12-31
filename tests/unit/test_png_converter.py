
from pathlib import Path

import pytest
from PIL import Image

from sf3500_manager.infrastructure.images.png_converter import (
    PngCoverConverter,
)


@pytest.mark.parametrize(
    "extension",
    [".png", ".jpg", ".jpeg", ".webp", ".bmp"],
)
def test_converts_all_supported_formats(
    tmp_path: Path,
    extension: str,
) -> None:
    source = tmp_path / f"source{extension}"
    destination = tmp_path / "images" / "cover.png"

    image = Image.new("RGB", (120, 80), "red")
    image.save(source)

    result = PngCoverConverter.convert(source, destination)

    assert result == destination
    assert destination.is_file()

    with Image.open(destination) as converted:
        assert converted.format == "PNG"
        assert converted.mode == "RGB"
        assert converted.size == (120, 80)


def test_converts_transparent_image_to_rgb(
    tmp_path: Path,
) -> None:
    source = tmp_path / "transparent.png"
    destination = tmp_path / "images" / "cover.png"

    image = Image.new("RGBA", (100, 100), (255, 0, 0, 128))
    image.save(source)

    PngCoverConverter.convert(source, destination)

    with Image.open(destination) as converted:
        assert converted.mode == "RGB"
        assert converted.getpixel((50, 50)) == (255, 0, 0)


def test_applies_exif_orientation(
    tmp_path: Path,
) -> None:
    source = tmp_path / "oriented.jpg"
    destination = tmp_path / "images" / "cover.png"

    image = Image.new("RGB", (80, 120), "blue")
    exif = Image.Exif()
    exif[274] = 6
    image.save(source, exif=exif)

    PngCoverConverter.convert(source, destination)

    with Image.open(destination) as converted:
        assert converted.size == (120, 80)


def test_rejects_destination_without_png_extension(
    tmp_path: Path,
) -> None:
    source = tmp_path / "source.jpg"
    destination = tmp_path / "images" / "cover.jpg"

    Image.new("RGB", (50, 50), "red").save(source)

    with pytest.raises(ValueError, match="extensión .png"):
        PngCoverConverter.convert(source, destination)

    assert not destination.exists()


def test_removes_temporary_file_after_conversion_failure(
    tmp_path: Path,
) -> None:
    source = tmp_path / "corrupt.jpg"
    destination_directory = tmp_path / "images"
    destination = destination_directory / "cover.png"

    destination_directory.mkdir()
    source.write_bytes(b"not-an-image")

    with pytest.raises(ValueError, match="No se pudo convertir"):
        PngCoverConverter.convert(source, destination)

    temporary_files = list(destination_directory.glob(".cover_*.png"))

    assert temporary_files == []
    assert not destination.exists()
