import csv
from collections import Counter
from pathlib import Path
from io import StringIO

from sf3500_manager.domain.models.catalog_entry import (
    CatalogAnalysis,
    CatalogEntry,
)


class CatalogParser:
    """Interpreta el filelist.csv observado en la SF3500."""

    ENCODINGS = (
        "utf-8-sig",
        "utf-16",
        "cp1252",
        "gb18030",
        "latin-1",
    )

    DELIMITERS = (",", ";", "\t", "|")

    EXPECTED_COLUMNS = 3

    def parse(self, csv_path: str | Path) -> CatalogAnalysis:
        path = Path(csv_path)

        if not path.is_file():
            raise FileNotFoundError(f"No existe el catálogo: {path}")

        encoding, content = self._read_file(path)
        delimiter = self._detect_delimiter(content)

        entries: list[CatalogEntry] = []
        invalid_rows: list[int] = []
        filename_counter: Counter[str] = Counter()

        total_rows = 0

        reader = csv.reader(
            StringIO(content, newline=""),
            delimiter=delimiter,
            strict=True,
        )

        try:
            for line_number, row in enumerate(reader, start=1):
                if not row or all(not value.strip() for value in row):
                    continue

                total_rows += 1

                if len(row) != self.EXPECTED_COLUMNS:
                    invalid_rows.append(line_number)
                    continue

                filename, title, localized_title = (
                    value.strip() for value in row
                )

                if not filename or not title:
                    invalid_rows.append(line_number)
                    continue

                # Evita rutas absolutas y referencias que salgan
                # del directorio donde está el catálogo.
                candidate = Path(filename)

                if (
                    candidate.is_absolute()
                    or len(candidate.parts) != 1
                    or filename in {".", ".."}
                ):
                    invalid_rows.append(line_number)
                    continue

                file_exists = (path.parent / filename).is_file()

                entries.append(
                    CatalogEntry(
                        filename=filename,
                        title=title,
                        localized_title=localized_title,
                        line_number=line_number,
                        file_exists=file_exists,
                    )
                )

                filename_counter[filename.casefold()] += 1

        except csv.Error as error:
            raise ValueError(
                f"CSV malformado cerca de la línea {reader.line_num}: {error}"
            ) from error

        duplicates = [
            entry.filename
            for entry in entries
            if filename_counter[entry.filename.casefold()] > 1
        ]

        # Devuelve nombres únicos en el diagnóstico.
        duplicates = list(dict.fromkeys(duplicates))

        missing = list(dict.fromkeys(
            entry.filename
            for entry in entries
            if not entry.file_exists
        ))

        return CatalogAnalysis(
            csv_path=str(path.resolve()),
            entries=entries,
            duplicate_filenames=duplicates,
            missing_files=missing,
            invalid_rows=invalid_rows,
            total_rows=total_rows,
            encoding=encoding,
            delimiter=delimiter,
        )

    def _read_file(self, path: Path) -> tuple[str, str]:
        raw = path.read_bytes()

        if not raw:
            raise ValueError("El catálogo está vacío.")

        for encoding in self.ENCODINGS:
            try:
                return encoding, raw.decode(encoding)
            except UnicodeError:
                continue

        raise UnicodeError("No se pudo detectar la codificación.")

    def _detect_delimiter(self, content: str) -> str:
        sample = content[:65536]

        try:
            dialect = csv.Sniffer().sniff(
                sample,
                delimiters="".join(self.DELIMITERS),
            )
            return dialect.delimiter
        except csv.Error:
            # Para el formato que has mostrado, la coma es
            # el separador esperado. Se validará con los registros.
            return ","