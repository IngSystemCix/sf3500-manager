
from pathlib import Path

import pytest
from PIL import Image

from sf3500_manager.application.services.update_game_cover import (
    UpdateGameCoverService,
)
from sf3500_manager.domain.models.catalog_entry import CatalogEntry
from sf3500_manager.domain.models.game_assets import GameAssets
from sf3500_manager.infrastructure.images.png_converter import PngCoverConverter


@pytest.fixture
def system_directory(tmp_path: Path) -> Path:
    """Prepara un sistema con su directorio de imágenes."""

    root = tmp_path / "PS1"
    images_directory = root / "images"

    images_directory.mkdir(parents=True)

    (root / "Crash_Team_Racing.bin").write_bytes(
        b"fake-game-content",
    )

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
def update_service() -> UpdateGameCoverService:
    return UpdateGameCoverService(PngCoverConverter())


def create_source_image(path: Path) -> Path:
    """Genera una imagen JPEG válida."""

    Image.new("RGB", (100, 100), (255, 0, 0)).save(
        path,
        format="JPEG",
    )

    return path


def create_png(path: Path, color: tuple[int, int, int]) -> Path:
    """Genera una portada PNG válida."""

    Image.new("RGB", (100, 100), color).save(
        path,
        format="PNG",
    )

    return path


def test_rejects_collision_without_current_cover(
    tmp_path: Path,
    system_directory: Path,
    catalog_entry: CatalogEntry,
    update_service: UpdateGameCoverService,
) -> None:
    """Rechaza sobrescribir una portada que ya existe."""

    images_directory = system_directory / "images"

    destination = create_png(
        images_directory / "Crash_Team_Racing.png",
        (0, 0, 255),
    )

    original_content = destination.read_bytes()

    source_image = create_source_image(
        tmp_path / "new-cover.jpg",
    )

    asset = GameAssets(
        entry=catalog_entry,
        game_file_path=str(system_directory / catalog_entry.filename),
        cover_path=None,
        cover_candidates=(),
        ambiguous_cover=False,
    )

    with pytest.raises(FileExistsError):
        update_service.execute(
            system_directory,
            asset,
            source_image,
        )

    # La portada existente debe conservarse intacta.
    assert destination.is_file()
    assert destination.read_bytes() == original_content

    # La imagen seleccionada tampoco debe modificarse.
    assert source_image.is_file()


def test_rejects_collision_and_preserves_current_cover(
    tmp_path: Path,
    system_directory: Path,
    catalog_entry: CatalogEntry,
    update_service: UpdateGameCoverService,
) -> None:
    """Conserva la portada actual cuando el nuevo destino está ocupado."""

    images_directory = system_directory / "images"

    current_cover = create_png(
        images_directory / "Old_Crash_Cover.png",
        (255, 0, 0),
    )

    destination = create_png(
        images_directory / "Crash_Team_Racing.png",
        (0, 0, 255),
    )

    current_content = current_cover.read_bytes()
    destination_content = destination.read_bytes()

    source_image = create_source_image(
        tmp_path / "new-cover.jpg",
    )

    asset = GameAssets(
        entry=catalog_entry,
        game_file_path=str(system_directory / catalog_entry.filename),
        cover_path=str(current_cover),
        cover_candidates=(str(current_cover),),
        ambiguous_cover=False,
    )

    with pytest.raises(FileExistsError):
        update_service.execute(
            system_directory,
            asset,
            source_image,
        )

    # La portada actual debe seguir existiendo sin modificaciones.
    assert current_cover.is_file()
    assert current_cover.read_bytes() == current_content

    # El archivo que genera la colisión tampoco debe modificarse.
    assert destination.is_file()
    assert destination.read_bytes() == destination_content

    # No debe desaparecer ninguna de las dos portadas.
    assert len(list(images_directory.glob("*.png"))) == 2


def test_allows_replacing_current_cover(
    tmp_path: Path,
    system_directory: Path,
    catalog_entry: CatalogEntry,
    update_service: UpdateGameCoverService,
) -> None:
    """Permite reemplazar la portada que ya pertenece al juego."""

    images_directory = system_directory / "images"

    current_cover = create_png(
        images_directory / "Crash_Team_Racing.png",
        (255, 0, 0),
    )

    original_content = current_cover.read_bytes()

    source_image = create_source_image(
        tmp_path / "replacement.jpg",
    )

    asset = GameAssets(
        entry=catalog_entry,
        game_file_path=str(system_directory / catalog_entry.filename),
        cover_path=str(current_cover),
        cover_candidates=(str(current_cover),),
        ambiguous_cover=False,
    )

    updated_asset = update_service.execute(
        system_directory,
        asset,
        source_image,
    )

    assert updated_asset.cover_path == str(current_cover)
    assert current_cover.is_file()

    # El contenido debe haber cambiado.
    assert current_cover.read_bytes() != original_content

    with Image.open(current_cover) as image:
        assert image.format == "PNG"
        assert image.mode == "RGB"
        assert image.size == (100, 100)

    # No deben quedar backups temporales.
    assert not list(images_directory.glob(".cover_backup_*"))


def test_rejects_update_when_cover_is_ambiguous(
    system_directory: Path,
    catalog_entry: CatalogEntry,
    update_service: UpdateGameCoverService,
    tmp_path: Path,
) -> None:
    """Rechaza la actualización cuando hay varias portadas asociadas."""

    images_directory = system_directory / "images"

    first_cover = images_directory / "Crash_Team_Racing_1.png"
    second_cover = images_directory / "Crash_Team_Racing_2.png"

    create_png(first_cover, (0, 0, 255))
    create_png(second_cover, (0, 255, 0))

    first_original = first_cover.read_bytes()
    second_original = second_cover.read_bytes()

    source_image = create_source_image(tmp_path / "new_cover.jpg")

    asset = GameAssets(
        entry=catalog_entry,
        game_file_path=None,
        cover_path=None,
        cover_candidates=(
            str(first_cover),
            str(second_cover),
        ),
        ambiguous_cover=True,
    )

    with pytest.raises(ValueError):
        update_service.execute(
            system_directory,
            asset,
            source_image,
        )

    assert first_cover.read_bytes() == first_original
    assert second_cover.read_bytes() == second_original
    assert len(list(images_directory.glob("*.png"))) == 2


def test_rejects_update_with_multiple_cover_candidates(
    system_directory: Path,
    catalog_entry: CatalogEntry,
    update_service: UpdateGameCoverService,
    tmp_path: Path,
) -> None:
    """Rechaza la actualización cuando existen varios candidatos."""

    images_directory = system_directory / "images"

    first_cover = images_directory / "Crash_Team_Racing_1.png"
    second_cover = images_directory / "Crash_Team_Racing_2.png"

    create_png(first_cover, (0, 0, 255))
    create_png(second_cover, (0, 255, 0))

    first_original = first_cover.read_bytes()
    second_original = second_cover.read_bytes()

    source_image = create_source_image(tmp_path / "new_cover.jpg")

    asset = GameAssets(
        entry=catalog_entry,
        game_file_path=None,
        cover_path=None,
        cover_candidates=(
            str(first_cover),
            str(second_cover),
        ),
        ambiguous_cover=False,
    )

    with pytest.raises(ValueError):
        update_service.execute(
            system_directory,
            asset,
            source_image,
        )

    assert first_cover.read_bytes() == first_original
    assert second_cover.read_bytes() == second_original
    assert len(list(images_directory.glob("*.png"))) == 2
