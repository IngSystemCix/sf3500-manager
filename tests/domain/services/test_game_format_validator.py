from pathlib import Path

import pytest

from sf3500_manager.domain.services.game_format_validator import (
    GameFormatValidator,
)


@pytest.fixture
def validator() -> GameFormatValidator:
    return GameFormatValidator()


def test_accepts_valid_gba_file(
    validator: GameFormatValidator,
    tmp_path: Path,
) -> None:
    game = tmp_path / "pokemon.gba"
    game.touch()

    result = validator.validate("GBA", [game])

    assert result.is_valid
    assert result.valid_files == (game,)
    assert result.invalid_files == ()


def test_rejects_invalid_gba_extension(
    validator: GameFormatValidator,
    tmp_path: Path,
) -> None:
    game = tmp_path / "pokemon.iso"
    game.touch()

    result = validator.validate("GBA", [game])

    assert not result.is_valid
    assert result.valid_files == ()
    assert result.invalid_files == (game,)


def test_rejects_unknown_system(
    validator: GameFormatValidator,
    tmp_path: Path,
) -> None:
    game = tmp_path / "game.rom"
    game.touch()

    with pytest.raises(ValueError, match="Sistema no soportado"):
        validator.validate("UNKNOWN", [game])


def test_rejects_nonexistent_file(
    validator: GameFormatValidator,
    tmp_path: Path,
) -> None:
    game = tmp_path / "missing.gba"

    result = validator.validate("GBA", [game])

    assert not result.is_valid
    assert result.invalid_files == (game,)


def test_rejects_directory(
    validator: GameFormatValidator,
    tmp_path: Path,
) -> None:
    directory = tmp_path / "games.gba"
    directory.mkdir()

    result = validator.validate("GBA", [directory])

    assert not result.is_valid
    assert result.invalid_files == (directory,)


def test_accepts_uppercase_extension(
    validator: GameFormatValidator,
    tmp_path: Path,
) -> None:
    game = tmp_path / "POKEMON.GBA"
    game.touch()

    result = validator.validate("GBA", [game])

    assert result.is_valid
    assert result.valid_files == (game,)


def test_accepts_lowercase_system_code(
    validator: GameFormatValidator,
    tmp_path: Path,
) -> None:
    game = tmp_path / "pokemon.gba"
    game.touch()

    result = validator.validate("gba", [game])

    assert result.is_valid
    assert result.valid_files == (game,)


def test_empty_file_list_is_valid(
    validator: GameFormatValidator,
) -> None:
    result = validator.validate("GBA", [])

    assert result.is_valid
    assert result.valid_files == ()
    assert result.invalid_files == ()


def test_rejects_symbolic_link(
    validator: GameFormatValidator,
    tmp_path: Path,
) -> None:
    original = tmp_path / "original.gba"
    original.touch()

    link = tmp_path / "linked.gba"

    try:
        link.symlink_to(original)
    except (OSError, NotImplementedError):
        pytest.skip("El sistema operativo no permite crear enlaces simbólicos.")

    result = validator.validate("GBA", [link])

    assert not result.is_valid
    assert result.invalid_files == (link,)


@pytest.mark.parametrize(
    "filename",
    [
        "game.cue",
        "game.bin",
    ],
)
def test_rejects_unsupported_playstation_formats(
    validator: GameFormatValidator,
    tmp_path: Path,
    filename: str,
) -> None:
    game = tmp_path / filename
    game.touch()

    result = validator.validate("PS", [game])

    assert not result.is_valid
    assert result.invalid_files == (game,)
