import unicodedata
from pathlib import Path

from sf3500_manager.domain.models.catalog_entry import CatalogEntry
from sf3500_manager.domain.models.game_assets import GameAssets


IMAGE_EXTENSIONS = {
    ".png", ".jpg", ".jpeg", ".webp", ".bmp"
}


def normalize_name(value: str) -> str:
    """Normaliza nombres para comparar archivos y títulos."""

    value = unicodedata.normalize("NFKC", value)
    value = value.casefold().strip()

    return "".join(
        character
        for character in value
        if character.isalnum()
    )


class AssociateGameAssetsService:

    def execute(
        self,
        system_directory: str | Path,
        entries: list[CatalogEntry],
    ) -> list[GameAssets]:

        root = Path(system_directory)

        if not root.is_dir():
            raise ValueError(f"Directorio no válido: {root}")

        images_directory = self._find_images_directory(root)

        image_index = self._index_images(images_directory)

        results: list[GameAssets] = []

        for entry in entries:
            game_path = self._find_game_file(root, entry.filename)

            # Primero se busca por el título mostrado.
            # Si no hay coincidencia, se utiliza el nombre del
            # archivo declarado en el CSV, sin su extensión.
            title_key = normalize_name(entry.title)

            cover_candidates = image_index.get(title_key, [])

            if not cover_candidates:
                filename_key = normalize_name(
                    Path(entry.filename).stem
                )
                cover_candidates = image_index.get(filename_key, [])

            cover_candidates = list(dict.fromkeys(cover_candidates))

            cover_path = (
                str(cover_candidates[0])
                if len(cover_candidates) == 1
                else None
            )

            results.append(
                GameAssets(
                    entry=entry,
                    game_file_path=(
                        str(game_path) if game_path else None
                    ),
                    cover_path=cover_path,
                    cover_candidates=tuple(
                        str(path) for path in cover_candidates
                    ),
                    ambiguous_cover=len(cover_candidates) > 1,
                )
            )

        return results

    @staticmethod
    def _find_images_directory(root: Path) -> Path | None:
        try:
            for item in root.iterdir():
                if item.is_dir() and item.name.casefold() == "images":
                    return item
        except OSError:
            pass

        return None

    @staticmethod
    def _index_images(
        directory: Path | None,
    ) -> dict[str, list[Path]]:

        index: dict[str, list[Path]] = {}

        if directory is None:
            return index

        try:
            for image in directory.iterdir():
                if (
                    image.is_file()
                    and not image.is_symlink()
                    and image.suffix.casefold() in IMAGE_EXTENSIONS
                ):
                    key = normalize_name(image.stem)

                    if key:
                        index.setdefault(key, []).append(image)

        except OSError:
            return index

        return index

    @staticmethod
    def _find_game_file(
        root: Path,
        filename: str,
    ) -> Path | None:

        candidate = root / filename

        try:
            if (
                candidate.is_file()
                and not candidate.is_symlink()
                and candidate.parent.resolve() == root.resolve()
            ):
                return candidate
        except OSError:
            return None

        # Windows normalmente no distingue mayúsculas de minúsculas,
        # pero esta búsqueda también permite trabajar en otros sistemas.
        try:
            matches = [
                item
                for item in root.iterdir()
                if item.is_file()
                and not item.is_symlink()
                and item.name.casefold() == filename.casefold()
            ]

            if len(matches) == 1:
                return matches[0]

        except OSError:
            return None

        return None