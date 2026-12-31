from textual.app import ComposeResult
from textual.containers import Horizontal, Vertical
from textual.screen import ModalScreen
from textual.widgets import Button, Input, Static


class CatalogRenameTitleScreen(ModalScreen[str | None]):
    """Diálogo para editar el título visible de un juego."""

    CSS = """
    CatalogRenameTitleScreen {
        align: center middle;
        background: $background 60%;
    }

    #rename-dialog {
        width: 70;
        max-width: 90%;
        height: auto;
        border: round #62d6ff;
        background: #10141c;
        padding: 1 2;
    }

    #rename-heading {
        height: 2;
        color: #62d6ff;
        text-style: bold;
    }

    #rename-description {
        height: auto;
        color: #cbd5e1;
        margin-bottom: 1;
    }

    #rename-input {
        margin-bottom: 1;
    }

    #rename-buttons {
        height: 3;
        align: right middle;
    }

    #rename-buttons Button {
        margin-left: 1;
    }
    """

    def __init__(self, current_title: str) -> None:
        super().__init__()
        self.current_title = current_title

    def compose(self) -> ComposeResult:
        with Vertical(id="rename-dialog"):
            yield Static("RENOMBRAR TÍTULO", id="rename-heading")

            yield Static(
                "Introduce el nuevo nombre que aparecerá en la consola.\n"
                "El archivo ROM y el título localizado no serán modificados.",
                id="rename-description",
            )

            yield Input(
                value=self.current_title,
                placeholder="Nuevo título...",
                id="rename-input",
                max_length=255,
            )

            with Horizontal(id="rename-buttons"):
                yield Button(
                    "Cancelar",
                    variant="default",
                    id="cancel",
                )
                yield Button(
                    "Guardar",
                    variant="primary",
                    id="save",
                )

    def on_mount(self) -> None:
        self.query_one("#rename-input", Input).focus()

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "cancel":
            self.dismiss(None)
            return

        if event.button.id == "save":
            self._save_title()

    def on_input_submitted(self, event: Input.Submitted) -> None:
        if event.input.id == "rename-input":
            self._save_title()

    def _save_title(self) -> None:
        title = self.query_one("#rename-input", Input).value.strip()

        if not title:
            self.notify(
                "El título no puede estar vacío.",
                severity="warning",
            )
            return

        if "\n" in title or "\r" in title:
            self.notify(
                "El título no puede contener saltos de línea.",
                severity="warning",
            )
            return

        self.dismiss(title)
