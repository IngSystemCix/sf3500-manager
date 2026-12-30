from collections.abc import Sequence
from pathlib import Path

from sf3500_manager.domain.models.catalog_entry import (
    CatalogAnalysis,
    CatalogEntry,
)
from sf3500_manager.infrastructure.csv.catalog_parser import CatalogParser
from sf3500_manager.infrastructure.csv.catalog_writer import CatalogWriter


class CsvCatalogGateway:
    def __init__(
        self,
        parser: CatalogParser | None = None,
        writer: CatalogWriter | None = None,
    ) -> None:
        self._parser = parser or CatalogParser()
        self._writer = writer or CatalogWriter()

    def read(self, csv_path: Path) -> CatalogAnalysis:
        return self._parser.parse(csv_path)

    def write(
        self,
        csv_path: Path,
        entries: Sequence[CatalogEntry],
        encoding: str,
        delimiter: str,
    ) -> Path:
        return self._writer.write(
            csv_path,
            entries,
            encoding,
            delimiter,
        )
