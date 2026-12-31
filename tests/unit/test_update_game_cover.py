from pathlib import Path

import pytest

from sf3500_manager.application.services.update_game_cover import (
    UpdateGameCoverService,
)
from sf3500_manager.domain.models.catalog_entry import CatalogEntry
from sf3500_manager.domain.models.game_assets import GameAssets


class FakeCoverConverter:
    """Conversor controlado para probar el servicio sin Pillow."""

    def __init__(self, should_fail: bool = False) -> None:
        self.should_fail = should_fail
        self.calls: list[tuple[Path, Path]] = []

    def convert(self, source: Path, destination: Path) -> Path:
        self.calls.append((source, destination))

        if self.should_fail:
            raise ValueError("Error simulado durante la conversión.")

        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(b"new-cover")

        return destination


@pytest.fixture
def system_directory(tmp_path: Path) -> Path:
    """Crea un directorio de sistema válido para las pruebas."""
    directory = tmp_path / "system"
    directory.mkdir()
    return directory


@pytest.fixture
def source_image(tmp_path: Path) -> Path:
    source = tmp_path / "selected.jpg"
    source.write_bytes(b"source-image")
    return source


@pytest.fixture
def asset() -> GameAssets:
    entry = CatalogEntry(
        filename="Crash Team Racing.iso",
        title="Crash Team Racing",
        localized_title="Crash Team Racing",
        line_number=1,
        file_exists=True,
    )

    return GameAssets(
        entry=entry,
        game_file_path="Crash Team Racing.iso",
        cover_path=None,
        cover_candidates=(),
        ambiguous_cover=False,
    )


def test_creates_images_directory_and_new_cover(
    system_directory: Path,
    source_image: Path,
    asset: GameAssets,
) -> None:
    converter = FakeCoverConverter()
    service = UpdateGameCoverService(converter)

    result = service.execute(system_directory, asset, source_image)

    expected_cover = system_directory / "images" / "Crash Team Racing.png"

    assert expected_cover.is_file()
    assert expected_cover.read_bytes() == b"new-cover"
    assert result.cover_path == str(expected_cover)
    assert result.cover_candidates == (str(expected_cover),)
    assert result.ambiguous_cover is False
    assert result.entry == asset.entry
    assert result.game_file_path == asset.game_file_path
    assert len(converter.calls) == 1


def test_replaces_previous_cover_and_removes_old_file(
    system_directory: Path,
    source_image: Path,
    asset: GameAssets,
) -> None:
    images = system_directory / "images"
    images.mkdir(parents=True)

    old_cover = images / "old-cover.png"
    old_cover.write_bytes(b"old-cover")

    asset_with_cover = GameAssets(
        entry=asset.entry,
        game_file_path=asset.game_file_path,
        cover_path=str(old_cover),
        cover_candidates=(str(old_cover),),
        ambiguous_cover=False,
    )

    service = UpdateGameCoverService(FakeCoverConverter())

    result = service.execute(
        system_directory,
        asset_with_cover,
        source_image,
    )

    new_cover = images / "Crash Team Racing.png"

    assert new_cover.is_file()
    assert new_cover.read_bytes() == b"new-cover"
    assert not old_cover.exists()
    assert result.cover_path == str(new_cover)


def test_preserves_previous_cover_when_conversion_fails(
    system_directory: Path,
    source_image: Path,
    asset: GameAssets,
) -> None:
    images = system_directory / "images"
    images.mkdir(parents=True)

    old_cover = images / "old-cover.png"
    old_cover.write_bytes(b"original-cover")

    asset_with_cover = GameAssets(
        entry=asset.entry,
        game_file_path=asset.game_file_path,
        cover_path=str(old_cover),
        cover_candidates=(str(old_cover),),
        ambiguous_cover=False,
    )

    service = UpdateGameCoverService(
        FakeCoverConverter(should_fail=True)
    )

    with pytest.raises(ValueError, match="Error simulado"):
        service.execute(
            system_directory,
            asset_with_cover,
            source_image,
        )

    assert old_cover.is_file()
    assert old_cover.read_bytes() == b"original-cover"
    assert not (images / "Crash Team Racing.png").exists()


def test_rejects_ambiguous_cover(
    system_directory: Path,
    source_image: Path,
    asset: GameAssets,
) -> None:
    ambiguous_asset = GameAssets(
        entry=asset.entry,
        game_file_path=asset.game_file_path,
        cover_path=None,
        cover_candidates=("cover1.png", "cover2.png"),
        ambiguous_cover=True,
    )

    converter = FakeCoverConverter()
    service = UpdateGameCoverService(converter)

    with pytest.raises(ValueError, match="varias portadas"):
        service.execute(
            system_directory,
            ambiguous_asset,
            source_image,
        )

    assert converter.calls == []
    assert not (system_directory / "images").exists()


def test_rejects_existing_cover_owned_by_another_game(
    system_directory: Path,
    source_image: Path,
    asset: GameAssets,
) -> None:
    images = system_directory / "images"
    images.mkdir(parents=True)

    conflicting_cover = images / "Crash Team Racing.png"
    conflicting_cover.write_bytes(b"another-game-cover")

    converter = FakeCoverConverter()
    service = UpdateGameCoverService(converter)

    with pytest.raises(FileExistsError, match="Ya existe"):
        service.execute(system_directory, asset, source_image)

    assert conflicting_cover.read_bytes() == b"another-game-cover"
    assert converter.calls == []


def test_rejects_invalid_system_directory(
    tmp_path: Path,
    source_image: Path,
    asset: GameAssets,
) -> None:
    invalid_directory = tmp_path / "does-not-exist"
    service = UpdateGameCoverService(FakeCoverConverter())

    with pytest.raises(ValueError, match="Directorio del sistema"):
        service.execute(invalid_directory, asset, source_image)


def test_rejects_invalid_source_image(
    system_directory: Path,
    asset: GameAssets,
) -> None:
    missing_source = system_directory / "missing.jpg"
    service = UpdateGameCoverService(FakeCoverConverter())

    with pytest.raises(ValueError, match="Imagen seleccionada"):
        service.execute(system_directory, asset, missing_source)


def test_rejects_current_cover_outside_images_directory(
    system_directory: Path,
    source_image: Path,
    asset: GameAssets,
    tmp_path: Path,
) -> None:
    external_cover = tmp_path / "external.png"
    external_cover.write_bytes(b"external-cover")

    asset_with_external_cover = GameAssets(
        entry=asset.entry,
        game_file_path=asset.game_file_path,
        cover_path=str(external_cover),
        cover_candidates=(str(external_cover),),
        ambiguous_cover=False,
    )

    service = UpdateGameCoverService(FakeCoverConverter())

    with pytest.raises(ValueError, match="fuera del directorio images"):
        service.execute(
            system_directory,
            asset_with_external_cover,
            source_image,
        )

    assert external_cover.read_bytes() == b"external-cover"


@pytest.mark.parametrize(
    ("title", "expected"),
    [
        ("Crash Team Racing", "Crash Team Racing.png"),
        ("Game: Special Edition", "Game_ Special Edition.png"),
        ("CON", "_CON.png"),
        ("NUL", "_NUL.png"),
        ("   ", None),
        ("...", None),
    ],
)
def test_builds_safe_cover_filename(
    title: str,
    expected: str | None,
) -> None:
    if expected is None:
        with pytest.raises(ValueError, match="no permite generar"):
            UpdateGameCoverService._build_cover_filename(title)
    else:
        assert UpdateGameCoverService._build_cover_filename(title) == expected


def test_rolls_back_new_cover_when_removing_old_cover_fails(
    system_directory: Path,
    source_image: Path,
    asset: GameAssets,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    images = system_directory / "images"
    images.mkdir()

    old_cover = images / "old-cover.png"
    old_cover.write_bytes(b"original-cover")

    asset_with_cover = GameAssets(
        entry=asset.entry,
        game_file_path=asset.game_file_path,
        cover_path=str(old_cover),
        cover_candidates=(str(old_cover),),
        ambiguous_cover=False,
    )

    converter = FakeCoverConverter()
    service = UpdateGameCoverService(converter)

    original_unlink = Path.unlink

    def failing_unlink(
        path: Path,
        missing_ok: bool = False,
    ) -> None:
        if path == old_cover:
            raise PermissionError(
                "Error simulado al eliminar la portada anterior."
            )

        original_unlink(path, missing_ok=missing_ok)

    monkeypatch.setattr(Path, "unlink", failing_unlink)

    with pytest.raises(PermissionError, match="Error simulado"):
        service.execute(
            system_directory,
            asset_with_cover,
            source_image,
        )

    new_cover = images / "Crash Team Racing.png"

    assert old_cover.is_file()
    assert old_cover.read_bytes() == b"original-cover"
    assert not new_cover.exists()
    assert len(converter.calls) == 1


def test_reports_error_when_rollback_also_fails(
    system_directory: Path,
    source_image: Path,
    asset: GameAssets,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    images = system_directory / "images"
    images.mkdir()

    old_cover = images / "old-cover.png"
    old_cover.write_bytes(b"original-cover")

    asset_with_cover = GameAssets(
        entry=asset.entry,
        game_file_path=asset.game_file_path,
        cover_path=str(old_cover),
        cover_candidates=(str(old_cover),),
        ambiguous_cover=False,
    )

    converter = FakeCoverConverter()
    service = UpdateGameCoverService(converter)

    original_unlink = Path.unlink

    def failing_unlink(
        path: Path,
        missing_ok: bool = False,
    ) -> None:
        if path in (old_cover, images / "Crash Team Racing.png"):
            raise PermissionError(
                f"Error simulado al eliminar: {path.name}"
            )

        original_unlink(path, missing_ok=missing_ok)

    monkeypatch.setattr(Path, "unlink", failing_unlink)

    with pytest.raises(RuntimeError, match="rollback") as exc_info:
        service.execute(
            system_directory,
            asset_with_cover,
            source_image,
        )

    new_cover = images / "Crash Team Racing.png"

    assert old_cover.is_file()
    assert new_cover.is_file()
    assert "old-cover.png" in str(exc_info.value)
    assert "Crash Team Racing.png" in str(exc_info.value)
    assert len(converter.calls) == 1


def test_replaces_existing_cover_with_backup(
    system_directory: Path,
    source_image: Path,
    asset: GameAssets,
) -> None:
    images = system_directory / "images"
    images.mkdir()

    old_cover = images / "Crash Team Racing.png"
    old_cover.write_bytes(b"original-cover")

    asset_with_cover = GameAssets(
        entry=asset.entry,
        game_file_path=asset.game_file_path,
        cover_path=str(old_cover),
        cover_candidates=(str(old_cover),),
        ambiguous_cover=False,
    )

    converter = FakeCoverConverter()
    service = UpdateGameCoverService(converter)

    result = service.execute(
        system_directory,
        asset_with_cover,
        source_image,
    )

    assert result.cover_path is not None
    assert Path(result.cover_path) == old_cover
    assert old_cover.read_bytes() == b"new-cover"
    assert not list(images.glob(".cover_backup_*.png"))
    assert len(converter.calls) == 1


def test_restores_original_cover_when_converter_fails_after_replacement(
    system_directory: Path,
    source_image: Path,
    asset: GameAssets,
) -> None:
    images = system_directory / "images"
    images.mkdir()

    old_cover = images / "Crash Team Racing.png"
    old_cover.write_bytes(b"original-cover")

    asset_with_cover = GameAssets(
        entry=asset.entry,
        game_file_path=asset.game_file_path,
        cover_path=str(old_cover),
        cover_candidates=(str(old_cover),),
        ambiguous_cover=False,
    )

    class FailingAfterReplacementConverter:
        def convert(self, source: Path, destination: Path) -> Path:
            destination.write_bytes(b"partially-replaced-cover")
            raise OSError("Error después del reemplazo.")

    service = UpdateGameCoverService(FailingAfterReplacementConverter())

    with pytest.raises(OSError, match="después del reemplazo"):
        service.execute(
            system_directory,
            asset_with_cover,
            source_image,
        )

    assert old_cover.is_file()
    assert old_cover.read_bytes() == b"original-cover"
    assert not list(images.glob(".cover_backup_*.png"))


def test_cleans_generated_cover_when_converter_returns_unexpected_path(
    system_directory: Path,
    source_image: Path,
    asset: GameAssets,
) -> None:
    images = system_directory / "images"
    images.mkdir()

    unexpected_path = images / "unexpected.png"

    class UnexpectedPathConverter:
        def convert(self, source: Path, destination: Path) -> Path:
            destination.write_bytes(b"generated-cover")
            return unexpected_path

    service = UpdateGameCoverService(UnexpectedPathConverter())

    with pytest.raises(ValueError, match="ruta inesperada"):
        service.execute(system_directory, asset, source_image)

    assert not (images / "Crash Team Racing.png").exists()
    assert not unexpected_path.exists()


def test_cleans_partial_cover_when_converter_fails(
    system_directory: Path,
    source_image: Path,
    asset: GameAssets,
) -> None:
    images = system_directory / "images"
    images.mkdir()

    class PartialFailureConverter:
        def convert(self, source: Path, destination: Path) -> Path:
            destination.write_bytes(b"partial-cover")
            raise OSError("Error durante la conversión.")

    service = UpdateGameCoverService(PartialFailureConverter())

    with pytest.raises(OSError, match="durante la conversión"):
        service.execute(system_directory, asset, source_image)

    assert not (images / "Crash Team Racing.png").exists()
