
import csv
from pathlib import Path
from typing import ClassVar

from PIL import Image as PILImage
from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, Vertical
from textual.screen import Screen
from textual.widgets import DataTable, Footer, Header, Static
from textual_image.widget import Image as TerminalImage

from sf3500_manager.application.services.associate_game_assets import (
    AssociateGameAssetsService,
)
from sf3500_manager.application.services.catalog_deduplication import (
    CatalogDeduplicationService,
)
from sf3500_manager.application.services.catalog_merge import CatalogMergeService
from sf3500_manager.application.services.delete_games import (
    DeleteGamesService,
    GameDeletionPlan,
    GameDeletionResult,
)
from sf3500_manager.domain.models.catalog_duplicate import (
    CatalogDeduplicationResult,
)
from sf3500_manager.domain.models.catalog_entry import CatalogAnalysis, CatalogEntry
from sf3500_manager.domain.models.catalog_merge import CatalogMergeResult
from sf3500_manager.domain.models.game_assets import GameAssets
from sf3500_manager.infrastructure.csv.catalog_parser import CatalogParser
from sf3500_manager.infrastructure.csv.catalog_writer import CatalogWriter
from sf3500_manager.presentation.screens.catalog_delete_confirm import (
    CatalogDeleteConfirmScreen,
)
from sf3500_manager.presentation.screens.catalog_delete_selection import (
    CatalogDeleteSelectionScreen,
)
from sf3500_manager.presentation.screens.catalog_duplicates import (
    CatalogDuplicatesScreen,
)
from sf3500_manager.presentation.screens.catalog_merge_confirm import (
    CatalogMergeConfirmScreen,
)
from sf3500_manager.presentation.screens.catalog_review import CatalogReviewScreen


class CatalogInspectorScreen(Screen):
    BINDINGS: ClassVar[list[Binding | tuple[str, str] | tuple[str, str, str]]] = [
        ("escape", "go_back", "Volver"),
        ("q", "quit", "Salir"),
        ("d", "show_duplicates", "Duplicados"),
        ("m", "merge_catalog", "Consolidar"),
        ("x", "delete_games", "Eliminar juegos"),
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
        overflow-y: auto;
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

        self.catalog_analysis: CatalogAnalysis | None = None
        self.deduplication_result = CatalogDeduplicationResult(groups=())
        self.catalog_loaded = False

        self.pending_merge_entries: list[CatalogEntry] = []

        self.pending_deletion_plan: GameDeletionPlan | None = None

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

                    yield TerminalImage(id="cover-preview")

                    yield Static(
                        "Esperando selección...",
                        id="game-details",
                        markup=False,
                    )

            yield Static(
                "↑ ↓ Navegar | D Duplicados | M Consolidar | "
                "X Eliminar juegos | ESC Volver",
                id="status",
            )

        yield Footer()

    def on_mount(self) -> None:
        self.query_one("#cover-preview", TerminalImage).styles.display = "none"

        self.run_worker(
            self.inspect_catalog,
            thread=True,
            exclusive=True,
        )

    # ---------------------------------------------------------
    # ANÁLISIS DEL CATÁLOGO
    # ---------------------------------------------------------

    def inspect_catalog(self) -> None:
        try:
            result = CatalogParser().parse(self.csv_path)

            assets = AssociateGameAssetsService().execute(
                self.csv_path.parent,
                result.entries,
            )

            deduplication = CatalogDeduplicationService().execute(
                result.entries
            )

            self.app.call_from_thread(
                self.show_catalog,
                result,
                assets,
                deduplication,
            )

        except (OSError, ValueError, UnicodeError, csv.Error) as error:
            self.app.call_from_thread(self.show_error, str(error))

    # ---------------------------------------------------------
    # MOSTRAR CATÁLOGO
    # ---------------------------------------------------------

    def show_catalog(
        self,
        result: CatalogAnalysis,
        assets: list[GameAssets],
        deduplication: CatalogDeduplicationResult,
    ) -> None:
        self.catalog_analysis = result
        self.assets = assets
        self.deduplication_result = deduplication
        self.catalog_loaded = True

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
                "Encontrado" if asset.has_game_file else "No encontrado"
            )

            table.add_row(
                asset.entry.filename,
                asset.entry.title,
                game_status,
                cover_status,
                key=str(index),
            )

        games_found = sum(asset.has_game_file for asset in assets)
        covers_found = sum(asset.has_cover for asset in assets)
        ambiguous_covers = sum(asset.ambiguous_cover for asset in assets)

        self.query_one("#summary", Static).update(
            f"REGISTROS: {result.total_rows}\n"
            f"REGISTROS VÁLIDOS: {len(result.entries)}\n"
            f"JUEGOS ENCONTRADOS: {games_found}\n"
            f"PORTADAS ENCONTRADAS: {covers_found}\n"
            f"PORTADAS AMBIGUAS: {ambiguous_covers}\n"
            f"GRUPOS DUPLICADOS: {deduplication.duplicate_groups}\n"
            f"FILAS REDUNDANTES: {deduplication.duplicate_rows}\n"
            f"CODIFICACIÓN: {result.encoding}\n"
            f"FILAS INVÁLIDAS: {len(result.invalid_rows)}"
        )

        issues: list[str] = []

        if result.duplicate_filenames:
            issues.append(
                f"Duplicados: {', '.join(result.duplicate_filenames[:5])}"
            )

        if result.missing_files:
            issues.append(
                f"Archivos no encontrados: {', '.join(result.missing_files[:5])}"
            )

        if result.invalid_rows:
            issues.append(f"Filas inválidas: {result.invalid_rows[:10]}")

        if ambiguous_covers:
            issues.append(f"Portadas ambiguas: {ambiguous_covers}")

        if deduplication.duplicate_groups:
            issues.append(
                f"Pulsa D para revisar {deduplication.duplicate_groups} "
                "grupos duplicados"
            )

        status = (
            " | ".join(issues)
            if issues
            else "Catálogo sin anomalías detectadas."
        )

        self.query_one("#status", Static).update(status)

        if not assets:
            self.show_empty_catalog()

    # ---------------------------------------------------------
    # SELECCIÓN DE JUEGOS
    # ---------------------------------------------------------

    def on_data_table_row_highlighted(
        self,
        event: DataTable.RowHighlighted,
    ) -> None:
        if event.row_key is None:
            return

        value = event.row_key.value
        if value is None:
            return

        try:
            index = int(value)
        except (ValueError, AttributeError):
            return

        if 0 <= index < len(self.assets):
            self.show_game_details(self.assets[index])

    # ---------------------------------------------------------
    # DETALLE DEL JUEGO
    # ---------------------------------------------------------

    def show_game_details(self, asset: GameAssets) -> None:
        entry = asset.entry

        image_widget = self.query_one("#cover-preview", TerminalImage)
        placeholder = self.query_one("#cover-placeholder", Static)
        details = self.query_one("#game-details", Static)

        if asset.has_cover and asset.cover_path is not None:
            cover_path = Path(asset.cover_path)

            try:
                with PILImage.open(cover_path) as image:
                    image.verify()

                image_widget.image = cover_path
                image_widget.styles.display = "block"
                placeholder.styles.display = "none"

            except (OSError, ValueError) as error:
                image_widget.styles.display = "none"
                placeholder.styles.display = "block"
                placeholder.update(f"Portada no válida:\n{error}")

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
                placeholder.update("No se encontró una portada.")

        if asset.has_game_file and asset.game_file_path is not None:
            game_path = Path(asset.game_file_path)

            try:
                game_size = game_path.stat().st_size
                game_size_text = self.format_bytes(game_size)
            except OSError:
                game_size_text = "No disponible"

            game_information = (
                f"ENCONTRADO\nRuta: {game_path}\n"
                f"Tamaño: {game_size_text}"
            )

        else:
            game_information = (
                "NO ENCONTRADO\n"
                "No se localizó el archivo físico registrado."
            )

        if asset.has_cover:
            cover_information = f"Ruta: {asset.cover_path}"

        elif asset.ambiguous_cover:
            candidates = "\n".join(asset.cover_candidates[:5])
            cover_information = f"Portadas candidatas:\n{candidates}"

        else:
            cover_information = "Sin portada asociada."

        localized_title = (
            entry.localized_title or "No disponible"
        )

        details.update(
            f"NOMBRE:\n{entry.title}\n\n"
            f"NOMBRE LOCALIZADO:\n{localized_title}\n\n"
            f"ARCHIVO CSV:\n{entry.filename}\n\n"
            f"LÍNEA CSV: {entry.line_number}\n\n"
            f"ESTADO DEL JUEGO:\n{game_information}\n\n"
            f"PORTADA:\n{cover_information}"
        )

    # ---------------------------------------------------------
    # DUPLICADOS
    # ---------------------------------------------------------

    def action_show_duplicates(self) -> None:
        if not self.catalog_loaded:
            self.notify(
                "El catálogo todavía se está analizando.",
                severity="warning",
            )
            return

        if not self.deduplication_result.groups:
            self.notify(
                "No se encontraron registros duplicados.",
                severity="information",
            )
            return

        if self.catalog_analysis is None:
            self.notify(
                "No se encuentra el análisis completo del catálogo.",
                severity="error",
            )
            return

        self.app.push_screen(
            CatalogDuplicatesScreen(
                self.catalog_analysis,
                self.deduplication_result,
            )
        )

    # ---------------------------------------------------------
    # ESTADOS
    # ---------------------------------------------------------

    def show_empty_catalog(self) -> None:
        self.query_one("#game-details", Static).update(
            "El catálogo no contiene registros válidos."
        )

        self.query_one("#cover-placeholder", Static).update(
            "Sin juegos para mostrar."
        )

    def show_error(self, message: str) -> None:
        self.catalog_loaded = False

        self.query_one("#summary", Static).update(
            f"No se pudo analizar el catálogo:\n{message}"
        )

        self.query_one("#status", Static).update(
            "Revisa el archivo CSV, sus permisos y la estructura."
        )

        self.query_one("#game-details", Static).update(
            "No hay información disponible."
        )

    # ---------------------------------------------------------
    # UTILIDADES
    # ---------------------------------------------------------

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

    # ---------------------------------------------------------
    # CONSOLIDACIÓN DEL CATÁLOGO
    # ---------------------------------------------------------

    def action_merge_catalog(self) -> None:
        analysis = self.catalog_analysis

        if not self.catalog_loaded or analysis is None:
            self.notify(
                "El catálogo todavía no está cargado.",
                severity="warning",
            )
            return

        if analysis.invalid_rows:
            self.notify(
                "Merge bloqueado: existen filas inválidas. "
                "No se puede garantizar la preservación de sus datos.",
                severity="error",
                timeout=8,
            )
            return

        try:
            merge_result = CatalogMergeService().execute(
                analysis.entries
            )
        except (ValueError, OSError) as error:
            self.notify(
                f"No se pudo preparar la consolidación: {error}",
                severity="error",
            )
            return

        if merge_result.pending_review_count:
            self.notify(
                f"Se requiere revisar {merge_result.pending_review_count} "
                "grupos antes de consolidar.",
                severity="warning",
                timeout=8,
            )

            self.app.push_screen(
                CatalogReviewScreen(
                    merge_result.pending_review_groups
                ),
                callback=self.handle_catalog_review,
            )
            return

        self.open_merge_confirmation(merge_result)

    def handle_catalog_review(
        self,
        selections: dict[str, CatalogEntry] | None,
    ) -> None:
        if selections is None:
            self.notify(
                "Revisión cancelada. El CSV original no fue modificado.",
                severity="information",
            )
            return

        analysis = self.catalog_analysis

        if analysis is None:
            self.notify(
                "No se encuentra el análisis del catálogo.",
                severity="error",
            )
            return

        try:
            merge_result = CatalogMergeService().execute(
                analysis.entries,
                selections=selections,
            )
        except ValueError as error:
            self.notify(
                f"Las decisiones de revisión no son válidas: {error}",
                severity="error",
                timeout=8,
            )
            return

        if merge_result.pending_review_count:
            self.notify(
                "Todavía existen grupos sin resolver. "
                "No se modificó el CSV.",
                severity="warning",
            )
            return

        self.open_merge_confirmation(merge_result)

    def open_merge_confirmation(
        self,
        merge_result: CatalogMergeResult,
    ) -> None:
        if merge_result.pending_review_count:
            self.notify(
                "No se puede consolidar: existen grupos pendientes.",
                severity="warning",
            )
            return

        if merge_result.removed_rows <= 0:
            self.notify(
                "No hay filas redundantes para consolidar.",
                severity="information",
            )
            return

        self.pending_merge_entries = list(merge_result.entries)

        self.app.push_screen(
            CatalogMergeConfirmScreen(
                original_rows=merge_result.original_rows,
                output_rows=merge_result.output_rows,
                removed_rows=merge_result.removed_rows,
            ),
            callback=self.handle_merge_confirmation,
        )

    def handle_merge_confirmation(
        self,
        confirmed: bool | None,
    ) -> None:
        if not confirmed:
            self.pending_merge_entries.clear()

            self.notify(
                "Merge cancelado. El CSV original no fue modificado.",
                severity="information",
            )
            return

        self.run_worker(
            self.write_merged_catalog,
            thread=True,
            exclusive=True,
        )

    def write_merged_catalog(self) -> None:
        analysis = self.catalog_analysis

        if analysis is None:
            return

        try:
            backup_path = CatalogWriter().write(
                csv_path=analysis.csv_path,
                entries=self.pending_merge_entries,
                encoding=analysis.encoding,
                delimiter=analysis.delimiter,
            )

            self.app.call_from_thread(
                self.show_merge_success,
                str(backup_path),
            )

        except (OSError, ValueError, UnicodeError, csv.Error) as error:
            self.app.call_from_thread(
                self.show_merge_error,
                str(error),
            )

    def show_merge_success(self, backup_path: str) -> None:
        self.pending_merge_entries.clear()

        self.notify(
            f"Catálogo consolidado correctamente.\nBackup: {backup_path}",
            severity="information",
            timeout=10,
        )

        self.run_worker(
            self.inspect_catalog,
            thread=True,
            exclusive=True,
        )

    def show_merge_error(self, message: str) -> None:
        self.notify(
            f"No se pudo consolidar el catálogo: {message}",
            severity="error",
            timeout=10,
        )

    def action_delete_games(self) -> None:
        if not self.catalog_loaded or self.catalog_analysis is None:
            self.notify(
                "El catálogo todavía no está cargado.",
                severity="warning",
            )
            return

        analysis = self.catalog_analysis

        # No reescribir el CSV si existen filas que no fueron
        # interpretadas correctamente por el parser.
        if analysis.invalid_rows:
            self.notify(
                "Eliminación bloqueada: existen filas inválidas "
                "en el catálogo. Corrige el CSV antes de continuar.",
                severity="error",
                timeout=8,
            )
            return

        if not self.assets:
            self.notify(
                "No existen juegos disponibles para seleccionar.",
                severity="information",
            )
            return

        self.app.push_screen(
            CatalogDeleteSelectionScreen(self.assets),
            callback=self.handle_delete_selection,
        )

    def handle_delete_selection(
        self,
        selected_filenames: set[str] | None,
    ) -> None:
        if selected_filenames is None:
            self.notify(
                "Eliminación cancelada.",
                severity="information",
            )
            return

        analysis = self.catalog_analysis

        if analysis is None:
            self.notify(
                "No se encuentra el análisis del catálogo.",
                severity="error",
            )
            return

        try:
            service = DeleteGamesService(CatalogWriter())

            plan = service.prepare(
                csv_path=analysis.csv_path,
                entries=analysis.entries,
                assets=self.assets,
                selected_filenames=selected_filenames,
            )

        except (OSError, ValueError) as error:
            self.notify(
                f"No se pudo preparar la eliminación: {error}",
                severity="error",
                timeout=10,
            )
            return

        if not plan.removed_entries:
            self.notify(
                "No se encontraron registros para eliminar.",
                severity="warning",
            )
            return

        self.pending_deletion_plan = plan

        self.app.push_screen(
            CatalogDeleteConfirmScreen(plan),
            callback=self.handle_delete_confirmation,
        )

    def handle_delete_confirmation(
        self,
        confirmed: bool | None,
    ) -> None:
        if not confirmed:
            self.pending_deletion_plan = None

            self.notify(
                "Eliminación cancelada. No se modificó el catálogo.",
                severity="information",
            )
            return

        if self.pending_deletion_plan is None:
            self.notify(
                "No existe un plan de eliminación pendiente.",
                severity="error",
            )
            return

        self.run_worker(
            self.execute_pending_deletion,
            thread=True,
            exclusive=True,
        )

    def execute_pending_deletion(self) -> None:
        plan = self.pending_deletion_plan
        analysis = self.catalog_analysis

        if plan is None or analysis is None:
            return

        try:
            result = DeleteGamesService(
                CatalogWriter()
            ).execute(
                plan=plan,
                csv_path=analysis.csv_path,
                encoding=analysis.encoding,
                delimiter=analysis.delimiter,
            )

            self.app.call_from_thread(
                self.show_delete_success,
                result,
            )

        except (OSError, ValueError, RuntimeError) as error:
            self.app.call_from_thread(
                self.show_delete_error,
                str(error),
            )

    def show_delete_success(
        self,
        result: GameDeletionResult,
    ) -> None:
        self.pending_deletion_plan = None

        message = (
            "Juegos eliminados correctamente.\n"
            f"Registros retirados del CSV: {result.removed_entries}\n"
            f"Juegos eliminados: {result.deleted_games}\n"
            f"Portadas eliminadas: {result.deleted_covers}\n"
            f"Backup: {result.backup_path}"
        )

        if result.skipped_ambiguous_covers:
            message += (
                "\nPortadas ambiguas conservadas: "
                f"{result.skipped_ambiguous_covers}"
            )

        if result.skipped_shared_covers:
            message += (
                "\nPortadas compartidas conservadas: "
                f"{result.skipped_shared_covers}"
            )

        if result.quarantine_path is not None:
            message += (
                "\nADVERTENCIA: Los archivos quedaron en cuarentena "
                "y no se eliminaron definitivamente.\n"
                f"Revisa: {result.quarantine_path}"
            )

        self.notify(
            message,
            severity=(
                "warning"
                if result.quarantine_path is not None
                else "information"
            ),
            timeout=15,
        )

        # Actualizar catálogo, juegos y portadas después de eliminar.
        self.run_worker(
            self.inspect_catalog,
            thread=True,
            exclusive=True,
        )

    def show_delete_error(self, message: str) -> None:
        self.pending_deletion_plan = None

        self.notify(
            f"No se pudo completar la eliminación: {message}",
            severity="error",
            timeout=15,
        )