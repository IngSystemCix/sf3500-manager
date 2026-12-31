from collections.abc import Sequence
from dataclasses import replace
from pathlib import Path

from sf3500_manager.domain.models.catalog_entry import CatalogEntry
from sf3500_manager.infrastructure.csv.catalog_writer import CatalogWriter


class RenameGameTitleService:
    """Modifica únicamente el título visible de una entrada del catálogo."""

    def __init__(self, catalog_writer: CatalogWriter | None = None) -> None:
        self._catalog_writer = catalog_writer or CatalogWriter()

    def execute(
        self,
        csv_path: Path,
        entries: Sequence[CatalogEntry],
        entry_index: int,
        new_title: str,
        encoding: str,
        delimiter: str,
    ) -> Path:
        """Renombra una entrada y devuelve la ruta del backup."""

        if not 0 <= entry_index < len(entries):
            raise ValueError("El juego seleccionado ya no existe en el catálogo.")

        title = new_title.strip()

        if not title:
            raise ValueError("El título no puede estar vacío.")

        if "\n" in title or "\r" in title:
            raise ValueError("El título no puede contener saltos de línea.")

        updated_entries = list(entries)

        selected_entry = updated_entries[entry_index]

        updated_entries[entry_index] = replace(
            selected_entry,
            title=title,
        )

        return self._catalog_writer.write(
            csv_path=csv_path,
            entries=updated_entries,
            encoding=encoding,
            delimiter=delimiter,
        )
