import csv
from pathlib import Path
from typing import ClassVar

from sf3500_manager.domain.models.csv_info import CSVInfo


class CSVInspector:
    """Inspecciona archivos CSV sin modificarlos."""

    DELIMITERS: ClassVar[list[str]] = [",", ";", "\t", "|"]

    ENCODINGS: ClassVar[list[str]] = [
        "utf-8-sig",
        "utf-16",
        "cp1252",
        "latin-1",
    ]

    SAMPLE_SIZE: ClassVar[int] = 64 * 1024
    PREVIEW_LIMIT = 12

    def inspect(self, csv_path: str | Path) -> CSVInfo:
        path = Path(csv_path)

        if not path.is_file():
            return self._error(path, "El archivo no existe.")

        if path.suffix.lower() != ".csv":
            return self._error(path, "El archivo no tiene extensión CSV.")

        try:
            file_size = path.stat().st_size

            if file_size == 0:
                return self._error(path, "El archivo está vacío.")

            encoding, sample = self._read_sample(path)
            delimiter = self._detect_delimiter(sample, encoding)

            with path.open(
                "r",
                encoding=encoding,
                newline="",
            ) as file:
                reader = csv.reader(
                    file,
                    delimiter=delimiter,
                    strict=True,
                )

                first_row = next(reader, None)

                if first_row is None:
                    return self._error(path, "No hay registros CSV.")

                has_header = self._looks_like_header(first_row)

                if has_header:
                    columns = [
                        value.strip() or f"Columna {index + 1}"
                        for index, value in enumerate(first_row)
                    ]
                    expected_columns = len(first_row)
                else:
                    columns = [
                        f"Columna {index + 1}" for index in range(len(first_row))
                    ]
                    expected_columns = len(first_row)

                preview: list[list[str]] = []
                total_rows = 0
                malformed_rows = 0

                if not has_header:
                    total_rows += 1
                    preview.append(first_row)

                for row in reader:
                    if not row:
                        continue

                    total_rows += 1

                    if len(row) != expected_columns:
                        malformed_rows += 1

                    if len(preview) < self.PREVIEW_LIMIT:
                        preview.append(row)

            return CSVInfo(
                path=str(path.resolve()),
                encoding=encoding,
                delimiter=delimiter,
                has_header=has_header,
                columns=columns,
                rows=preview,
                total_rows=total_rows,
                malformed_rows=malformed_rows,
                file_size=file_size,
            )

        except (OSError, UnicodeError, csv.Error) as error:
            return self._error(path, str(error))

    def _read_sample(self, path: Path) -> tuple[str, str]:
        raw = path.read_bytes()[: self.SAMPLE_SIZE]

        for encoding in self.ENCODINGS:
            try:
                return encoding, raw.decode(encoding)
            except UnicodeError:
                continue

        raise UnicodeError("No se pudo identificar la codificación.")

    def _detect_delimiter(self, sample: str, encoding: str) -> str:
        # csv.Sniffer es una heurística; si no logra decidir,
        # seleccionamos el separador con mayor consistencia.
        try:
            dialect = csv.Sniffer().sniff(
                sample,
                delimiters="".join(self.DELIMITERS),
            )
            return dialect.delimiter
        except csv.Error:
            pass

        lines = [line for line in sample.splitlines() if line.strip()][:20]

        if not lines:
            return ","

        scores: dict[str, tuple[int, int]] = {}

        for delimiter in self.DELIMITERS:
            counts = [
                len(next(csv.reader([line], delimiter=delimiter))) for line in lines
            ]

            consistent = len(set(counts)) == 1
            columns = counts[0] if counts else 1

            scores[delimiter] = (
                1 if consistent and columns > 1 else 0,
                columns,
            )

        best = max(scores, key=lambda delimiter: scores[delimiter])

        return best if scores[best][0] else ","

    @staticmethod
    def _looks_like_header(row: list[str]) -> bool:
        if not row:
            return False

        normalized = [value.strip().lower() for value in row]

        known_header_words = {
            "name",
            "filename",
            "file",
            "path",
            "title",
            "game",
            "image",
            "img",
            "rom",
            "id",
            "nombre",
            "archivo",
            "ruta",
            "juego",
            "portada",
        }

        return any(value in known_header_words for value in normalized)

    @staticmethod
    def _error(path: Path, message: str) -> CSVInfo:
        return CSVInfo(
            path=str(path),
            encoding="Desconocida",
            delimiter=",",
            has_header=False,
            error=message,
        )
