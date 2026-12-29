from pathlib import Path
from typing import ClassVar

from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, Vertical
from textual.screen import Screen
from textual.widgets import DataTable, Footer, Header, Input, Static

from sf3500_manager.domain.models.game_file import GameFile
from sf3500_manager.infrastructure.storage.drive_detector import format_bytes
from sf3500_manager.infrastructure.storage.game_repository import (
    GameRepository,
)
from sf3500_manager.presentation.screens.catalog_inspector import (
    CatalogInspectorScreen,
)
from sf3500_manager.presentation.screens.csv_inspector import (
    CSVInspectorScreen,
)


class ExplorerScreen(Screen):
    BINDINGS: ClassVar[list[Binding | tuple[str, str] | tuple[str, str, str]]] = [
        ("escape", "go_back", "Volver"),
        ("r", "refresh", "Actualizar"),
        ("q", "quit", "Salir"),
    ]

    CSS = """
    ExplorerScreen {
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

    #search {
        height: 3;
        margin-bottom: 1;
    }

    #workspace {
        height: 1fr;
    }

    #file-panel {
        width: 1fr;
        border: round #344258;
        padding: 1;
    }

    #details-panel {
        width: 32%;
        border: round #344258;
        padding: 1;
        margin-left: 1;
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

    #details {
        color: #cbd5e1;
    }

    #status {
        height: 2;
        color: #94a3b8;
    }
    """

    def __init__(self, directory: str | Path) -> None:
        super().__init__()
        self.directory = Path(directory)
        self.repository = GameRepository()
        self.files: list[GameFile] = []
        self.filtered_files: list[GameFile] = []

    def compose(self) -> ComposeResult:
        yield Header()

        with Vertical(id="container"):
            yield Static(
                f"SF3500 MANAGER / EXPLORER / {self.directory.name}",
                id="heading",
            )

            yield Input(
                placeholder="Buscar por nombre o extensión...",
                id="search",
            )

            with Horizontal(id="workspace"):
                with Vertical(id="file-panel"):
                    yield Static(
                        "ARCHIVOS DEL SISTEMA",
                        classes="panel-title",
                    )
                    yield DataTable(
                        id="file-table",
                        cursor_type="row",
                        zebra_stripes=True,
                    )

                with Vertical(id="details-panel"):
                    yield Static(
                        "INFORMACIÓN DEL ARCHIVO",
                        classes="panel-title",
                    )
                    yield Static(
                        "Selecciona un archivo.",
                        id="details",
                    )

            yield Static("Preparando explorador...", id="status")

        yield Footer()

    def on_mount(self) -> None:
        table = self.query_one("#file-table", DataTable)

        table.add_columns(
            "NOMBRE",
            "TIPO",
            "TAMAÑO",
        )

        self.load_files()

    def load_files(self) -> None:
        try:
            self.files = self.repository.list_files(self.directory)
            self.apply_filter(self.query_one("#search", Input).value)
        except (OSError, ValueError) as error:
            self.query_one("#status", Static).update(str(error))

    def apply_filter(self, query: str) -> None:
        normalized = query.strip().lower()

        self.filtered_files = [
            item
            for item in self.files
            if normalized in item.name.lower() or normalized in item.extension.lower()
        ]

        table = self.query_one("#file-table", DataTable)
        table.clear()

        for index, item in enumerate(self.filtered_files):
            table.add_row(
                item.filename,
                "Directorio"
                if item.is_directory
                else (item.extension or "Sin extensión"),
                format_bytes(item.size),
                key=str(index),
            )

        self.query_one("#status", Static).update(
            f"{len(self.filtered_files)} elemento(s) encontrado(s)."
        )

    def on_input_changed(self, event: Input.Changed) -> None:
        if event.input.id == "search":
            self.apply_filter(event.value)

    def on_data_table_row_highlighted(
        self,
        event: DataTable.RowHighlighted,
    ) -> None:
        if event.cursor_row < 0:
            return

        if event.cursor_row >= len(self.filtered_files):
            return

        item = self.filtered_files[event.cursor_row]
        self.show_details(item)

    def show_details(self, item: GameFile) -> None:
        details = (
            f"NOMBRE:\n{item.filename}\n\n"
            f"TIPO:\n{'Directorio' if item.is_directory else 'Archivo'}\n\n"
            f"EXTENSIÓN:\n{item.extension or 'Ninguna'}\n\n"
            f"TAMAÑO:\n{format_bytes(item.size)}\n\n"
            f"RUTA:\n{item.path}"
        )

        self.query_one("#details", Static).update(details)

    def action_refresh(self) -> None:
        self.load_files()

    def action_go_back(self) -> None:
        self.app.pop_screen()

    def on_data_table_row_selected(
        self,
        event: DataTable.RowSelected,
    ) -> None:
        if event.row_key is None or event.row_key.value is None:
            return

        index = int(event.row_key.value)

        if not 0 <= index < len(self.filtered_files):
            return

        selected_file = self.filtered_files[index]

        if selected_file.is_directory:
            return

        if selected_file.filename.lower() == "filelist.csv":
            self.app.push_screen(CatalogInspectorScreen(selected_file.path))
        elif selected_file.extension == ".csv":
            self.app.push_screen(CSVInspectorScreen(selected_file.path))
