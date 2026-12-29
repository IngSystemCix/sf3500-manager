from typing import ClassVar

from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, Vertical
from textual.widgets import (
    Button,
    DataTable,
    Footer,
    Header,
    Static,
)

from sf3500_manager.infrastructure.storage.drive_detector import (
    DriveInfo,
    detect_drives,
    format_bytes,
)
from sf3500_manager.presentation.screens.dashboard import DashboardScreen


class SF3500App(App[None]):
    TITLE = "SF3500 MANAGER"
    SUB_TITLE = "SD CARD MANAGEMENT"

    BINDINGS: ClassVar[list[Binding | tuple[str, str] | tuple[str, str, str]]] = [
        ("r", "refresh", "Actualizar"),
        ("enter", "select_drive", "Seleccionar"),
        ("q", "quit", "Salir"),
    ]

    CSS = """
    Screen {
        background: #10141c;
    }

    #main {
        height: 1fr;
        padding: 1 2;
    }

    #heading {
        height: 3;
        color: #62d6ff;
        content-align: left middle;
        text-style: bold;
    }

    #workspace {
        height: 1fr;
        layout: horizontal;
    }

    #drive-panel {
        width: 65%;
        border: round #344258;
        padding: 1;
        margin-right: 1;
    }

    #detail-panel {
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

    #details {
        height: 1fr;
        color: #cbd5e1;
    }

    #status {
        height: 3;
        color: #94a3b8;
        content-align: left middle;
    }

    #actions {
        height: 3;
        align: right middle;
    }

    Button {
        margin-left: 1;
    }

    #select-drive {
        background: #087ea4;
    }
    """

    def __init__(self) -> None:
        super().__init__()
        self.drives: list[DriveInfo] = []
        self.selected_drive: DriveInfo | None = None
        self.active_drive: DriveInfo | None = None

    def compose(self) -> ComposeResult:
        yield Header()

        with Vertical(id="main"):
            yield Static(
                "  SF3500 MANAGER  /  DEVICE SELECTOR",
                id="heading",
            )

            with Horizontal(id="workspace"):
                with Vertical(id="drive-panel"):
                    yield Static(
                        "AVAILABLE STORAGE DEVICES",
                        classes="panel-title",
                    )
                    yield DataTable(
                        id="drive-table",
                        cursor_type="row",
                        zebra_stripes=True,
                    )

                with Vertical(id="detail-panel"):
                    yield Static(
                        "DEVICE INFORMATION",
                        classes="panel-title",
                    )
                    yield Static(
                        "Selecciona una unidad para consultar sus detalles.",
                        id="details",
                    )

            yield Static(
                "Esperando detección de dispositivos...",
                id="status",
            )

            with Horizontal(id="actions"):
                yield Button(
                    "Actualizar [R]",
                    id="refresh",
                    variant="default",
                )
                yield Button(
                    "Seleccionar [ENTER]",
                    id="select-drive",
                    variant="primary",
                    disabled=True,
                )

        yield Footer()

    def on_mount(self) -> None:
        table = self.query_one("#drive-table", DataTable)

        table.add_columns(
            "UNIDAD",
            "ETIQUETA",
            "FORMATO",
            "CAPACIDAD",
            "LIBRE",
            "SF3500",
        )

        self.refresh_drives()

    def refresh_drives(self) -> None:
        table = self.query_one("#drive-table", DataTable)
        table.clear()

        self.drives = detect_drives()
        self.selected_drive = None
        self.query_one("#select-drive", Button).disabled = True

        if not self.drives:
            self.query_one("#details", Static).update(
                "No se encontraron unidades extraíbles "
                "ni unidades con estructura SF3500."
            )
            self.query_one("#status", Static).update(
                "Conecta una tarjeta SD y pulsa R para actualizar."
            )
            return

        for drive in self.drives:
            status = "RECONOCIDA" if drive.is_sf3500() else "POR ANALIZAR"

            table.add_row(
                drive.mountpoint,
                drive.label,
                drive.filesystem,
                format_bytes(drive.total_size),
                format_bytes(drive.free_size),
                status,
                key=drive.mountpoint,
            )

        self.query_one("#status", Static).update(
            f"{len(self.drives)} dispositivo(s) detectado(s)."
        )

    def on_data_table_row_highlighted(
        self,
        event: DataTable.RowHighlighted,
    ) -> None:
        if event.cursor_row >= len(self.drives):
            return

        self.selected_drive = self.drives[event.cursor_row]
        self.show_drive_details(self.selected_drive)

    def show_drive_details(self, drive: DriveInfo) -> None:
        status = (
            "SF3500 DETECTADA"
            if drive.is_sf3500()
            else "UNIDAD EXTRAÍBLE / SIN CONFIRMAR"
        )

        matches = ", ".join(drive.sf3500_matches) or "Ninguna"

        details = (
            f"UNIDAD: {drive.mountpoint}\n\n"
            f"ETIQUETA: {drive.label}\n"
            f"SISTEMA DE ARCHIVOS: {drive.filesystem}\n\n"
            f"ESTADO: {status}\n"
            f"TIPO: {'Extraíble' if drive.removable else 'Fijo'}\n\n"
            f"CAPACIDAD: {format_bytes(drive.total_size)}\n"
            f"OCUPADO: {format_bytes(drive.used_size)}\n"
            f"DISPONIBLE: {format_bytes(drive.free_size)}\n\n"
            f"DIRECTORIOS SF3500:\n{matches}"
        )

        self.query_one("#details", Static).update(details)
        self.query_one("#select-drive", Button).disabled = False

    def action_refresh(self) -> None:
        self.refresh_drives()

    def action_select_drive(self) -> None:
        if self.selected_drive is None:
            return

        self.activate_drive()

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "refresh":
            self.refresh_drives()

        elif event.button.id == "select-drive":
            self.activate_drive()

    def activate_drive(self) -> None:
        if self.selected_drive is None:
            return

        self.active_drive = self.selected_drive
        self.push_screen(DashboardScreen(self.active_drive))
