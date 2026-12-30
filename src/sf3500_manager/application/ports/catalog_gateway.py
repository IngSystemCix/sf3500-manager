from collections.abc import Sequence
from pathlib import Path
from typing import Protocol

from sf3500_manager.domain.models.catalog_entry import (
    CatalogAnalysis,
    CatalogEntry,
)


class CatalogGateway(Protocol):
    """Contrato de acceso al catálogo de juegos."""

    def read(self, csv_path: Path) -> CatalogAnalysis: ...

    def write(
        self,
        csv_path: Path,
        entries: Sequence[CatalogEntry],
        encoding: str,
        delimiter: str,
    ) -> Path: ...
