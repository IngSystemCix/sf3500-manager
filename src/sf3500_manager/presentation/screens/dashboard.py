from pathlib import Path
from typing import ClassVar

from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, Vertical
from textual.screen import Screen
from textual.widgets import DataTable, Footer, Header, Static

from sf3500_manager.domain.models.sd_analysis import SDAnalysis
from sf3500_manager.infrastructure.storage.drive_detector import (
    DriveInfo,
    format_bytes,
)
from sf3500_manager.infrastructure.storage.sd_scanner import SDScanner
from sf3500_manager.presentation.screens.explorer import ExplorerScreen


class DashboardScreen(Screen):
    BINDINGS: ClassVar[list[Binding | tuple[str, str] | tuple[str, str, str]]] = [
        ("r", "refresh", "Analizar nuevamente"),
        ("escape", "go_back", "Volver"),
        ("q", "quit", "Salir"),
    ]

    CSS = """
    DashboardScreen {
        background: #10141c;
    }

    #dashboard {
        height: 1fr;
        padding: 1 2;
    }

    #welcome {
        height: 3;
        color: #62d6ff;
        text-style: bold;
    }

    #storage-info {
        height: 5;
        border: round #344258;
        padding: 1;
        color: #cbd5e1;
    }

    #content {
        height: 1fr;
        layout: horizontal;
    }

    #systems-panel {
        width: 65%;
        border: round #344258;
        padding: 1;
        margin-right: 1;
    }

    #summary-panel {
        width: 35%;
        border: round #344258;
        padding: 1;
    }

    .panel-title {
        color: #62d6ff;
        text-style: bold;
        margin-bottom: 1;
    }

    DataTable {
        height: 1fr;
        background: #10141c;
    }

    #summary {
        height: 1fr;
        color: #cbd5e1;
    }

    #status {
        height: 2;
        color: #94a3b8;
    }
    """

    def __init__(self, drive: DriveInfo) -> None:
        super().__init__()
        self.drive = drive
        self.analysis: SDAnalysis | None = None

    def compose(self) -> ComposeResult:
        yield Header()

        with Vertical(id="dashboard"):
            yield Static(
                "SF3500 MANAGER  /  STORAGE DASHBOARD",
                id="welcome",
            )

            yield Static(
                self.storage_information(),
                id="storage-info",
            )

            with Horizontal(id="content"):
                with Vertical(id="systems-panel"):
                    yield Static(
                        "SISTEMAS Y CONTENIDO DETECTADO",
                        classes="panel-title",
                    )
                    yield DataTable(
                        id="systems-table",
                        cursor_type="row",
                        zebra_stripes=True,
                    )

                with Vertical(id="summary-panel"):
                    yield Static(
                        "RESUMEN DEL ANÁLISIS",
                        classes="panel-title",
                    )
                    yield Static(
                        "Preparando análisis...",
                        id="summary",
                    )

            yield Static(
                "Analizando tarjeta SD...",
                id="status",
            )

        yield Footer()

    def storage_information(self) -> str:
        return (
            f"UNIDAD: {self.drive.mountpoint}    "
            f"ETIQUETA: {self.drive.label}\n"
            f"CAPACIDAD: {format_bytes(self.drive.total_size)}    "
            f"OCUPADO: {format_bytes(self.drive.used_size)}    "
            f"LIBRE: {format_bytes(self.drive.free_size)}"
        )

    def on_mount(self) -> None:
        table = self.query_one("#systems-table", DataTable)
        table.add_columns(
            "DIRECTORIO",
            "SISTEMA",
            "ARCHIVOS",
            "TAMAÑO",
            "CSV",
            "PORTADAS",
        )

        # El análisis se ejecuta en un hilo para no congelar la interfaz.
        self.run_worker(
            self.scan_sd,
            thread=True,
            exclusive=True,
        )

    def scan_sd(self) -> None:
        try:
            analysis = SDScanner().scan(self.drive.mountpoint)
            self.app.call_from_thread(self.show_analysis, analysis)
        except OSError as error:
            self.app.call_from_thread(
                self.show_error,
                str(error),
            )

    def show_analysis(self, analysis: SDAnalysis) -> None:
        self.analysis = analysis

        table = self.query_one("#systems-table", DataTable)
        table.clear()

        for system in analysis.systems:
            table.add_row(
                system.directory,
                system.name,
                str(system.file_count),
                format_bytes(system.total_size),
                "Sí" if system.has_filelist else "No",
                str(system.image_count),
                key=system.directory,
            )

        summary = (
            f"SISTEMAS ENCONTRADOS: {analysis.system_count}\n\n"
            f"ARCHIVOS ANALIZADOS: {analysis.total_files}\n\n"
            f"ESPACIO CONTABILIZADO: "
            f"{format_bytes(analysis.total_size)}\n\n"
            f"ERRORES DE LECTURA: {analysis.scan_errors}\n\n"
            f"DIRECTORIO PROTEGIDO: rootfs\n"
            f"ESTADO: Solo lectura"
        )

        self.query_one("#summary", Static).update(summary)
        self.query_one("#status", Static).update(
            "Análisis completado. Pulsa R para volver a analizar."
        )

    def show_error(self, message: str) -> None:
        self.query_one("#status", Static).update(
            f"Error durante el análisis: {message}"
        )

    def action_refresh(self) -> None:
        self.query_one("#status", Static).update("Actualizando inventario...")
        self.run_worker(
            self.scan_sd,
            thread=True,
            exclusive=True,
        )

    def action_go_back(self) -> None:
        self.app.pop_screen()

    def on_data_table_row_selected(
        self,
        event: DataTable.RowSelected,
    ) -> None:
        if self.analysis is None:
            return

        if event.row_key is None:
            return

        directory_name = str(event.row_key.value)

        system = next(
            (
                item
                for item in self.analysis.systems
                if item.directory == directory_name
            ),
            None,
        )

        if system is None:
            return

        directory_path = Path(self.drive.mountpoint) / system.directory

        self.app.push_screen(ExplorerScreen(directory_path))
