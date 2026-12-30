import re
import shutil
import tempfile
from collections.abc import Callable, Sequence
from pathlib import Path

from sf3500_manager.application.models.game_import import (
    GameImportItem,
    ImportGamesResult,
)
from sf3500_manager.application.ports.catalog_gateway import CatalogGateway
from sf3500_manager.domain.models.catalog_entry import CatalogEntry
from sf3500_manager.domain.models.system_format import SYSTEM_FORMATS
from sf3500_manager.domain.services.game_format_validator import (
    GameFormatValidator,
)

IMAGE_EXTENSIONS = frozenset(
    {
        ".png",
        ".jpg",
        ".jpeg",
        ".webp",
        ".bmp",
    }
)

PROTECTED_DIRECTORIES = frozenset(
    {
        "rootfs",
        "roms",
        "cubegm",
    }
)

ProgressCallback = Callable[[int, int, str], None]

class ImportGamesService:
    """Coordina la importación segura de juegos a un sistema."""

    def __init__(
        self,
        catalog_gateway: CatalogGateway,
        validator: GameFormatValidator | None = None,
    ) -> None:
        self._catalog_gateway = catalog_gateway
        self._validator = validator or GameFormatValidator()

    def execute(
        self,
        csv_path: str | Path,
        items: Sequence[GameImportItem],
        progress_callback: ProgressCallback | None = None,
    ) -> ImportGamesResult:
        """Importa juegos de forma segura e informa el progreso de transferencia."""

        target_csv = Path(csv_path)

        if not items:
            raise ValueError("No se seleccionaron juegos para importar.")

        self._validate_catalog_path(target_csv)

        system_directory = target_csv.parent
        system_code = system_directory.name.upper()

        if system_code not in SYSTEM_FORMATS:
            raise ValueError(f"No se reconoce el sistema de destino: {system_code}")

        # Leer el catálogo original.
        analysis = self._catalog_gateway.read(target_csv)

        if analysis.invalid_rows:
            raise ValueError(
                "No se puede importar porque el catálogo contiene "
                f"filas inválidas: {analysis.invalid_rows}"
            )

        # Validar los datos y los archivos seleccionados.
        normalized_items = self._validate_items(
            system_code,
            items,
        )

        # Detectar colisiones antes de copiar cualquier archivo.
        self._validate_rom_collisions(
            system_directory,
            analysis.entries,
            normalized_items,
        )

        images_directory = self._find_images_directory(system_directory)

        cover_destinations = self._validate_cover_collisions(
            system_directory,
            images_directory,
            normalized_items,
        )

        # Calcular el tamaño total de las transferencias.
        # Cada archivo se copia dos veces: origen -> staging -> destino.
        total_bytes = sum(
            item.source_path.stat().st_size
            + (
                item.cover_path.stat().st_size
                if item.cover_path is not None
                else 0
            )
            for item in normalized_items
        ) * 2

        total_bytes = max(total_bytes, 1)
        completed_bytes = 0

        if progress_callback is not None:
            progress_callback(
                completed_bytes,
                total_bytes,
                "Preparando importación...",
            )

        # Crear staging dentro del sistema de destino.
        staging_directory = Path(
            tempfile.mkdtemp(
                prefix=".sf3500-import-",
                dir=system_directory,
            )
        )

        created_roms: list[Path] = []
        created_covers: list[Path] = []
        created_images_directory = False

        try:
            # Primera etapa: copiar los archivos al staging.
            staged_roms, staged_covers, completed_bytes = self._stage_files(
                staging_directory=staging_directory,
                system_directory=system_directory,
                items=normalized_items,
                cover_destinations=cover_destinations,
                completed_bytes=completed_bytes,
                total_bytes=total_bytes,
                progress_callback=progress_callback,
            )

            # Crear el directorio de portadas si es necesario.
            if staged_covers and images_directory is None:
                images_directory = system_directory / "images"
                images_directory.mkdir()
                created_images_directory = True

            # Segunda etapa: copiar las ROMs al destino definitivo.
            for staged, destination in staged_roms:
                completed_bytes = self._copy_exclusive(
                    source=staged,
                    destination=destination,
                    completed_bytes=completed_bytes,
                    total_bytes=total_bytes,
                    progress_callback=progress_callback,
                    display_name=f"Copiando ROM: {destination.name}",
                )

                created_roms.append(destination)

            # Segunda etapa: copiar las portadas al destino definitivo.
            for staged, destination in staged_covers:
                if images_directory is None:
                    raise RuntimeError(
                        "No se pudo preparar el directorio de imágenes."
                    )

                completed_bytes = self._copy_exclusive(
                    source=staged,
                    destination=destination,
                    completed_bytes=completed_bytes,
                    total_bytes=total_bytes,
                    progress_callback=progress_callback,
                    display_name=f"Copiando portada: {destination.name}",
                )

                created_covers.append(destination)

            # Preparar las nuevas filas del CSV.
            last_line = max(
                (entry.line_number for entry in analysis.entries),
                default=0,
            )

            new_entries = tuple(
                CatalogEntry(
                    filename=item.source_path.name,
                    title=item.title,
                    localized_title=item.localized_title,
                    line_number=last_line + index,
                    file_exists=True,
                )
                for index, item in enumerate(normalized_items, start=1)
            )

            merged_entries = [
                *analysis.entries,
                *new_entries,
            ]

            # Actualizar el catálogo después de copiar los archivos.
            backup_path = self._catalog_gateway.write(
                csv_path=target_csv,
                entries=merged_entries,
                encoding=analysis.encoding,
                delimiter=analysis.delimiter,
            )

            return ImportGamesResult(
                imported_entries=new_entries,
                imported_roms=tuple(created_roms),
                imported_covers=tuple(created_covers),
                backup_path=backup_path,
            )

        except Exception:
            # Rollback compensatorio de los archivos creados.
            for path in reversed(created_covers + created_roms):
                try:
                    path.unlink(missing_ok=True)
                except OSError:
                    pass

            if created_images_directory and images_directory is not None:
                try:
                    images_directory.rmdir()
                except OSError:
                    pass

            raise

        finally:
            # Eliminar staging independientemente del resultado.
            shutil.rmtree(
                staging_directory,
                ignore_errors=True,
            )

    @staticmethod
    def _validate_catalog_path(csv_path: Path) -> None:
        if csv_path.is_symlink():
            raise ValueError("No se permite importar mediante un catálogo simbólico.")

        if not csv_path.is_file():
            raise FileNotFoundError(f"No existe el catálogo: {csv_path}")

        system_directory = csv_path.parent

        if system_directory.is_symlink() or not system_directory.is_dir():
            raise ValueError("El directorio del sistema no es válido.")

        if system_directory.name.casefold() in PROTECTED_DIRECTORIES:
            raise ValueError(f"El directorio {system_directory.name} está protegido.")

    def _validate_items(
        self,
        system_code: str,
        items: Sequence[GameImportItem],
    ) -> tuple[GameImportItem, ...]:
        normalized: list[GameImportItem] = []

        filenames: set[str] = set()

        source_paths = [Path(item.source_path) for item in items]

        validation = self._validator.validate(
            system_code,
            source_paths,
        )

        if validation.invalid_files:
            invalid_names = ", ".join(path.name for path in validation.invalid_files)

            raise ValueError(
                f"Hay archivos incompatibles o no válidos: {invalid_names}"
            )

        for item in items:
            source = Path(item.source_path)

            if source.is_symlink():
                raise ValueError(f"No se permiten enlaces simbólicos: {source.name}")

            title = item.title.strip()
            localized_title = item.localized_title.strip()

            if not title:
                raise ValueError(f"El título de {source.name} es obligatorio.")

            filename_key = source.name.casefold()

            if filename_key in filenames:
                raise ValueError(
                    f"El archivo fue seleccionado más de una vez: {source.name}"
                )

            filenames.add(filename_key)

            cover = Path(item.cover_path) if item.cover_path is not None else None

            if cover is not None:
                self._validate_cover(cover)

            normalized.append(
                GameImportItem(
                    source_path=source,
                    title=title,
                    localized_title=localized_title,
                    cover_path=cover,
                )
            )

        return tuple(normalized)

    @staticmethod
    def _validate_cover(cover: Path) -> None:
        if cover.is_symlink() or not cover.is_file():
            raise ValueError(f"La portada no es un archivo válido: {cover}")

        if cover.suffix.casefold() not in IMAGE_EXTENSIONS:
            raise ValueError(f"Formato de portada no permitido: {cover.suffix}")

    @staticmethod
    def _validate_rom_collisions(
        system_directory: Path,
        entries: Sequence[CatalogEntry],
        items: Sequence[GameImportItem],
    ) -> None:
        existing_names = {entry.filename.casefold() for entry in entries}

        try:
            existing_names.update(
                item.name.casefold()
                for item in system_directory.iterdir()
                if item.is_file()
            )
        except OSError as error:
            raise OSError(
                "No se pudo inspeccionar el directorio del sistema."
            ) from error

        for item in items:
            filename = item.source_path.name

            if filename.casefold() in existing_names:
                raise FileExistsError(f"Ya existe un juego con el nombre {filename}.")

            existing_names.add(filename.casefold())

    @staticmethod
    def _find_images_directory(
        system_directory: Path,
    ) -> Path | None:
        matches = [
            item
            for item in system_directory.iterdir()
            if item.name.casefold() == "images"
        ]

        if len(matches) > 1:
            raise ValueError("Se encontraron varios directorios de imágenes.")

        if not matches:
            return None

        directory = matches[0]

        if directory.is_symlink() or not directory.is_dir():
            raise ValueError("El directorio images no es válido.")

        return directory

    @staticmethod
    def _safe_cover_filename(title: str, extension: str) -> str:
        filename = re.sub(
            r'[<>:"/\\|?*\x00-\x1f]',
            "_",
            title,
        ).strip(" .")

        if not filename:
            raise ValueError("No se pudo generar un nombre válido para la portada.")

        reserved_names = {
            "CON",
            "PRN",
            "AUX",
            "NUL",
            *(f"COM{i}" for i in range(1, 10)),
            *(f"LPT{i}" for i in range(1, 10)),
        }

        if filename.upper() in reserved_names:
            filename = f"_{filename}"

        return f"{filename}{extension}"

    def _validate_cover_collisions(
        self,
        system_directory: Path,
        images_directory: Path | None,
        items: Sequence[GameImportItem],
    ) -> dict[int, Path]:
        destinations: dict[int, Path] = {}

        target_directory = (
            images_directory
            if images_directory is not None
            else system_directory / "images"
        )

        existing_names: set[str] = set()

        if images_directory is not None:
            try:
                existing_names = {
                    item.name.casefold() for item in images_directory.iterdir()
                }
            except OSError as error:
                raise OSError(
                    "No se pudo inspeccionar el directorio de imágenes."
                ) from error

        for index, item in enumerate(items):
            if item.cover_path is None:
                continue

            filename = self._safe_cover_filename(
                item.title,
                item.cover_path.suffix.lower(),
            )

            if filename.casefold() in existing_names:
                raise FileExistsError(
                    f"Ya existe una portada con el nombre {filename}."
                )

            existing_names.add(filename.casefold())
            destinations[index] = target_directory / filename

        return destinations

    @staticmethod
    def _stage_files(
        staging_directory: Path,
        system_directory: Path,
        items: Sequence[GameImportItem],
        cover_destinations: dict[int, Path],
        completed_bytes: int,
        total_bytes: int,
        progress_callback: ProgressCallback | None,
    ) -> tuple[
        list[tuple[Path, Path]],
        list[tuple[Path, Path]],
        int,
    ]:
        """Copia los archivos al staging informando el progreso real."""

        staged_roms: list[tuple[Path, Path]] = []
        staged_covers: list[tuple[Path, Path]] = []

        for index, item in enumerate(items):
            staged_rom = staging_directory / f"rom_{index}"

            completed_bytes = ImportGamesService._copy_with_progress(
                source=item.source_path,
                destination=staged_rom,
                completed_bytes=completed_bytes,
                total_bytes=total_bytes,
                progress_callback=progress_callback,
                display_name=f"Preparando ROM: {item.source_path.name}",
            )

            staged_roms.append(
                (
                    staged_rom,
                    system_directory / item.source_path.name,
                )
            )

            if item.cover_path is not None:
                staged_cover = staging_directory / f"cover_{index}"

                completed_bytes = ImportGamesService._copy_with_progress(
                    source=item.cover_path,
                    destination=staged_cover,
                    completed_bytes=completed_bytes,
                    total_bytes=total_bytes,
                    progress_callback=progress_callback,
                    display_name=f"Preparando portada: {item.cover_path.name}",
                )

                staged_covers.append(
                    (
                        staged_cover,
                        cover_destinations[index],
                    )
                )

        return staged_roms, staged_covers, completed_bytes

    @staticmethod
    def _copy_exclusive(
        source: Path,
        destination: Path,
        completed_bytes: int,
        total_bytes: int,
        progress_callback: ProgressCallback | None,
        display_name: str,
    ) -> int:
        """Copia sin sobrescribir archivos existentes."""

        destination.parent.mkdir(parents=True, exist_ok=True)

        return ImportGamesService._copy_with_progress(
            source=source,
            destination=destination,
            completed_bytes=completed_bytes,
            total_bytes=total_bytes,
            progress_callback=progress_callback,
            display_name=display_name,
        )

    @staticmethod
    def _copy_with_progress(
        source: Path,
        destination: Path,
        completed_bytes: int,
        total_bytes: int,
        progress_callback: ProgressCallback | None,
        display_name: str,
    ) -> int:
        """Copia por bloques y comunica los bytes realmente escritos."""

        chunk_size = 1024 * 1024
        report_interval = 4 * 1024 * 1024
        last_reported = completed_bytes

        try:
            with (
                source.open("rb") as source_file,
                destination.open("xb") as destination_file,
            ):
                while chunk := source_file.read(chunk_size):
                    destination_file.write(chunk)
                    completed_bytes += len(chunk)

                    if (
                        progress_callback is not None
                        and completed_bytes - last_reported >= report_interval
                    ):
                        progress_callback(
                            completed_bytes,
                            total_bytes,
                            display_name,
                        )
                        last_reported = completed_bytes

            shutil.copystat(source, destination)

            # Notificar también al terminar archivos pequeños
            # y completar el último bloque de archivos grandes.
            if progress_callback is not None:
                progress_callback(
                    completed_bytes,
                    total_bytes,
                    display_name,
                )

            return completed_bytes

        except Exception:
            # Eliminar únicamente el archivo creado por esta operación.
            destination.unlink(missing_ok=True)
            raise
