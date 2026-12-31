import re
from pathlib import Path
from typing import Protocol

from sf3500_manager.domain.models.game_assets import GameAssets


class CoverConverter(Protocol):
    """Contrato del conversor de portadas."""

    def convert(self, source: Path, destination: Path) -> Path: ...


class UpdateGameCoverService:
    """Actualiza la portada de un juego y devuelve sus nuevos recursos."""

    def __init__(self, converter: CoverConverter) -> None:
        self._converter = converter

    def execute(
        self,
        system_directory: str | Path,
        asset: GameAssets,
        source_image: str | Path,
    ) -> GameAssets:
        root = Path(system_directory)

        if not root.is_dir() or root.is_symlink():
            raise ValueError(f"Directorio del sistema no válido: {root}")

        if asset.ambiguous_cover or len(asset.cover_candidates) > 1:
            raise ValueError(
                "No se puede actualizar la portada: existen varias "
                "portadas asociadas a este juego."
            )

        source = Path(source_image)

        if source.is_symlink() or not source.is_file():
            raise ValueError(f"Imagen seleccionada no válida: {source}")

        images_directory = self._find_or_create_images_directory(root)
        destination = images_directory / self._build_cover_filename(asset.entry.title)

        current_cover = self._get_current_cover(asset, images_directory)

        destination_exists = destination.exists() or destination.is_symlink()

        if destination_exists:
            same_as_current = (
                current_cover is not None
                and current_cover.resolve() == destination.resolve()
            )

            if not same_as_current:
                raise FileExistsError(
                    "Ya existe una imagen con el nombre de la nueva portada: "
                    f"{destination.name}"
                )

        converted_path = self._converter.convert(source, destination)

        # Si la portada anterior tenía otro nombre, se elimina únicamente
        # cuando es un archivo conocido y está dentro de images/.
        if (
            current_cover is not None
            and current_cover.resolve() != converted_path.resolve()
        ):
            current_cover.unlink()

        return GameAssets(
            entry=asset.entry,
            game_file_path=asset.game_file_path,
            cover_path=str(converted_path),
            cover_candidates=(str(converted_path),),
            ambiguous_cover=False,
        )

    @staticmethod
    def _find_or_create_images_directory(root: Path) -> Path:
        try:
            for item in root.iterdir():
                if item.name.casefold() == "images":
                    if item.is_symlink() or not item.is_dir():
                        raise ValueError("El directorio images no es válido.")
                    return item

        except OSError as error:
            raise ValueError(
                f"No se pudo inspeccionar el directorio: {root}"
            ) from error

        images_directory = root / "images"
        images_directory.mkdir(parents=True, exist_ok=True)

        return images_directory

    @staticmethod
    def _build_cover_filename(title: str) -> str:
        """Genera un nombre de archivo seguro a partir del título."""

        filename = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", title)
        filename = filename.strip().rstrip(" .")

        if not filename:
            raise ValueError(
                "El título del juego no permite generar un nombre de portada."
            )

        reserved_names = {
            "CON",
            "PRN",
            "AUX",
            "NUL",
            *(f"COM{i}" for i in range(1, 10)),
            *(f"LPT{i}" for i in range(1, 10)),
        }

        if filename.upper() in reserved_names:
            filename = f"_{filename}"

        return f"{filename}.png"

    @staticmethod
    def _get_current_cover(
        asset: GameAssets,
        images_directory: Path,
    ) -> Path | None:
        if asset.cover_path is None:
            return None

        cover = Path(asset.cover_path)

        if cover.is_symlink() or not cover.is_file():
            raise ValueError("La portada actual no existe o no es un archivo válido.")

        try:
            cover.resolve().relative_to(images_directory.resolve())
        except ValueError as error:
            raise ValueError(
                "La portada actual está fuera del directorio images."
            ) from error

        return cover
