
from typing import ClassVar

from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, Vertical
from textual.screen import ModalScreen
from textual.widgets import Button, DataTable, Static

from sf3500_manager.domain.models.game_assets import GameAssets


class CatalogDeleteSelectionScreen(ModalScreen[set[str] | None]):
    """Permite seleccionar múltiples juegos para eliminarlos."""

    BINDINGS: ClassVar[
        list[Binding | tuple[str, str] | tuple[str, str, str]]
    ] = [
        Binding("escape", "cancel", "Cancelar"),
        Binding("space", "toggle_current", "Seleccionar"),
    ]

    CSS = """
    CatalogDeleteSelectionScreen {
        align: center middle;
        background: #10141c;
    }

    #dialog {
        width: 90%;
        height: 90%;
        border: round #ef4444;
        background: #10141c;
        padding: 1 2;
    }

    #heading {
        height: 2;
        color: #ef4444;
        text-style: bold;
    }

    #instructions {
        height: 2;
        color: #cbd5e1;
    }

    #games {
        height: 1fr;
        background: #10141c;
    }

    #selection-status {
        height: 2;
        color: #94a3b8;
    }

    #buttons {
        height: auto;
        align: center middle;
        margin-top: 1;
    }

    #buttons Button {
        margin: 0 1;
    }
    """

    def __init__(self, assets: list[GameAssets]) -> None:
        super().__init__()

        self.assets = assets
        self.selected_filenames: set[str] = set()

    def compose(self) -> ComposeResult:
        with Vertical(id="dialog"):
            yield Static(
                "SELECCIONAR JUEGOS PARA ELIMINAR",
                id="heading",
            )

            yield Static(
                "Usa ↑ ↓ para navegar y ESPACIO para seleccionar. "
                "La selección se realiza por archivo.",
                id="instructions",
            )

            yield DataTable(
                id="games",
                cursor_type="row",
                zebra_stripes=True,
            )

            yield Static("", id="selection-status")

            with Horizontal(id="buttons"):
                yield Button("Seleccionar todos", id="all")
                yield Button("Limpiar", id="clear")
                yield Button(
                    "Continuar",
                    id="continue",
                    variant="error",
                )
                yield Button("Cancelar", id="cancel")

    def on_mount(self) -> None:
        self._render_table()

    def _render_table(self) -> None:
        table = self.query_one("#games", DataTable)

        table.clear(columns=True)

        table.add_columns(
            "SELECCIÓN",
            "NOMBRE",
            "ARCHIVO",
            "JUEGO",
            "PORTADA",
        )

        for index, asset in enumerate(self.assets):
            filename_key = self._key(asset.entry.filename)

            selected = filename_key in self.selected_filenames

            if asset.ambiguous_cover:
                cover_status = "Ambigua"
            elif asset.has_cover:
                cover_status = "Encontrada"
            else:
                cover_status = "No encontrada"

            table.add_row(
                "[X]" if selected else "[ ]",
                asset.entry.title,
                asset.entry.filename,
                "Encontrado" if asset.has_game_file else "No encontrado",
                cover_status,
                key=str(index),
            )

        self._update_status()

    def _update_status(self) -> None:
        self.query_one("#selection-status", Static).update(
            f"Juegos seleccionados: {len(self.selected_filenames)}"
        )

    def action_toggle_current(self) -> None:
        table = self.query_one("#games", DataTable)
        index = table.cursor_row

        if not 0 <= index < len(self.assets):
            return

        filename_key = self._key(self.assets[index].entry.filename)

        if filename_key in self.selected_filenames:
            self.selected_filenames.remove(filename_key)
        else:
            self.selected_filenames.add(filename_key)

        self._render_table()
        table.move_cursor(row=index)

    def on_button_pressed(self, event: Button.Pressed) -> None:
        button_id = event.button.id

        if button_id == "all":
            self.selected_filenames = {
                self._key(asset.entry.filename)
                for asset in self.assets
            }
            self._render_table()

        elif button_id == "clear":
            self.selected_filenames.clear()
            self._render_table()

        elif button_id == "continue":
            if not self.selected_filenames:
                self.notify(
                    "Selecciona al menos un juego.",
                    severity="warning",
                )
                return

            self.dismiss(set(self.selected_filenames))

        elif button_id == "cancel":
            self.action_cancel()

    def action_cancel(self) -> None:
        self.dismiss(None)

    @staticmethod
    def _key(filename: str) -> str:
        return filename.strip().casefold()
