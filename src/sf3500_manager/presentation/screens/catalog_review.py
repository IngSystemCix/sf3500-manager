
from typing import ClassVar

from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, Vertical
from textual.screen import ModalScreen
from textual.widgets import Button, DataTable, Static

from sf3500_manager.domain.models.catalog_duplicate import DuplicateGroup
from sf3500_manager.domain.models.catalog_entry import CatalogEntry


class CatalogReviewScreen(ModalScreen[dict[str, CatalogEntry] | None]):
    """Permite seleccionar una fila completa para cada grupo conflictivo."""

    BINDINGS: ClassVar[
        list[Binding | tuple[str, str] | tuple[str, str, str]]
    ] = [
        Binding("escape", "cancel", "Cancelar"),
        Binding("left", "previous_group", "Anterior"),
        Binding("right", "next_group", "Siguiente"),
    ]

    CSS = """
    CatalogReviewScreen {
        align: center middle;
        background: #10141c;
    }

    #dialog {
        width: 90%;
        height: 90%;
        border: round #62d6ff;
        background: #10141c;
        padding: 1 2;
    }

    #heading {
        height: auto;
        color: #62d6ff;
        text-style: bold;
        margin-bottom: 1;
    }

    #instructions {
        height: auto;
        color: #cbd5e1;
        margin-bottom: 1;
    }

    #group-info {
        height: auto;
        color: #fbbf24;
        margin-bottom: 1;
    }

    #entries {
        height: 1fr;
        min-height: 8;
        background: #10141c;
    }

    #selection-status {
        height: 2;
        color: #94a3b8;
        margin-top: 1;
    }

    #buttons {
        height: auto;
        margin-top: 1;
        align: center middle;
    }

    #buttons Button {
        margin: 0 1;
    }
    """

    def __init__(self, groups: tuple[DuplicateGroup, ...]) -> None:
        super().__init__()

        if not groups:
            raise ValueError(
                "La pantalla requiere al menos un grupo conflictivo."
            )

        self.groups = groups
        self.current_index = 0
        self.selected_entries: dict[str, CatalogEntry] = {}

    def compose(self) -> ComposeResult:
        with Vertical(id="dialog"):
            yield Static(
                "REVISIÓN MANUAL DE DUPLICADOS",
                id="heading",
            )

            yield Static(
                "Selecciona una fila completa. Se conservarán exactamente "
                "su archivo, título y nombre localizado.",
                id="instructions",
            )

            yield Static("", id="group-info")

            yield DataTable(
                id="entries",
                cursor_type="row",
                zebra_stripes=True,
            )

            yield Static("", id="selection-status")

            with Horizontal(id="buttons"):
                yield Button(
                    "Anterior",
                    id="previous",
                    variant="default",
                )

                yield Button(
                    "Guardar selección",
                    id="choose",
                    variant="primary",
                )

                yield Button(
                    "Siguiente",
                    id="next",
                    variant="default",
                )

                yield Button(
                    "Finalizar revisión",
                    id="finish",
                    variant="success",
                    disabled=True,
                )

                yield Button(
                    "Cancelar",
                    id="cancel",
                    variant="error",
                )

    def on_mount(self) -> None:
        self._render_group()

    def _render_group(self) -> None:
        group = self.groups[self.current_index]

        self.query_one("#group-info", Static).update(
            f"Grupo {self.current_index + 1} de {len(self.groups)}\n"
            f"Archivo: {group.filename}\n"
            f"Registros candidatos: {len(group.entries)}"
        )

        table = self.query_one("#entries", DataTable)
        table.clear(columns=True)

        table.add_columns(
            "N.º",
            "Título",
            "Nombre localizado",
            "Línea",
            "Archivo físico",
        )

        selected = self.selected_entries.get(
            self._key(group.filename)
        )

        selected_index = 0

        for index, entry in enumerate(group.entries):
            table.add_row(
                str(index + 1),
                entry.title or "(vacío)",
                entry.localized_title or "(vacío)",
                str(entry.line_number),
                "Sí" if entry.file_exists else "No",
                key=str(index),
            )

            if selected is not None and entry == selected:
                selected_index = index

        if group.entries:
            table.move_cursor(row=selected_index)

        self._update_selection_status()

    def _update_selection_status(self) -> None:
        resolved_groups = len(self.selected_entries)
        total_groups = len(self.groups)

        self.query_one("#selection-status", Static).update(
            f"Grupos resueltos: {resolved_groups} / {total_groups}"
        )

        self.query_one("#previous", Button).disabled = (
            self.current_index == 0
        )

        self.query_one("#next", Button).disabled = (
            self.current_index >= total_groups - 1
        )

        self.query_one("#finish", Button).disabled = (
            resolved_groups != total_groups
        )

    def on_button_pressed(self, event: Button.Pressed) -> None:
        button_id = event.button.id

        if button_id == "cancel":
            self.action_cancel()

        elif button_id == "previous":
            self.action_previous_group()

        elif button_id == "next":
            self.action_next_group()

        elif button_id == "choose":
            self._save_current_selection()

        elif (
            button_id == "finish"
            and len(self.selected_entries) == len(self.groups)
        ):
            self.dismiss(dict(self.selected_entries))

    def _save_current_selection(self) -> None:
        group = self.groups[self.current_index]
        table = self.query_one("#entries", DataTable)

        selected_index = table.cursor_row

        if not 0 <= selected_index < len(group.entries):
            self.notify(
                "Selecciona un registro de la tabla.",
                severity="warning",
            )
            return

        selected_entry = group.entries[selected_index]

        self.selected_entries[self._key(group.filename)] = selected_entry

        self.notify(
            f"Selección guardada: línea {selected_entry.line_number}.",
            severity="information",
        )

        self._render_group()

    def action_previous_group(self) -> None:
        if self.current_index > 0:
            self.current_index -= 1
            self._render_group()

    def action_next_group(self) -> None:
        if self.current_index < len(self.groups) - 1:
            self.current_index += 1
            self._render_group()

    def action_cancel(self) -> None:
        self.dismiss(None)

    @staticmethod
    def _key(filename: str) -> str:
        return filename.strip().casefold()
