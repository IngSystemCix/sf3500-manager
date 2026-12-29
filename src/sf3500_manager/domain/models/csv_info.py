from dataclasses import dataclass, field


@dataclass(frozen=True, slots=True)
class CSVInfo:
    path: str
    encoding: str
    delimiter: str
    has_header: bool
    columns: list[str] = field(default_factory=list)
    rows: list[list[str]] = field(default_factory=list)
    total_rows: int = 0
    malformed_rows: int = 0
    file_size: int = 0
    error: str | None = None

    @property
    def is_readable(self) -> bool:
        return self.error is None

    @property
    def separator_name(self) -> str:
        return {
            ",": "Coma",
            ";": "Punto y coma",
            "\t": "Tabulación",
            "|": "Barra vertical",
        }.get(self.delimiter, repr(self.delimiter))
