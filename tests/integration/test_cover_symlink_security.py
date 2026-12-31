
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


def create_symlink(
    target: Path,
    link: Path,
    *,
    target_is_directory: bool = False,
) -> None:
    """Crea un symlink o marca la prueba como omitida si no está permitido."""

    try:
        link.symlink_to(
            target,
            target_is_directory=target_is_directory,
        )
    except (OSError, NotImplementedError) as error:
        pytest.skip(f"No se pueden crear symlinks en este entorno: {error}")


def create_source_image(path: Path) -> Path:
    """Genera una imagen JPEG válida para las pruebas."""

    Image.new("RGB", (100, 100), (255, 0, 0)).save(
        path,
        format="JPEG",
    )

    return path


def create_system_directory(root: Path) -> Path:
    """Prepara un sistema con un archivo de juego."""

    root.mkdir(parents=True)

    (root / "Crash_Team_Racing.bin").write_bytes(
        b"fake-game-content",
    )

    return root


def test_associate_does_not_read_covers_from_symlink_images(
    tmp_path: Path,
    catalog_entry: CatalogEntry,
) -> None:
    """No debe asociar portadas ubicadas fuera del sistema mediante symlink."""

    system_directory = create_system_directory(tmp_path / "PS1")

    external_images = tmp_path / "external_images"
    external_images.mkdir()

    # Esta portada está fuera del directorio del sistema.
    Image.new("RGB", (100, 100), (255, 0, 0)).save(
        external_images / "Crash Team Racing.png",
        format="PNG",
    )

    # El directorio images apunta a una ubicación externa.
    create_symlink(
        external_images,
        system_directory / "images",
        target_is_directory=True,
    )

    service = AssociateGameAssetsService()

    assets = service.execute(
        system_directory,
        [catalog_entry],
    )

    assert len(assets) == 1
    assert assets[0].game_file_path is not None
    assert assets[0].cover_path is None
    assert assets[0].cover_candidates == ()
    assert not assets[0].ambiguous_cover


def test_update_rejects_symlink_images_directory(
    tmp_path: Path,
    catalog_entry: CatalogEntry,
    cover_converter: PngCoverConverter,
) -> None:
    """No debe escribir portadas cuando images es un symlink."""

    system_directory = create_system_directory(tmp_path / "PS1")

    external_images = tmp_path / "external_images"
    external_images.mkdir()

    create_symlink(
        external_images,
        system_directory / "images",
        target_is_directory=True,
    )

    associate_service = AssociateGameAssetsService()
    update_service = UpdateGameCoverService(cover_converter)

    asset = associate_service.execute(
        system_directory,
        [catalog_entry],
    )[0]

    source_image = create_source_image(
        tmp_path / "source.jpg",
    )

    with pytest.raises(ValueError):
        update_service.execute(
            system_directory,
            asset,
            source_image,
        )

    # No debe generarse ningún archivo fuera del sistema.
    assert list(external_images.iterdir()) == []


def test_update_rejects_symlink_system_directory(
    tmp_path: Path,
    catalog_entry: CatalogEntry,
    cover_converter: PngCoverConverter,
) -> None:
    """No debe actualizar portadas mediante una raíz simbólica."""

    real_system = create_system_directory(tmp_path / "PS1")

    (real_system / "images").mkdir()

    associate_service = AssociateGameAssetsService()
    update_service = UpdateGameCoverService(cover_converter)

    asset = associate_service.execute(
        real_system,
        [catalog_entry],
    )[0]

    system_symlink = tmp_path / "PS1_link"

    create_symlink(
        real_system,
        system_symlink,
        target_is_directory=True,
    )

    source_image = create_source_image(
        tmp_path / "source.jpg",
    )

    with pytest.raises(ValueError):
        update_service.execute(
            system_symlink,
            asset,
            source_image,
        )

    assert list((real_system / "images").iterdir()) == []
