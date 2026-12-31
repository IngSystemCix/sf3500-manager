
from pathlib import Path

import pytest
from PIL import Image

from sf3500_manager.application.services.update_game_cover import (
    UpdateGameCoverService,
)
from sf3500_manager.domain.models.catalog_entry import CatalogEntry
from sf3500_manager.domain.models.game_assets import GameAssets


class FailingCoverConverter:
    """Simula una conversión que genera un archivo parcial y falla."""

    def convert(self, source: Path, destination: Path) -> Path:
        destination.write_bytes(b"PARTIAL_CORRUPTED_IMAGE")
        raise RuntimeError("Error simulado durante la conversión")


@pytest.fixture
def system_directory(tmp_path: Path) -> Path:
    """Prepara el directorio del sistema y su carpeta de imágenes."""

    system = tmp_path / "PS1"
    images = system / "images"
    images.mkdir(parents=True)

    return system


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
def update_service() -> UpdateGameCoverService:
    return UpdateGameCoverService(converter=FailingCoverConverter())


@pytest.fixture
def source_image(tmp_path: Path) -> Path:
    """Genera una imagen JPEG válida."""

    path = tmp_path / "new_cover.jpg"

    image = Image.new("RGB", (100, 100), color="red")
    image.save(path, format="JPEG")

    return path


def test_restores_existing_cover_when_conversion_fails(
    system_directory: Path,
    catalog_entry: CatalogEntry,
    update_service: UpdateGameCoverService,
    source_image: Path,
) -> None:
    """Restaura la portada original cuando falla la conversión."""

    images_directory = system_directory / "images"
    current_cover = images_directory / "Crash_Team_Racing.png"

    original_content = b"ORIGINAL_VALID_COVER"
    current_cover.write_bytes(original_content)

    asset = GameAssets(
        entry=catalog_entry,
        game_file_path=str(system_directory / catalog_entry.filename),
        cover_path=str(current_cover),
        cover_candidates=(str(current_cover),),
        ambiguous_cover=False,
    )

    with pytest.raises(RuntimeError, match="Error simulado"):
        update_service.execute(
            system_directory,
            asset,
            source_image,
        )

    # La portada original debe restaurarse exactamente.
    assert current_cover.is_file()
    assert current_cover.read_bytes() == original_content

    # No deben quedar respaldos temporales.
    assert not list(images_directory.glob(".cover_backup_*"))


def test_removes_partial_new_cover_when_conversion_fails(
    system_directory: Path,
    catalog_entry: CatalogEntry,
    update_service: UpdateGameCoverService,
    source_image: Path,
) -> None:
    """Elimina la portada parcial cuando falla una conversión nueva."""

    images_directory = system_directory / "images"

    asset = GameAssets(
        entry=catalog_entry,
        game_file_path=str(system_directory / catalog_entry.filename),
        cover_path=None,
        cover_candidates=(),
        ambiguous_cover=False,
    )

    destination = images_directory / "Crash_Team_Racing.png"

    with pytest.raises(RuntimeError, match="Error simulado"):
        update_service.execute(
            system_directory,
            asset,
            source_image,
        )

    # No debe quedar la portada incompleta.
    assert not destination.exists()

    # No deben quedar respaldos temporales.
    assert not list(images_directory.glob(".cover_backup_*"))

    # El directorio debe quedar vacío.
    assert list(images_directory.iterdir()) == []
