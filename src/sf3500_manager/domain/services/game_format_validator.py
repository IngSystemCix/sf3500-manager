from dataclasses import dataclass
from pathlib import Path

from sf3500_manager.domain.models.system_format import SYSTEM_FORMATS


@dataclass(frozen=True, slots=True)
class GameFileValidation:
    valid_files: tuple[Path, ...]
    invalid_files: tuple[Path, ...]

    @property
    def is_valid(self) -> bool:
        return not self.invalid_files


class GameFormatValidator:
    """Valida los formatos de ROM admitidos por cada sistema."""

    def validate(
        self,
        system_code: str,
        files: tuple[Path, ...] | list[Path],
    ) -> GameFileValidation:
        system = SYSTEM_FORMATS.get(system_code.upper())

        if system is None:
            raise ValueError(f"Sistema no soportado: {system_code}")

        valid_files: list[Path] = []
        invalid_files: list[Path] = []

        for file_path in files:
            if (
                file_path.is_file()
                and not file_path.is_symlink()
                and system.accepts(file_path.name)
            ):
                valid_files.append(file_path)
            else:
                invalid_files.append(file_path)

        return GameFileValidation(
            valid_files=tuple(valid_files),
            invalid_files=tuple(invalid_files),
        )
