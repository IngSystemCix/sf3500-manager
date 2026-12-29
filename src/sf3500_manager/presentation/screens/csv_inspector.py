from pathlib import Path
from typing import ClassVar

from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Vertical
from textual.screen import Screen
from textual.widgets import DataTable, Footer, Header, Static

from sf3500_manager.domain.models.csv_info import CSVInfo
from sf3500_manager.infrastructure.csv.csv_inspector import CSVInspector
from sf3500_manager.infrastructure.storage.drive_detector import format_bytes


class CSVInspectorScreen(Screen):
    BINDINGS: ClassVar[list[Binding | tuple[str, str] | tuple[str, str, str]]] = [
        ("escape", "go_back", "Volver"),
        ("q", "quit", "Salir"),
    ]

    CSS = """
    CSVInspectorScreen {
        background: #10141c;
    }

    #container {
        height: 1fr;
        padding: 1 2;
    }

    #heading {
        height: 3;
        color: #62d6ff;
        text-style: bold;
    }

    #metadata {
        height: 8;
        border: round #344258;
        padding: 1;
        color: #cbd5e1;
    }

    #preview-panel {
        height: 1fr;
        border: round #344258;
        padding: 1;
    }

    #preview {
        height: 1fr;
    }

    #status {
        height: 2;
        color: #94a3b8;
    }

    DataTable {
        height: 1fr;
        background: #10141c;
    }
    """

    def __init__(self, csv_path: str | Path) -> None:
        super().__init__()
        self.csv_path = Path(csv_path)

    def compose(self) -> ComposeResult:
        yield Header()

        with Vertical(id="container"):
            yield Static(
                f"SF3500 MANAGER / CSV INSPECTOR / {self.csv_path.name}",
                id="heading",
            )

            yield Static(
                "Analizando archivo...",
                id="metadata",
            )

            with Vertical(id="preview-panel"):
                yield Static(
                    "VISTA PREVIA DE REGISTROS",
                    classes="panel-title",
                )
                yield DataTable(
                    id="preview",
                    cursor_type="row",
                    zebra_stripes=True,
                )

            yield Static("Solo lectura", id="status")

        yield Footer()

    def on_mount(self) -> None:
        self.run_worker(
            self.inspect_csv,
            thread=True,
            exclusive=True,
        )

    def inspect_csv(self) -> None:
        result = CSVInspector().inspect(self.csv_path)
        self.app.call_from_thread(self.show_result, result)

    def show_result(self, result: CSVInfo) -> None:
        metadata = self.query_one("#metadata", Static)

        if not result.is_readable:
            metadata.update(f"NO SE PUDO INSPECCIONAR\n\n{result.error}")
            self.query_one("#status", Static).update(
                "No se pudo interpretar el archivo."
            )
            return

        header_status = (
            "Detectado" if result.has_header else "No detectado (columnas genéricas)"
        )

        metadata.update(
            f"ARCHIVO: {self.csv_path.name}\n"
            f"CODIFICACIÓN: {result.encoding}\n"
            f"SEPARADOR: {result.separator_name}\n"
            f"ENCABEZADOS: {header_status}\n"
            f"REGISTROS: {result.total_rows}    "
            f"FILAS IRREGULARES: {result.malformed_rows}\n"
            f"TAMAÑO: {format_bytes(result.file_size)}"
        )

        table = self.query_one("#preview", DataTable)
        table.clear(columns=True)

        table.add_columns(*result.columns)

        for index, row in enumerate(result.rows):
            normalized_row = row[: len(result.columns)]

            if len(normalized_row) < len(result.columns):
                normalized_row += [""] * (len(result.columns) - len(normalized_row))

            table.add_row(
                *normalized_row,
                key=str(index),
            )

        self.query_one("#status", Static).update(
            f"Mostrando {len(result.rows)} registros de "
            f"{result.total_rows}. No se modificó el archivo."
        )

    def action_go_back(self) -> None:
        self.app.pop_screen()
