
import unicodedata
from pathlib import Path

from sf3500_manager.domain.models.catalog_entry import CatalogEntry
from sf3500_manager.domain.models.game_assets import GameAssets

IMAGE_EXTENSIONS = {".png"}


def normalize_name(value: str) -> str:
    """Normaliza nombres para comparar archivos y títulos."""

    value = unicodedata.normalize("NFKC", value)
    value = value.casefold().strip()

    return "".join(character for character in value if character.isalnum())


class AssociateGameAssetsService:
    def execute(
        self,
        system_directory: str | Path,
        entries: list[CatalogEntry],
    ) -> list[GameAssets]:

        root = Path(system_directory)

        if root.is_symlink() or root.is_junction() or not root.is_dir():
            raise ValueError(f"Directorio no válido: {root}")

        try:
            resolved_root = root.resolve(strict=True)
        except (OSError, RuntimeError):
            raise ValueError(f"Directorio no válido: {root}") from None

        images_directory = self._find_images_directory(
            root,
            resolved_root,
        )

        image_index = self._index_images(images_directory)

        results: list[GameAssets] = []

        for entry in entries:
            game_path = self._find_game_file(
                root,
                entry.filename,
                resolved_root,
            )

            # Primero se busca por el título mostrado.
            # Si no hay coincidencia, se utiliza el nombre del
            # archivo declarado en el CSV, sin su extensión.
            title_key = normalize_name(entry.title)

            cover_candidates = image_index.get(title_key, [])

            if not cover_candidates:
                filename_key = normalize_name(Path(entry.filename).stem)
                cover_candidates = image_index.get(filename_key, [])

            cover_candidates = list(dict.fromkeys(cover_candidates))

            cover_path = (
                str(cover_candidates[0]) if len(cover_candidates) == 1 else None
            )

            results.append(
                GameAssets(
                    entry=entry,
                    game_file_path=(str(game_path) if game_path else None),
                    cover_path=cover_path,
                    cover_candidates=tuple(str(path) for path in cover_candidates),
                    ambiguous_cover=len(cover_candidates) > 1,
                )
            )

        return results

    @staticmethod
    def _is_symlink_or_junction(path: Path) -> bool:
        """Detecta enlaces simbólicos y junctions de Windows."""

        try:
            return path.is_symlink() or path.is_junction()
        except OSError:
            return True

    @classmethod
    def _find_images_directory(
        cls,
        root: Path,
        resolved_root: Path,
    ) -> Path | None:
        """Busca un directorio images real dentro del sistema."""

        try:
            for item in root.iterdir():
                if item.name.casefold() != "images":
                    continue

                # No seguir enlaces simbólicos ni junctions.
                if cls._is_symlink_or_junction(item):
                    continue

                if not item.is_dir():
                    continue

                try:
                    resolved_images = item.resolve(strict=True)

                    # Garantiza que images sea un hijo directo
                    # del directorio real del sistema.
                    if resolved_images.parent != resolved_root:
                        continue

                except (OSError, RuntimeError):
                    continue

                return item

        except OSError:
            return None

        return None

    @classmethod
    def _index_images(
        cls,
        directory: Path | None,
    ) -> dict[str, list[Path]]:
        """Indexa imágenes sin seguir enlaces externos."""

        index: dict[str, list[Path]] = {}

        if directory is None:
            return index

        try:
            resolved_directory = directory.resolve(strict=True)

            if (
                cls._is_symlink_or_junction(directory)
                or not resolved_directory.is_dir()
            ):
                return index

            for image in directory.iterdir():
                if (
                    cls._is_symlink_or_junction(image)
                    or not image.is_file()
                    or image.suffix.casefold() not in IMAGE_EXTENSIONS
                ):
                    continue

                try:
                    resolved_image = image.resolve(strict=True)

                    if resolved_image.parent != resolved_directory:
                        continue

                except (OSError, RuntimeError):
                    continue

                key = normalize_name(image.stem)

                if key:
                    index.setdefault(key, []).append(image)

        except OSError:
            return index

        return index

    @classmethod
    def _find_game_file(
        cls,
        root: Path,
        filename: str,
        resolved_root: Path,
    ) -> Path | None:
        """Busca un archivo de juego directamente dentro del sistema."""

        candidate = root / filename

        def is_valid_game_file(path: Path) -> bool:
            try:
                if cls._is_symlink_or_junction(path):
                    return False

                if not path.is_file():
                    return False

                resolved_path = path.resolve(strict=True)

                return resolved_path.parent == resolved_root

            except (OSError, RuntimeError):
                return False

        if is_valid_game_file(candidate):
            return candidate

        # Windows normalmente no distingue mayúsculas de minúsculas,
        # pero esta búsqueda también permite trabajar en otros sistemas.
        try:
            matches = [
                item
                for item in root.iterdir()
                if item.name.casefold() == filename.casefold()
                and is_valid_game_file(item)
            ]

            if len(matches) == 1:
                return matches[0]

        except OSError:
            return None

        return None
