from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class CatalogEntry:
    filename: str
    title: str
    localized_title: str
    line_number: int
    file_exists: bool

    @property
    def extension(self) -> str:
        from pathlib import PurePath

        return PurePath(self.filename).suffix.lower()


@dataclass(frozen=True, slots=True)
class CatalogAnalysis:
    csv_path: str
    entries: list[CatalogEntry]
    duplicate_filenames: list[str]
    missing_files: list[str]
    invalid_rows: list[int]
    total_rows: int
    encoding: str
    delimiter: str
