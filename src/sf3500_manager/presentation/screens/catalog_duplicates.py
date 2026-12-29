from typing import ClassVar

from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Vertical
from textual.screen import Screen
from textual.widgets import DataTable, Footer, Header, Static

from sf3500_manager.application.services.catalog_merge import (
    CatalogMergeService,
)
from sf3500_manager.domain.models.catalog_duplicate import (
    CatalogDeduplicationResult,
)
from sf3500_manager.domain.models.catalog_entry import CatalogAnalysis


class CatalogDuplicatesScreen(Screen):
    BINDINGS: ClassVar[list[Binding | tuple[str, str] | tuple[str, str, str]]] = [
        ("escape", "go_back", "Volver"),
        ("q", "quit", "Salir"),
    ]

    CSS = """
    CatalogDuplicatesScreen {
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

    #summary {
        height: 5;
        border: round #344258;
        padding: 1;
        color: #cbd5e1;
    }

    #duplicates-panel {
        height: 1fr;
        border: round #344258;
        padding: 1;
    }

    #duplicates-table {
        height: 1fr;
        background: #10141c;
    }

    #details {
        height: 8;
        border: round #344258;
        padding: 1;
        color: #cbd5e1;
    }
    """

    def __init__(
        self,
        catalog_analysis: CatalogAnalysis,
        result: CatalogDeduplicationResult,
    ) -> None:
        super().__init__()

        self.catalog_analysis = catalog_analysis
        self.result = result

        self.merge_result = CatalogMergeService().execute(catalog_analysis.entries)

    def compose(self) -> ComposeResult:
        yield Header()

        with Vertical(id="container"):
            yield Static(
                "SF3500 MANAGER / CATALOG / DUPLICADOS",
                id="heading",
            )

            yield Static(
                "Analizando registros duplicados...",
                id="summary",
            )

            with Vertical(id="duplicates-panel"):
                yield Static("GRUPOS DE DUPLICADOS")

                yield DataTable(
                    id="duplicates-table",
                    cursor_type="row",
                    zebra_stripes=True,
                )

            yield Static(
                "Selecciona un grupo para revisar la recomendación.",
                id="details",
            )

        yield Footer()

    def on_mount(self) -> None:
        self.load_duplicates()

    def load_duplicates(self) -> None:
        table = self.query_one("#duplicates-table", DataTable)

        table.add_columns(
            "ARCHIVO",
            "REGISTROS",
            "CONSERVAR",
            "TÍTULO PROPUESTO",
            "CONSOLIDACIÓN",
        )

        for index, group in enumerate(self.result.groups):
            table.add_row(
                group.filename,
                str(len(group.entries)),
                f"Línea {group.recommended_entry.line_number}",
                group.merged_entry.title,
                "Pendiente" if group.requires_review else "Automática",
                key=str(index),
            )

        self.query_one("#summary", Static).update(
            f"GRUPOS DUPLICADOS: {self.result.duplicate_groups}\n"
            f"FILAS REDUNDANTES: {self.result.duplicate_rows}\n"
            f"GRUPOS CONSOLIDABLES: "
            f"{len(self.merge_result.consolidated_groups)}\n"
            f"GRUPOS PENDIENTES DE REVISIÓN: "
            f"{self.merge_result.pending_review_count}\n"
            f"FILAS VÁLIDAS TRAS CONSOLIDACIÓN PROPUESTA: "
            f"{self.merge_result.output_rows}\n"
            f"ARCHIVOS FÍSICOS: NO MODIFICADOS"
        )

        if not self.result.groups:
            self.query_one("#details", Static).update(
                "No se encontraron registros duplicados."
            )

    def on_data_table_row_highlighted(
        self,
        event: DataTable.RowHighlighted,
    ) -> None:
        row_key = event.row_key.value
        if row_key is None:
            return

        try:
            index = int(row_key)
            group = self.result.groups[index]
        except (ValueError, IndexError):
            return

        original_entries = "\n".join(
            f"Línea {entry.line_number}: {entry.title} | {entry.localized_title}"
            for entry in group.entries
        )

        details = (
            f"ARCHIVO COMPARTIDO: {group.filename}\n\n"
            f"REGISTROS ORIGINALES:\n{original_entries}\n\n"
            f"RECOMENDACIÓN: conservar línea "
            f"{group.recommended_entry.line_number}\n"
            f"TÍTULO CONSOLIDADO: {group.merged_entry.title}\n"
            f"NOMBRE LOCALIZADO: "
            f"{group.merged_entry.localized_title}\n"
            f"REVISIÓN MANUAL: "
            f"{'Sí' if group.requires_review else 'No'}"
        )

        if group.requires_review:
            details += (
                "\n\nESTADO: REQUIERE REVISIÓN MANUAL."
                "\nNo se consolidará automáticamente."
            )
        else:
            details += (
                "\n\nESTADO: CONSOLIDACIÓN AUTOMÁTICA PROPUESTA."
                "\nSe conservaría una sola referencia al archivo."
            )

        if group.conflicting_titles:
            details += "\nTÍTULOS DIFERENTES: " + " | ".join(group.conflicting_titles)

        if group.conflicting_localized_titles:
            details += "\nNOMBRES LOCALIZADOS DIFERENTES: " + " | ".join(
                group.conflicting_localized_titles
            )

        self.query_one("#details", Static).update(details)

    def action_go_back(self) -> None:
        self.app.pop_screen()
