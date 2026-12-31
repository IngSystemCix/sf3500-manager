
from dataclasses import replace
from pathlib import Path

import pytest
from PIL import Image

from sf3500_manager.application.services.update_game_cover import (
    UpdateGameCoverService,
)
from sf3500_manager.domain.models.catalog_entry import CatalogEntry
from sf3500_manager.domain.models.game_assets import GameAssets
from sf3500_manager.infrastructure.images.png_converter import (
    PngCoverConverter,
)


@pytest.fixture
def system_directory(tmp_path: Path) -> Path:
    system = tmp_path / "PS1"
    system.mkdir(parents=True)
    return system


@pytest.fixture
def catalog_entry() -> CatalogEntry:
    return CatalogEntry(
        filename="CTR - Crash Team Racing (E).pbp",
        title="Crash Team Racing",
        localized_title="Crash Team Racing",
        line_number=1,
        file_exists=True,
    )


@pytest.fixture
def update_service() -> UpdateGameCoverService:
    return UpdateGameCoverService(converter=PngCoverConverter())


@pytest.fixture
def game_file(system_directory: Path, catalog_entry: CatalogEntry) -> Path:
    path = system_directory / catalog_entry.filename
    path.write_bytes(b"game file placeholder")
    return path


@pytest.fixture
def source_image(tmp_path: Path) -> Path:
    source = tmp_path / "source.jpg"
    Image.new("RGB", (120, 80), color="red").save(source, format="JPEG")
    return source


@pytest.mark.parametrize(
    "game_filename",
    [
        "../outside.pbp",
        "..\\outside.pbp",
        "Crash/../../outside.pbp",
        "Crash: Team? Racing*.pbp",
        "CON.pbp",
        "PRN.pbp",
        "AUX.pbp",
        "NUL.pbp",
        "COM1.pbp",
        "LPT1.pbp",
    ],
)
def test_generated_cover_remains_inside_images_directory(
    system_directory: Path,
    catalog_entry: CatalogEntry,
    update_service: UpdateGameCoverService,
    source_image: Path,
    game_filename: str,
):
    entry = replace(catalog_entry, filename=game_filename)

    asset = GameAssets(
        entry=entry,
        game_file_path=str(system_directory / game_filename),
        cover_path=None,
        cover_candidates=(),
        ambiguous_cover=False,
    )

    result = update_service.execute(
        system_directory,
        asset,
        source_image,
    )

    images_directory = system_directory / "images"

    assert result.cover_path is not None
    cover_path = Path(result.cover_path)

    assert cover_path.is_file()
    assert cover_path.parent.resolve() == images_directory.resolve()
    assert cover_path.suffix.lower() == ".png"


@pytest.mark.parametrize(
    ("game_filename", "expected_filename"),
    [
        ("   .pbp", None),
        ("///.pbp", None),
        ("\\\\\\.pbp", None),
        ("???***.pbp", "______.png"),
        (
            "CTR - Crash Team Racing (E).pbp",
            "CTR - Crash Team Racing (E).png",
        ),
    ],
)
def test_sanitizes_or_rejects_invalid_game_filenames(
    system_directory: Path,
    catalog_entry: CatalogEntry,
    update_service: UpdateGameCoverService,
    source_image: Path,
    game_filename: str,
    expected_filename: str | None,
):
    entry = replace(catalog_entry, filename=game_filename)

    asset = GameAssets(
        entry=entry,
        game_file_path=str(system_directory / game_filename),
        cover_path=None,
        cover_candidates=(),
        ambiguous_cover=False,
    )

    images_directory = system_directory / "images"

    if expected_filename is None:
        with pytest.raises(ValueError):
            update_service.execute(
                system_directory,
                asset,
                source_image,
            )

        assert not images_directory.exists() or list(
            images_directory.iterdir()
        ) == []
        return

    result = update_service.execute(
        system_directory,
        asset,
        source_image,
    )

    assert result.cover_path is not None
    cover_path = Path(result.cover_path)

    assert cover_path.name == expected_filename
    assert cover_path.parent.resolve() == images_directory.resolve()
    assert cover_path.is_file()


def test_rejects_current_cover_outside_images_directory(
    system_directory: Path,
    catalog_entry: CatalogEntry,
    update_service: UpdateGameCoverService,
    source_image: Path,
    game_file: Path,
    tmp_path: Path,
):
    external_cover = tmp_path / "external_cover.png"
    Image.new("RGB", (120, 80), color="blue").save(
        external_cover,
        format="PNG",
    )

    original_content = external_cover.read_bytes()

    asset = GameAssets(
        entry=catalog_entry,
        game_file_path=str(game_file),
        cover_path=str(external_cover),
        cover_candidates=(str(external_cover),),
        ambiguous_cover=False,
    )

    with pytest.raises(ValueError):
        update_service.execute(
            system_directory,
            asset,
            source_image,
        )

    assert external_cover.read_bytes() == original_content
    assert not (system_directory / "images").exists()


def test_rejects_missing_game_file_path(
    system_directory: Path,
    catalog_entry: CatalogEntry,
    update_service: UpdateGameCoverService,
    source_image: Path,
):
    asset = GameAssets(
        entry=catalog_entry,
        game_file_path=None,
        cover_path=None,
        cover_candidates=(),
        ambiguous_cover=False,
    )

    with pytest.raises(ValueError):
        update_service.execute(
            system_directory=system_directory,
            asset=asset,
            source_image=source_image,
        )

    assert not (system_directory / "images").exists()