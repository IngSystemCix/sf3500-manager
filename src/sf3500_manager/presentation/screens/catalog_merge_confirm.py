
from typing import ClassVar

from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Vertical
from textual.screen import ModalScreen
from textual.widgets import Button, Static


class CatalogMergeConfirmScreen(ModalScreen[bool]):
    BINDINGS: ClassVar[list[Binding | tuple[str, str] | tuple[str, str, str]]] = [
        Binding("escape", "cancel", "Cancelar"),
    ]

    CSS = """
    CatalogMergeConfirmScreen {
        align: center middle;
    }

    #dialog {
        width: 70;
        height: auto;
        border: round #62d6ff;
        background: #10141c;
        padding: 2;
    }

    #message {
        height: auto;
        margin-bottom: 2;
        color: #cbd5e1;
    }

    #buttons {
        height: 3;
        align: center middle;
    }
    """

    def __init__(
        self,
        original_rows: int,
        output_rows: int,
        removed_rows: int,
        backup_warning: str = "Se creará un backup del catálogo original.",
    ) -> None:
        super().__init__()

        self.message = (
            "CONFIRMAR CONSOLIDACIÓN\n\n"
            f"Filas originales: {original_rows}\n"
            f"Filas resultantes: {output_rows}\n"
            f"Filas redundantes eliminadas: {removed_rows}\n\n"
            f"{backup_warning}\n\n"
            "Esta operación modificará filelist.csv."
        )

    def compose(self) -> ComposeResult:
        with Vertical(id="dialog"):
            yield Static(self.message, id="message")

            with Vertical(id="buttons"):
                yield Button(
                    "Confirmar merge",
                    id="confirm",
                    variant="error",
                )
                yield Button(
                    "Cancelar",
                    id="cancel",
                    variant="primary",
                )

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "confirm":
            self.dismiss(True)
        elif event.button.id == "cancel":
            self.dismiss(False)

    def action_cancel(self) -> None:
        self.dismiss(False)
