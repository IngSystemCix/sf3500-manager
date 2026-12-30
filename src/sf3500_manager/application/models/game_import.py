from dataclasses import dataclass
from pathlib import Path

from sf3500_manager.domain.models.catalog_entry import CatalogEntry


@dataclass(frozen=True, slots=True)
class GameImportItem:
    """Datos necesarios para importar un juego."""

    source_path: Path
    title: str
    localized_title: str = ""
    cover_path: Path | None = None


@dataclass(frozen=True, slots=True)
class ImportGamesResult:
    """Resultado de una operación de importación."""

    imported_entries: tuple[CatalogEntry, ...]
    imported_roms: tuple[Path, ...]
    imported_covers: tuple[Path, ...]
    backup_path: Path
