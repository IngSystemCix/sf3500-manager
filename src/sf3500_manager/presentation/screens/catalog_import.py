from pathlib import Path
from typing import ClassVar

from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, Vertical
from textual.screen import Screen
from textual.widgets import Button, Footer, Header, Input, Static

from sf3500_manager.application.models.game_import import GameImportItem


class CatalogImportScreen(Screen[tuple[GameImportItem, ...] | None]):
    """Pantalla para seleccionar e importar juegos."""

    BINDINGS: ClassVar[list[Binding | tuple[str, str] | tuple[str, str, str]]] = [
        Binding("escape", "cancel", "Cancelar"),
    ]

    CSS = """
    CatalogImportScreen {
        background: #10141c;
    }

    #import-container {
        width: 1fr;
        height: 1fr;
        padding: 2 4;
        align: center middle;
    }

    #import-panel {
        width: 1fr;
        max-width: 100;
        height: auto;
        border: round #344258;
        padding: 2;
    }

    #import-title {
        height: 3;
        color: #62d6ff;
        text-style: bold;
    }

    .field-label {
        height: 2;
        color: #cbd5e1;
    }

    Input {
        margin-bottom: 1;
    }

    #import-help {
        height: auto;
        color: #94a3b8;
        margin-bottom: 2;
    }

    #import-actions {
        height: 3;
        align: right middle;
    }

    #import-actions Button {
        margin-left: 1;
    }
    """

    def compose(self) -> ComposeResult:
        yield Header()

        with Vertical(id="import-container"), Vertical(id="import-panel"):
            yield Static(
                "SF3500 MANAGER / IMPORTAR JUEGOS",
                id="import-title",
            )

            yield Static(
                "Rutas de los archivos ROM (separadas por ;):",
                classes="field-label",
            )

            yield Input(
                placeholder=(r"C:\Games\Juego1.gba;C:\Games\Juego2.gba"),
                id="rom-paths",
            )

            yield Static(
                "Los títulos se generarán automáticamente desde "
                "los nombres de archivo. No incluyas el carácter ; "
                "en las rutas.",
                id="import-help",
            )

            with Horizontal(id="import-actions"):
                yield Button(
                    "Cancelar",
                    id="cancel",
                    variant="default",
                )
                yield Button(
                    "Importar",
                    id="import",
                    variant="success",
                )

        yield Footer()

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "cancel":
            self.dismiss(None)
            return

        if event.button.id != "import":
            return

        raw_paths = self.query_one("#rom-paths", Input).value.strip()

        if not raw_paths:
            self.notify(
                "Introduce al menos una ruta de archivo ROM.",
                severity="warning",
            )
            return

        paths = [
            Path(value.strip().strip('"')).expanduser()
            for value in raw_paths.split(";")
            if value.strip()
        ]

        if not paths:
            self.notify(
                "No se encontraron rutas para importar.",
                severity="warning",
            )
            return

        items = tuple(
            GameImportItem(
                source_path=path,
                title=path.stem.replace("_", " ").strip(),
            )
            for path in paths
        )

        self.dismiss(items)

    def action_cancel(self) -> None:
        self.dismiss(None)
