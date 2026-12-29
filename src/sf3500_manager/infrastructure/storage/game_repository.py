from pathlib import Path

from sf3500_manager.domain.models.game_file import GameFile


class GameRepository:

    def list_files(self, directory: str | Path) -> list[GameFile]:
        root = Path(directory)

        if not root.exists() or not root.is_dir():
            raise ValueError(f"Directorio no válido: {root}")

        files: list[GameFile] = []

        try:
            for item in root.iterdir():
                if item.is_symlink():
                    continue

                if item.is_file() or item.is_dir():
                    files.append(GameFile.from_path(item))

        except (PermissionError, OSError) as error:
            raise OSError(
                f"No se pudo leer el directorio {root}: {error}"
            ) from error

        return sorted(
            files,
            key=lambda item: (
                not item.is_directory,
                item.name.lower(),
            ),
        )