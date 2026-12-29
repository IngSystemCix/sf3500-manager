
from pathlib import Path

from textual.app import ComposeResult
from textual.containers import Horizontal, Vertical
from textual.screen import Screen
from textual.widgets import DataTable, Footer, Header, Static
from textual_image.widget import Image as TerminalImage

from sf3500_manager.application.services.associate_game_assets import (
    AssociateGameAssetsService,
)
from sf3500_manager.domain.models.game_assets import GameAssets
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
        height: 7;
        border: round #344258;
        padding: 1;
        color: #cbd5e1;
    }

    #catalog-layout {
        height: 1fr;
    }

    #catalog-panel {
        width: 2fr;
        height: 1fr;
        border: round #344258;
        padding: 1;
    }

    #detail-panel {
        width: 1fr;
        height: 1fr;
        border: round #344258;
        padding: 1;
    }

    #catalog-table {
        height: 1fr;
        background: #10141c;
    }

    #detail-heading {
        height: 2;
        color: #62d6ff;
        text-style: bold;
    }

    #cover-preview {
        width: 1fr;
        height: 20;
        border: round #344258;
        content-align: center middle;
    }

    #cover-placeholder {
        width: 1fr;
        height: 20;
        content-align: center middle;
        color: #64748b;
        border: round #344258;
    }

    #game-details {
        height: 1fr;
        padding: 1 0;
        color: #cbd5e1;
    }

    #status {
        height: 3;
        color: #94a3b8;
    }
    """

    def __init__(self, csv_path: str | Path) -> None:
        super().__init__()

        self.csv_path = Path(csv_path)
        self.assets: list[GameAssets] = []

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

            with Horizontal(id="catalog-layout"):

                with Vertical(id="catalog-panel"):
                    yield Static("REGISTROS DEL CATÁLOGO")

                    yield DataTable(
                        id="catalog-table",
                        cursor_type="row",
                        zebra_stripes=True,
                    )

                with Vertical(id="detail-panel"):
                    yield Static(
                        "DETALLE DEL JUEGO",
                        id="detail-heading",
                    )

                    yield Static(
                        "Selecciona un juego del catálogo.",
                        id="cover-placeholder",
                    )

                    yield TerminalImage(
                        id="cover-preview",
                    )

                    yield Static(
                        "Esperando selección...",
                        id="game-details",
                        markup=False,
                    )

            yield Static(
                "Modo de solo lectura | ↑ ↓ Navegar | ESC Volver",
                id="status",
            )

        yield Footer()

    def on_mount(self) -> None:
        self.query_one("#cover-preview", TerminalImage).styles.display = (
            "none"
        )

        self.run_worker(
            self.inspect_catalog,
            thread=True,
            exclusive=True,
        )

    def inspect_catalog(self) -> None:
        try:
            result = CatalogParser().parse(self.csv_path)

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

    def show_catalog(self, result, assets: list[GameAssets]) -> None:
        self.assets = assets

        table = self.query_one("#catalog-table", DataTable)
        table.clear(columns=True)

        table.add_columns(
            "ARCHIVO CSV",
            "NOMBRE",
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
            f"FILAS INVÁLIDAS: {len(result.invalid_rows)}"
        )

        issues = []

        if result.duplicate_filenames:
            issues.append(
                f"Duplicados: {', '.join(result.duplicate_filenames[:5])}"
            )

        if result.missing_files:
            issues.append(
                f"Archivos no encontrados: "
                f"{', '.join(result.missing_files[:5])}"
            )

        if result.invalid_rows:
            issues.append(
                f"Filas inválidas: {result.invalid_rows[:10]}"
            )

        if ambiguous_covers:
            issues.append(
                f"Portadas ambiguas: {ambiguous_covers}"
            )

        status = (
            " | ".join(issues)
            if issues
            else "Catálogo sin anomalías detectadas."
        )

        self.query_one("#status", Static).update(status)

        if not assets:
            self.show_empty_catalog()

    def on_data_table_row_highlighted(
        self,
        event: DataTable.RowHighlighted,
    ) -> None:
        row_value = event.row_key.value
        if row_value is None:
            return

        try:
            index = int(row_value)
        except (ValueError, AttributeError):
            return

        if 0 <= index < len(self.assets):
            self.show_game_details(self.assets[index])

    def show_game_details(self, asset: GameAssets) -> None:
        entry = asset.entry

        image_widget = self.query_one(
            "#cover-preview",
            TerminalImage,
        )

        placeholder = self.query_one(
            "#cover-placeholder",
            Static,
        )

        details = self.query_one(
            "#game-details",
            Static,
        )

        # PORTADA
        if asset.has_cover and asset.cover_path is not None:
            cover_path = Path(asset.cover_path)

            try:
                # Validamos que realmente sea una imagen.
                from PIL import Image as PILImage

                with PILImage.open(cover_path) as image:
                    image.verify()

                image_widget.image = cover_path
                image_widget.styles.display = "block"
                placeholder.styles.display = "none"

            except (OSError, ValueError) as error:
                image_widget.styles.display = "none"
                placeholder.styles.display = "block"
                placeholder.update(
                    f"Portada no válida:\n{error}"
                )

        else:
            image_widget.image = None
            image_widget.styles.display = "none"
            placeholder.styles.display = "block"

            if asset.ambiguous_cover:
                placeholder.update(
                    "Se encontraron varias portadas.\n"
                    "La asociación requiere revisión."
                )
            else:
                placeholder.update(
                    "No se encontró una portada."
                )

        # ARCHIVO DEL JUEGO
        if asset.has_game_file and asset.game_file_path is not None:
            game_path = Path(asset.game_file_path)

            try:
                game_size = game_path.stat().st_size
                game_size_text = self.format_bytes(game_size)
            except OSError:
                game_size_text = "No disponible"

            game_information = (
                "ENCONTRADO\n"
                f"Ruta: {game_path}\n"
                f"Tamaño: {game_size_text}"
            )
        else:
            game_information = (
                "NO ENCONTRADO\n"
                "No se localizó el archivo físico registrado."
            )

        # INFORMACIÓN DE PORTADA
        if asset.has_cover:
            cover_information = (
                f"Ruta: {asset.cover_path}"
            )
        elif asset.ambiguous_cover:
            candidates = "\n".join(
                asset.cover_candidates[:5]
            )
            cover_information = (
                f"Portadas candidatas:\n{candidates}"
            )
        else:
            cover_information = "Sin portada asociada."

        localized_title = (
            entry.localized_title
            if entry.localized_title
            else "No disponible"
        )

        details.update(
            f"NOMBRE:\n{entry.title}\n\n"
            f"NOMBRE LOCALIZADO:\n{localized_title}\n\n"
            f"ARCHIVO CSV:\n{entry.filename}\n\n"
            f"LÍNEA CSV: {entry.line_number}\n\n"
            f"ESTADO DEL JUEGO:\n{game_information}\n\n"
            f"PORTADA:\n{cover_information}"
        )

    def show_empty_catalog(self) -> None:
        self.query_one("#game-details", Static).update(
            "El catálogo no contiene registros válidos."
        )

        self.query_one("#cover-placeholder", Static).update(
            "Sin juegos para mostrar."
        )

    def show_error(self, message: str) -> None:
        self.query_one("#summary", Static).update(
            f"No se pudo analizar el catálogo:\n{message}"
        )

        self.query_one("#status", Static).update(
            "Revisa el archivo CSV, sus permisos y la estructura."
        )

        self.query_one("#game-details", Static).update(
            "No hay información disponible."
        )

    @staticmethod
    def format_bytes(value: int) -> str:
        units = ("B", "KB", "MB", "GB", "TB")
        size = float(value)

        for unit in units:
            if size < 1024 or unit == "TB":
                return f"{size:.2f} {unit}"

            size /= 1024

        return f"{size:.2f} TB"

    def action_go_back(self) -> None:
        self.app.pop_screen()
