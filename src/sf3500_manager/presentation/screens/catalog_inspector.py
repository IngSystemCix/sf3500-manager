import csv
import shutil
from pathlib import Path
from typing import ClassVar

from PIL import Image as PILImage
from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, Vertical
from textual.screen import Screen
from textual.widgets import (
    DataTable,
    Footer,
    Header,
    ProgressBar,
    Static,
)
from textual_image.widget import Image as TerminalImage

from sf3500_manager.application.models.game_import import (
    GameImportItem,
    ImportGamesResult,
)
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
from sf3500_manager.application.services.import_games import (
    ImportGamesService,
)
from sf3500_manager.application.services.update_game_cover import (
    UpdateGameCoverService,
)
from sf3500_manager.domain.models.catalog_duplicate import (
    CatalogDeduplicationResult,
)
from sf3500_manager.domain.models.catalog_entry import CatalogAnalysis, CatalogEntry
from sf3500_manager.domain.models.catalog_merge import CatalogMergeResult
from sf3500_manager.domain.models.game_assets import GameAssets
from sf3500_manager.infrastructure.csv.catalog_gateway import (
    CsvCatalogGateway,
)
from sf3500_manager.infrastructure.csv.catalog_parser import CatalogParser
from sf3500_manager.infrastructure.csv.catalog_writer import CatalogWriter
from sf3500_manager.infrastructure.images.png_converter import (
    PngCoverConverter,
)
from sf3500_manager.presentation.screens.catalog_delete_confirm import (
    CatalogDeleteConfirmScreen,
)
from sf3500_manager.presentation.screens.catalog_delete_selection import (
    CatalogDeleteSelectionScreen,
)
from sf3500_manager.presentation.screens.catalog_duplicates import (
    CatalogDuplicatesScreen,
)
from sf3500_manager.presentation.screens.catalog_import import CatalogImportScreen
from sf3500_manager.presentation.screens.catalog_merge_confirm import (
    CatalogMergeConfirmScreen,
)
from sf3500_manager.presentation.screens.catalog_rename_title import (
    CatalogRenameTitleScreen,
)
from sf3500_manager.presentation.screens.catalog_review import CatalogReviewScreen
from sf3500_manager.presentation.screens.image_picker import (
    ImagePickerScreen,
)


class CatalogInspectorScreen(Screen):
    BINDINGS: ClassVar[list[Binding | tuple[str, str] | tuple[str, str, str]]] = [
        Binding("escape", "go_back", "Volver"),
        Binding("q", "quit", "Salir"),
        Binding("r", "refresh_catalog", "Actualizar", show=True, priority=True),
        Binding("d", "show_duplicates", "Duplicados"),
        Binding("m", "merge_catalog", "Consolidar"),
        Binding("x", "delete_games", "Eliminar juegos"),
        Binding("n", "rename_game_title", "Renombrar título"),
        Binding("a", "update_game_cover", "Cambiar portada"),
        Binding(
            "i",
            "import_games",
            "Importar juegos",
            show=True,
            priority=True,
        ),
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

    /* Panel de transferencia */
    #import-progress {
        height: auto;
        min-height: 6;
        border: round #62d6ff;
        padding: 1;
        margin-bottom: 1;
    }

    #import-progress-title {
        height: 1;
        color: #62d6ff;
        text-style: bold;
    }

    #import-status {
        height: 2;
        color: #cbd5e1;
    }

    #import-progress-bar {
        width: 1fr;
        margin-top: 1;
    }

    /* Catálogo */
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

    /* Portadas */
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

    /* Información del juego */
    #game-details {
        height: 1fr;
        padding: 1 0;
        color: #cbd5e1;
        overflow-y: auto;
    }

    /* Barra inferior */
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

        self.is_importing = False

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

            # Panel de transferencia
            with Vertical(id="import-progress"):
                yield Static(
                    "TRANSFERENCIA DE JUEGOS",
                    id="import-progress-title",
                )

                yield Static(
                    "Preparando transferencia...",
                    id="import-status",
                    markup=False,
                )

                yield ProgressBar(
                    total=100,
                    show_percentage=True,
                    show_eta=False,
                    id="import-progress-bar",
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
                "↑ ↓ Navegar | A Cambiar portada | N Renombrar título | "
                "D Duplicados | M Consolidar | I Importar | "
                "X Eliminar juegos | ESC Volver",
                id="status",
            )

        yield Footer()

    def on_mount(self) -> None:
        self.query_one("#cover-preview", TerminalImage).styles.display = "none"

        self.query_one("#import-progress").display = False

        self.query_one("#import-progress-bar", ProgressBar).update(
            total=100,
            progress=0,
        )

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

            deduplication = CatalogDeduplicationService().execute(result.entries)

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
            ("ARCHIVO CSV", "filename"),
            ("NOMBRE", "title"),
            ("JUEGO", "game"),
            ("PORTADA", "cover"),
        )

        for index, asset in enumerate(assets):
            if asset.ambiguous_cover:
                cover_status = "Ambigua"
            elif asset.has_cover:
                cover_status = "Encontrada"
            else:
                cover_status = "No encontrada"

            game_status = "Encontrado" if asset.has_game_file else "No encontrado"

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
            issues.append(f"Duplicados: {', '.join(result.duplicate_filenames[:5])}")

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

        status = " | ".join(issues) if issues else "Catálogo sin anomalías detectadas."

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
                    "Se encontraron varias portadas.\nLa asociación requiere revisión."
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
                f"ENCONTRADO\nRuta: {game_path}\nTamaño: {game_size_text}"
            )

        else:
            game_information = (
                "NO ENCONTRADO\nNo se localizó el archivo físico registrado."
            )

        if asset.has_cover:
            cover_information = f"Ruta: {asset.cover_path}"

        elif asset.ambiguous_cover:
            candidates = "\n".join(asset.cover_candidates[:5])
            cover_information = f"Portadas candidatas:\n{candidates}"

        else:
            cover_information = "Sin portada asociada."

        localized_title = entry.localized_title or "No disponible"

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

        self.query_one("#cover-placeholder", Static).update("Sin juegos para mostrar.")

    def show_error(self, message: str) -> None:
        self.catalog_loaded = False

        self.query_one("#summary", Static).update(
            f"No se pudo analizar el catálogo:\n{message}"
        )

        self.query_one("#status", Static).update(
            "Revisa el archivo CSV, sus permisos y la estructura."
        )

        self.query_one("#game-details", Static).update("No hay información disponible.")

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

    def action_refresh_catalog(self) -> None:
        """Actualiza el análisis del catálogo manualmente."""

        if self.is_importing:
            self.notify(
                "Espera a que termine la importación.",
                severity="warning",
            )
            return

        self.catalog_loaded = False

        self.query_one("#summary", Static).update(
            "Actualizando catálogo y asociando archivos..."
        )

        self.query_one("#status", Static).update(
            "Analizando registros y buscando archivos..."
        )

        self.notify(
            "Actualizando catálogo...",
            severity="information",
        )

        self.run_worker(
            self.inspect_catalog,
            name="refresh-catalog",
            group="catalog-refresh",
            exclusive=True,
            thread=True,
        )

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
            merge_result = CatalogMergeService().execute(analysis.entries)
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
                CatalogReviewScreen(merge_result.pending_review_groups),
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
                "Todavía existen grupos sin resolver. No se modificó el CSV.",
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
            result = DeleteGamesService(CatalogWriter()).execute(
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
                f"\nPortadas ambiguas conservadas: {result.skipped_ambiguous_covers}"
            )

        if result.skipped_shared_covers:
            message += (
                f"\nPortadas compartidas conservadas: {result.skipped_shared_covers}"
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
                "warning" if result.quarantine_path is not None else "information"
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

    # ---------------------------------------------------------
    # IMPORTACIÓN DE JUEGOS
    # ---------------------------------------------------------

    def action_import_games(self) -> None:
        self.notify(
            "Tecla I detectada correctamente.",
            severity="information",
        )

        if not self.catalog_loaded or self.catalog_analysis is None:
            self.notify(
                "El catálogo todavía no está cargado.",
                severity="warning",
            )
            return

        if self.catalog_analysis.invalid_rows:
            self.notify(
                "Importación bloqueada: existen filas inválidas.",
                severity="error",
            )
            return

        self.app.push_screen(
            CatalogImportScreen(),
            callback=self.handle_import_selection,
        )

    def handle_import_selection(
        self,
        items: tuple[object, ...] | None,
    ) -> None:
        """Recibe los juegos seleccionados para importar."""

        if items is None:
            self.notify(
                "Importación cancelada.",
                severity="information",
            )
            return

        if not items:
            self.notify(
                "No se seleccionaron juegos.",
                severity="warning",
            )
            return

        if self.is_importing:
            self.notify(
                "Ya existe una importación en curso.",
                severity="warning",
            )
            return

        if not all(isinstance(item, GameImportItem) for item in items):
            self.notify(
                "La selección contiene elementos no válidos.",
                severity="error",
            )
            return

        import_items = tuple(item for item in items if isinstance(item, GameImportItem))

        self.is_importing = True

        try:
            # Reiniciar y mostrar el indicador de transferencia.
            progress_bar = self.query_one(
                "#import-progress-bar",
                ProgressBar,
            )
            progress_bar.update(total=100, progress=0)

            self.query_one("#import-progress").display = True

            self.query_one(
                "#import-status",
                Static,
            ).update(
                f"Preparando transferencia de {len(import_items)} juego(s)...\n"
                "No desconectes la tarjeta SD."
            )

            self.notify(
                "Iniciando importación de juegos...",
                severity="information",
            )

            self.run_worker(
                lambda: self._execute_import(import_items),
                name="import-games",
                group="catalog-import",
                exclusive=True,
                thread=True,
            )

        except (RuntimeError, LookupError) as error:
            self.is_importing = False

            self.query_one("#import-progress").display = False

            self.notify(
                f"No se pudo iniciar la importación: {error}",
                severity="error",
            )

    def _execute_import(
        self,
        items: tuple[GameImportItem, ...],
    ) -> None:
        """Ejecuta la importación en un hilo secundario."""

        try:
            service = ImportGamesService(
                catalog_gateway=CsvCatalogGateway(),
            )

            result = service.execute(
                csv_path=self.csv_path,
                items=items,
                progress_callback=lambda completed, total, filename: (
                    self.app.call_from_thread(
                        self._update_import_progress,
                        completed,
                        total,
                        filename,
                    )
                ),
            )

            self.app.call_from_thread(
                self._show_import_success,
                result,
            )

        except (
            OSError,
            ValueError,
            RuntimeError,
            csv.Error,
            shutil.Error,
        ) as error:
            self.app.call_from_thread(
                self._show_import_error,
                str(error),
            )

    def _update_import_progress(
        self,
        completed: int,
        total: int,
        filename: str,
    ) -> None:
        """Actualiza la barra con el progreso real de transferencia."""

        total = max(total, 1)
        completed = min(completed, total)

        progress_bar = self.query_one(
            "#import-progress-bar",
            ProgressBar,
        )

        progress_bar.update(
            total=total,
            progress=completed,
        )

        percentage = (completed / total) * 100

        self.query_one("#import-status", Static).update(
            f"{filename}\n"
            f"{self.format_bytes(completed)} / "
            f"{self.format_bytes(total)} ({percentage:.1f} %)"
        )

    def _show_import_success(
        self,
        result: ImportGamesResult,
    ) -> None:
        """Muestra el resultado de una importación exitosa."""

        self.is_importing = False

        progress_panel = self.query_one("#import-progress")
        progress_panel.display = False

        self.query_one(
            "#import-progress-bar",
            ProgressBar,
        ).update(total=100, progress=0)

        self.notify(
            (
                "Importación completada correctamente.\n"
                f"Juegos importados: {len(result.imported_entries)}\n"
                f"ROMs copiadas: {len(result.imported_roms)}\n"
                f"Portadas copiadas: {len(result.imported_covers)}\n"
                f"Respaldo del catálogo: {result.backup_path.name}"
            ),
            severity="information",
            timeout=10,
        )

        self.run_worker(
            self.inspect_catalog,
            name="refresh-catalog-after-import",
            group="catalog-refresh",
            exclusive=True,
            thread=True,
        )

    def _show_import_error(self, message: str) -> None:
        """Muestra los errores producidos durante la importación."""

        self.is_importing = False

        progress_panel = self.query_one("#import-progress")
        progress_panel.display = False

        self.query_one(
            "#import-progress-bar",
            ProgressBar,
        ).update(total=100, progress=0)

        self.notify(
            f"No se pudo importar los juegos: {message}",
            severity="error",
            timeout=12,
        )

    # ---------------------------------------------------------
    # RENOMBRAR TÍTULO
    # ---------------------------------------------------------

    def action_rename_game_title(self) -> None:
        """Abre el diálogo para renombrar el juego seleccionado."""

        if self.is_importing:
            self.notify(
                "Espera a que termine la importación.",
                severity="warning",
            )
            return

        if not self.catalog_loaded or self.catalog_analysis is None:
            self.notify(
                "El catálogo todavía no está cargado.",
                severity="warning",
            )
            return

        analysis = self.catalog_analysis

        if analysis.invalid_rows:
            self.notify(
                "Renombrado bloqueado: existen filas inválidas "
                "en el catálogo. Corrige el CSV antes de continuar.",
                severity="error",
                timeout=8,
            )
            return

        table = self.query_one("#catalog-table", DataTable)

        if table.row_count == 0:
            self.notify(
                "No hay juegos disponibles para renombrar.",
                severity="information",
            )
            return

        entry_index = table.cursor_row

        if not 0 <= entry_index < len(analysis.entries):
            self.notify(
                "Selecciona un juego válido.",
                severity="warning",
            )
            return

        selected_entry = analysis.entries[entry_index]

        self.app.push_screen(
            CatalogRenameTitleScreen(selected_entry.title),
            callback=lambda new_title: self.handle_rename_title(
                entry_index,
                new_title,
            ),
        )

    def handle_rename_title(
        self,
        entry_index: int,
        new_title: str | None,
    ) -> None:
        """Recibe el título nuevo y ejecuta el guardado."""

        if new_title is None:
            self.notify(
                "Renombrado cancelado. No se modificó el catálogo.",
                severity="information",
            )
            return

        if self.is_importing:
            self.notify(
                "No se puede renombrar durante una importación.",
                severity="warning",
            )
            return

        if self.catalog_analysis is None:
            self.notify(
                "No se encuentra el análisis del catálogo.",
                severity="error",
            )
            return

        self.run_worker(
            lambda: self._execute_rename_title(
                entry_index,
                new_title,
            ),
            name="rename-game-title",
            group="catalog-rename",
            exclusive=True,
            thread=True,
        )

    def _execute_rename_title(
        self,
        entry_index: int,
        new_title: str,
    ) -> None:
        """Guarda el título actualizado en un hilo secundario."""

        analysis = self.catalog_analysis

        if analysis is None:
            self.app.call_from_thread(
                self._show_rename_title_error,
                "No se encuentra el análisis del catálogo.",
            )
            return

        try:
            from sf3500_manager.application.services.rename_game_title import (
                RenameGameTitleService,
            )

            backup_path = RenameGameTitleService(
                CatalogWriter(),
            ).execute(
                csv_path=Path(analysis.csv_path),
                entries=analysis.entries,
                entry_index=entry_index,
                new_title=new_title,
                encoding=analysis.encoding,
                delimiter=analysis.delimiter,
            )

            self.app.call_from_thread(
                self._show_rename_title_success,
                new_title,
                backup_path,
            )

        except (OSError, ValueError, RuntimeError, csv.Error) as error:
            self.app.call_from_thread(
                self._show_rename_title_error,
                str(error),
            )

    def _show_rename_title_success(
        self,
        new_title: str,
        backup_path: Path,
    ) -> None:
        """Muestra el resultado y actualiza el catálogo."""

        self.notify(
            (
                "Título actualizado correctamente.\n"
                f"Nuevo título: {new_title}\n"
                f"Backup: {backup_path.name}"
            ),
            severity="information",
            timeout=10,
        )

        self.run_worker(
            self.inspect_catalog,
            name="refresh-catalog-after-rename",
            group="catalog-refresh",
            exclusive=True,
            thread=True,
        )

    def _show_rename_title_error(self, message: str) -> None:
        """Muestra un error de renombrado."""

        self.notify(
            f"No se pudo renombrar el título: {message}",
            severity="error",
            timeout=10,
        )

    def action_update_game_cover(self) -> None:
        """Abre el selector para agregar o cambiar una portada."""

        if self.is_importing:
            self.notify(
                "Espera a que termine la importación.",
                severity="warning",
            )
            return

        if not self.catalog_loaded or not self.assets:
            self.notify(
                "El catálogo todavía no está disponible.",
                severity="warning",
            )
            return

        table = self.query_one("#catalog-table", DataTable)
        index = table.cursor_row

        if not 0 <= index < len(self.assets):
            self.notify(
                "Selecciona un juego válido.",
                severity="warning",
            )
            return

        selected_asset = self.assets[index]

        if selected_asset.ambiguous_cover:
            self.notify(
                "Este juego tiene varias portadas candidatas. "
                "Resuelve la ambigüedad antes de reemplazar una portada.",
                severity="warning",
                timeout=8,
            )
            return

        self.app.push_screen(
            ImagePickerScreen(initial_directory=Path.home()),
            callback=lambda selected_image: self.handle_cover_selection(
                index,
                selected_image,
            ),
        )

    def handle_cover_selection(
        self,
        asset_index: int,
        selected_image: Path | None,
    ) -> None:
        """Recibe la imagen seleccionada y ejecuta la actualización."""

        if selected_image is None:
            self.notify(
                "Cambio de portada cancelado.",
                severity="information",
            )
            return

        if self.is_importing:
            self.notify(
                "No se puede cambiar una portada durante la importación.",
                severity="warning",
            )
            return

        if not 0 <= asset_index < len(self.assets):
            self.notify(
                "La selección del juego ya no es válida.",
                severity="error",
            )
            return

        selected_asset = self.assets[asset_index]

        self.run_worker(
            lambda: self._execute_cover_update(
                asset_index,
                selected_asset,
                selected_image,
            ),
            name="update-game-cover",
            group="cover-update",
            exclusive=True,
            thread=True,
        )

    def _execute_cover_update(
        self,
        asset_index: int,
        asset: GameAssets,
        selected_image: Path,
    ) -> None:
        """Actualiza la portada en un hilo secundario."""

        try:
            service = UpdateGameCoverService(
                converter=PngCoverConverter(),
            )

            updated_asset = service.execute(
                system_directory=self.csv_path.parent,
                asset=asset,
                source_image=selected_image,
            )

            self.app.call_from_thread(
                self._show_cover_update_success,
                asset_index,
                updated_asset,
            )

        except (OSError, ValueError, RuntimeError) as error:
            self.app.call_from_thread(
                self._show_cover_update_error,
                str(error),
            )

    def _show_cover_update_success(
        self,
        asset_index: int,
        updated_asset: GameAssets,
    ) -> None:
        """Actualiza la interfaz después de guardar la portada."""

        if not 0 <= asset_index < len(self.assets):
            return

        self.assets[asset_index] = updated_asset

        table = self.query_one("#catalog-table", DataTable)

        table.update_cell(
            str(asset_index),
            "cover",
            "Encontrada",
        )

        self.show_game_details(updated_asset)

        self.notify(
            f"Portada actualizada correctamente: "
            f"{Path(updated_asset.cover_path or '').name}",
            severity="information",
            timeout=8,
        )

    def _show_cover_update_error(self, message: str) -> None:
        """Muestra errores durante la actualización de la portada."""

        self.notify(
            f"No se pudo actualizar la portada: {message}",
            severity="error",
            timeout=10,
        )
