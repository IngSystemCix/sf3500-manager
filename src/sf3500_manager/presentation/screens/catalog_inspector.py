
from pathlib import Path

from textual.app import ComposeResult
from textual.containers import Vertical
from textual.screen import Screen
from textual.widgets import DataTable, Footer, Header, Static

from sf3500_manager.application.services.associate_game_assets import (
    AssociateGameAssetsService,
)
from sf3500_manager.infrastructure.csv.catalog_parser import CatalogParser


class CatalogInspectorScreen(Screen):
    BINDINGS = [
        ("escape", "go_back", "Volver"),
        ("q", "quit", "Salir"),
    ]

    CSS = """
    CatalogInspectorScreen {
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
        height: 9;
        border: round #344258;
        padding: 1;
        color: #cbd5e1;
    }

    #catalog-panel {
        height: 1fr;
        border: round #344258;
        padding: 1;
    }

    #catalog-table {
        height: 1fr;
        background: #10141c;
    }

    #status {
        height: 3;
        color: #94a3b8;
    }
    """

    def __init__(self, csv_path: str | Path) -> None:
        super().__init__()
        self.csv_path = Path(csv_path)

    def compose(self) -> ComposeResult:
        yield Header()

        with Vertical(id="container"):
            yield Static(
                f"SF3500 MANAGER / CATALOG / {self.csv_path.name}",
                id="heading",
            )

            yield Static(
                "Analizando catálogo y asociando archivos...",
                id="summary",
            )

            with Vertical(id="catalog-panel"):
                yield Static("REGISTROS DEL CATÁLOGO")
                yield DataTable(
                    id="catalog-table",
                    cursor_type="row",
                    zebra_stripes=True,
                )

            yield Static("Modo de solo lectura", id="status")

        yield Footer()

    def on_mount(self) -> None:
        self.run_worker(
            self.inspect_catalog,
            thread=True,
            exclusive=True,
        )

    def inspect_catalog(self) -> None:
        try:
            parser = CatalogParser()
            result = parser.parse(self.csv_path)

            assets = AssociateGameAssetsService().execute(
                self.csv_path.parent,
                result.entries,
            )

            self.app.call_from_thread(
                self.show_catalog,
                result,
                assets,
            )

        except Exception as error:
            self.app.call_from_thread(
                self.show_error,
                str(error),
            )

    def show_catalog(self, result, assets) -> None:
        table = self.query_one("#catalog-table", DataTable)

        table.clear(columns=True)

        table.add_columns(
            "ARCHIVO CSV",
            "NOMBRE",
            "NOMBRE LOCALIZADO",
            "JUEGO",
            "PORTADA",
        )

        for index, asset in enumerate(assets):
            if asset.ambiguous_cover:
                cover_status = "Ambigua"
            elif asset.has_cover:
                cover_status = "Encontrada"
            else:
                cover_status = "No encontrada"

            game_status = (
                "Encontrado"
                if asset.has_game_file
                else "No encontrado"
            )

            table.add_row(
                asset.entry.filename,
                asset.entry.title,
                asset.entry.localized_title,
                game_status,
                cover_status,
                key=str(index),
            )

        games_found = sum(
            asset.has_game_file for asset in assets
        )

        covers_found = sum(
            asset.has_cover for asset in assets
        )

        ambiguous_covers = sum(
            asset.ambiguous_cover for asset in assets
        )

        self.query_one("#summary", Static).update(
            f"REGISTROS: {result.total_rows}\n"
            f"REGISTROS VÁLIDOS: {len(result.entries)}\n"
            f"JUEGOS ENCONTRADOS: {games_found}\n"
            f"PORTADAS ENCONTRADAS: {covers_found}\n"
            f"PORTADAS AMBIGUAS: {ambiguous_covers}\n"
            f"CODIFICACIÓN: {result.encoding}\n"
            f"SEPARADOR: {result.delimiter!r}\n"
            f"FILAS INVÁLIDAS: {len(result.invalid_rows)}"
        )

        issues = []

        if result.duplicate_filenames:
            issues.append(
                "Duplicados: "
                + ", ".join(result.duplicate_filenames[:5])
            )

        if result.missing_files:
            issues.append(
                "Archivos no encontrados: "
                + ", ".join(result.missing_files[:5])
            )

        if result.invalid_rows:
            issues.append(
                f"Filas inválidas: {result.invalid_rows[:10]}"
            )

        if ambiguous_covers:
            issues.append(
                f"Portadas ambiguas: {ambiguous_covers}"
            )

        if issues:
            status = " | ".join(issues)
        else:
            status = "Catálogo sin anomalías detectadas."

        self.query_one("#status", Static).update(status)

    def show_error(self, message: str) -> None:
        self.query_one("#summary", Static).update(
            f"No se pudo analizar el catálogo:\n{message}"
        )

        self.query_one("#status", Static).update(
            "Revisa el archivo CSV, sus permisos y la estructura del directorio."
        )

    def action_go_back(self) -> None:
        self.app.pop_screen()
