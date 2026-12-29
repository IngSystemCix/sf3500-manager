
from typing import ClassVar

from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, Vertical
from textual.screen import ModalScreen
from textual.widgets import Button, Static

from sf3500_manager.application.services.delete_games import GameDeletionPlan


class CatalogDeleteConfirmScreen(ModalScreen[bool]):
    """Solicita confirmación antes de eliminar juegos."""

    BINDINGS: ClassVar[
        list[Binding | tuple[str, str] | tuple[str, str, str]]
    ] = [
        Binding("escape", "cancel", "Cancelar"),
    ]

    CSS = """
    CatalogDeleteConfirmScreen {
        align: center middle;
        background: #10141c;
    }

    #dialog {
        width: 75%;
        height: auto;
        max-height: 90%;
        border: round #ef4444;
        background: #10141c;
        padding: 2;
    }

    #heading {
        height: 2;
        color: #ef4444;
        text-style: bold;
    }

    #description {
        height: auto;
        color: #cbd5e1;
        margin-bottom: 1;
    }

    #summary {
        height: auto;
        border: round #344258;
        padding: 1;
        margin-bottom: 1;
    }

    #warning {
        height: auto;
        color: #fbbf24;
        margin-bottom: 1;
    }

    #buttons {
        height: auto;
        align: center middle;
    }

    #buttons Button {
        margin: 0 1;
    }
    """

    def __init__(self, plan: GameDeletionPlan) -> None:
        super().__init__()
        self.plan = plan

    def compose(self) -> ComposeResult:
        with Vertical(id="dialog"):
            yield Static(
                "CONFIRMAR ELIMINACIÓN",
                id="heading",
            )

            yield Static(
                "Esta operación eliminará los registros seleccionados "
                "del catálogo y sus archivos físicos.",
                id="description",
            )

            yield Static(
                f"REGISTROS CSV: {len(self.plan.removed_entries)}\n"
                f"JUEGOS FÍSICOS: {len(self.plan.game_files)}\n"
                f"PORTADAS: {len(self.plan.cover_files)}\n"
                f"JUEGOS SELECCIONADOS: {self.plan.selected_games}\n"
                f"PORTADAS AMBIGUAS CONSERVADAS: "
                f"{self.plan.skipped_ambiguous_covers}\n"
                f"PORTADAS COMPARTIDAS CONSERVADAS: "
                f"{self.plan.skipped_shared_covers}",
                id="summary",
            )

            yield Static(
                "Se creará un backup de filelist.csv. "
                "La operación no se puede deshacer desde esta pantalla.",
                id="warning",
            )

            with Horizontal(id="buttons"):
                yield Button(
                    "Cancelar",
                    id="cancel",
                    variant="default",
                )

                yield Button(
                    "Eliminar definitivamente",
                    id="confirm",
                    variant="error",
                )

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "confirm":
            self.dismiss(True)

        elif event.button.id == "cancel":
            self.action_cancel()

    def action_cancel(self) -> None:
        self.dismiss(False)
