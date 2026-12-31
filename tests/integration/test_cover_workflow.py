
from pathlib import Path

import pytest
from PIL import Image

from sf3500_manager.application.services.associate_game_assets import (
    AssociateGameAssetsService,
)
from sf3500_manager.application.services.update_game_cover import (
    UpdateGameCoverService,
)
from sf3500_manager.domain.models.catalog_entry import CatalogEntry
from sf3500_manager.infrastructure.images.png_converter import PngCoverConverter


@pytest.fixture
def system_directory(tmp_path: Path) -> Path:
    """Prepara un sistema con un juego y su directorio de imágenes."""

    root = tmp_path / "PS1"
    images_directory = root / "images"

    root.mkdir()
    images_directory.mkdir()

    (root / "Crash_Team_Racing.bin").write_bytes(b"fake-game-content")

    return root


@pytest.fixture
def catalog_entry() -> CatalogEntry:
    return CatalogEntry(
        filename="Crash_Team_Racing.bin",
        title="Crash Team Racing",
        localized_title="Crash Team Racing",
        line_number=1,
        file_exists=True,
    )


@pytest.fixture
def cover_converter() -> PngCoverConverter:
    return PngCoverConverter()


def create_source_image(
    path: Path,
    color: tuple[int, int, int],
    size: tuple[int, int] = (640, 480),
) -> Path:
    """Genera una imagen JPEG de prueba."""

    Image.new("RGB", size, color).save(path, format="JPEG")

    return path


def assert_pixel_color(
    actual: tuple[int, ...] | float | None,
    expected: tuple[int, ...],
    tolerance: int = 2,
) -> None:
    """Comprueba un color RGB admitiendo pequeñas variaciones."""

    assert isinstance(actual, tuple), f"Valor de píxel no válido: {actual}"

    assert len(actual) == len(expected), (
        f"Dimensiones de color diferentes: {actual} != {expected}"
    )

    assert all(
        abs(actual_channel - expected_channel) <= tolerance
        for actual_channel, expected_channel in zip(actual, expected)
    ), f"Color obtenido {actual}, color esperado {expected}"


def test_complete_cover_workflow(
    tmp_path: Path,
    system_directory: Path,
    catalog_entry: CatalogEntry,
    cover_converter: PngCoverConverter,
) -> None:
    """Asocia un juego, actualiza su portada y vuelve a asociarla."""

    associate_service = AssociateGameAssetsService()
    update_service = UpdateGameCoverService(cover_converter)

    source_image = create_source_image(
        tmp_path / "crash-cover.jpg",
        (255, 0, 0),
    )

    # 1. Asociar inicialmente el juego sin portada.
    initial_assets = associate_service.execute(
        system_directory,
        [catalog_entry],
    )

    assert len(initial_assets) == 1

    asset = initial_assets[0]

    assert asset.game_file_path is not None
    assert asset.cover_path is None
    assert not asset.ambiguous_cover

    # 2. Actualizar la portada utilizando el conversor real.
    updated_asset = update_service.execute(
        system_directory,
        asset,
        source_image,
    )

    assert updated_asset.cover_path is not None
    assert not updated_asset.ambiguous_cover

    cover_path = Path(updated_asset.cover_path)

    assert cover_path.is_file()
    assert cover_path.parent.name.casefold() == "images"
    assert cover_path.suffix == ".png"

    # 3. Verificar el contenido real del PNG generado.
    with Image.open(cover_path) as image:
        assert image.format == "PNG"
        assert image.mode == "RGB"
        assert image.size == (640, 480)

        assert_pixel_color(
            image.getpixel((0, 0)),
            (255, 0, 0),
        )

    # 4. Volver a asociar los recursos desde el directorio.
    final_assets = associate_service.execute(
        system_directory,
        [catalog_entry],
    )

    assert len(final_assets) == 1

    final_asset = final_assets[0]

    assert final_asset.game_file_path == updated_asset.game_file_path
    assert final_asset.cover_path == str(cover_path)
    assert final_asset.cover_candidates == (str(cover_path),)
    assert not final_asset.ambiguous_cover


def test_replace_existing_cover_workflow(
    tmp_path: Path,
    system_directory: Path,
    catalog_entry: CatalogEntry,
    cover_converter: PngCoverConverter,
) -> None:
    """Reemplaza una portada existente sin cambiar su ruta."""

    associate_service = AssociateGameAssetsService()
    update_service = UpdateGameCoverService(cover_converter)

    first_source = create_source_image(
        tmp_path / "first-cover.jpg",
        (255, 0, 0),
    )

    second_source = create_source_image(
        tmp_path / "second-cover.jpg",
        (0, 0, 255),
    )

    # 1. Crear la primera portada.
    initial_asset = associate_service.execute(
        system_directory,
        [catalog_entry],
    )[0]

    first_updated_asset = update_service.execute(
        system_directory,
        initial_asset,
        first_source,
    )

    assert first_updated_asset.cover_path is not None

    original_cover_path = Path(first_updated_asset.cover_path)

    assert original_cover_path.is_file()

    # 2. Reemplazar la portada existente.
    replaced_asset = update_service.execute(
        system_directory,
        first_updated_asset,
        second_source,
    )

    assert replaced_asset.cover_path == str(original_cover_path)
    assert original_cover_path.is_file()

    # 3. Comprobar que el contenido realmente cambió.
    with Image.open(original_cover_path) as image:
        assert image.format == "PNG"
        assert image.mode == "RGB"

        assert_pixel_color(
            image.getpixel((0, 0)),
            (0, 0, 255),
        )

    # 4. Comprobar que la asociación sigue funcionando.
    final_asset = associate_service.execute(
        system_directory,
        [catalog_entry],
    )[0]

    assert final_asset.cover_path == str(original_cover_path)
    assert not final_asset.ambiguous_cover
