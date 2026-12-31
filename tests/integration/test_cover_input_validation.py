
from pathlib import Path

import pytest

from sf3500_manager.application.services.update_game_cover import (
    UpdateGameCoverService,
)
from sf3500_manager.domain.models.catalog_entry import CatalogEntry
from sf3500_manager.domain.models.game_assets import GameAssets


class TrackingConverter:
    """Permite comprobar si el servicio intenta iniciar la conversión."""

    def __init__(self):
        self.called = False

    def convert(self, source: Path, destination: Path) -> Path:
        self.called = True
        raise RuntimeError("El conversor no debería ejecutarse")


@pytest.fixture
def system_directory(tmp_path: Path) -> Path:
    system = tmp_path / "PS1"
    (system / "images").mkdir(parents=True)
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
def asset(catalog_entry: CatalogEntry) -> GameAssets:
    return GameAssets(
        entry=catalog_entry,
        game_file_path=None,
        cover_path=None,
        cover_candidates=(),
        ambiguous_cover=False,
    )


@pytest.fixture
def converter() -> TrackingConverter:
    return TrackingConverter()


@pytest.fixture
def update_service(
    converter: TrackingConverter,
) -> UpdateGameCoverService:
    return UpdateGameCoverService(converter=converter)


def test_rejects_nonexistent_source_file(
    system_directory: Path,
    asset: GameAssets,
    update_service: UpdateGameCoverService,
    converter: TrackingConverter,
    tmp_path: Path,
):
    source = tmp_path / "missing.jpg"

    with pytest.raises(ValueError):
        update_service.execute(system_directory, asset, source)

    assert not converter.called
    assert list((system_directory / "images").iterdir()) == []


def test_rejects_directory_as_source_file(
    system_directory: Path,
    asset: GameAssets,
    update_service: UpdateGameCoverService,
    converter: TrackingConverter,
    tmp_path: Path,
):
    source_directory = tmp_path / "source_directory"
    source_directory.mkdir()

    with pytest.raises(ValueError):
        update_service.execute(
            system_directory,
            asset,
            source_directory,
        )

    assert not converter.called
    assert list((system_directory / "images").iterdir()) == []


def test_rejects_nonexistent_system_directory(
    asset: GameAssets,
    update_service: UpdateGameCoverService,
    converter: TrackingConverter,
    tmp_path: Path,
):
    invalid_system = tmp_path / "missing_system"
    source = tmp_path / "source.jpg"
    source.write_bytes(b"source")

    with pytest.raises(ValueError):
        update_service.execute(invalid_system, asset, source)

    assert not converter.called
    assert not invalid_system.exists()


def test_rejects_file_as_system_directory(
    asset: GameAssets,
    update_service: UpdateGameCoverService,
    converter: TrackingConverter,
    tmp_path: Path,
):
    invalid_system = tmp_path / "PS1"
    invalid_system.write_bytes(b"not a directory")

    source = tmp_path / "source.jpg"
    source.write_bytes(b"source")

    with pytest.raises(ValueError):
        update_service.execute(invalid_system, asset, source)

    assert not converter.called
    assert invalid_system.read_bytes() == b"not a directory"
