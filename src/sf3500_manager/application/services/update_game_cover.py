import re
import shutil
import tempfile
from pathlib import Path
from typing import Protocol

from sf3500_manager.domain.models.game_assets import GameAssets


class CoverConverter(Protocol):
    """Contrato del conversor de portadas."""

    def convert(self, source: Path, destination: Path) -> Path: ...


class UpdateGameCoverService:
    """Actualiza la portada de un juego y devuelve sus nuevos recursos."""

    def __init__(self, converter: CoverConverter) -> None:
        self._converter = converter

    def execute(
        self,
        system_directory: str | Path,
        asset: GameAssets,
        source_image: str | Path,
    ) -> GameAssets:
        root = Path(system_directory)

        if not root.is_dir() or root.is_symlink():
            raise ValueError(f"Directorio del sistema no válido: {root}")

        if asset.ambiguous_cover or len(asset.cover_candidates) > 1:
            raise ValueError(
                "No se puede actualizar la portada: existen varias "
                "portadas asociadas a este juego."
            )

        # Validar la ruta del juego antes de crear cualquier directorio.
        if asset.game_file_path is None:
            raise ValueError("No se encontró el archivo del juego.")

        game_file = Path(asset.game_file_path)

        if not game_file.name or game_file.name in {".", ".."}:
            raise ValueError("La ruta del archivo del juego no es válida.")

        game_filename = game_file.stem

        # Validar el nombre antes de realizar operaciones sobre el disco.
        cover_filename = self._build_cover_filename(game_filename)

        source = Path(source_image)

        if source.is_symlink() or not source.is_file():
            raise ValueError(f"Imagen seleccionada no válida: {source}")

        # Resolver la ubicación esperada sin crear images todavía.
        images_directory = self._find_images_directory(root)

        # Validar la portada actual antes de crear el directorio.
        current_cover_directory = (
            images_directory
            if images_directory is not None and images_directory.exists()
            else root / "images"
        )
        current_cover = self._get_current_cover(asset, current_cover_directory)

        # Crear images únicamente después de validar las entradas.
        if images_directory is None:
            images_directory = self._find_or_create_images_directory(root)

        destination = images_directory / cover_filename

        destination_exists = destination.exists() or destination.is_symlink()

        same_as_current = (
            current_cover is not None
            and current_cover.resolve() == destination.resolve()
        )

        if destination_exists and not same_as_current:
            raise FileExistsError(
                "Ya existe una imagen con el nombre de la nueva portada: "
                f"{destination.name}"
            )

        # Cuando el destino es la portada actual, protegemos el original.
        if same_as_current:
            self._replace_existing_cover(source, destination)
        else:
            try:
                converted_path = self._converter.convert(source, destination)

                self._validate_converted_cover(converted_path, destination)

            except Exception as operation_error:
                self._cleanup_generated_cover(destination, operation_error)
                raise

            if current_cover is not None:
                try:
                    current_cover.unlink()
                except OSError as removal_error:
                    self._rollback_new_cover(destination, removal_error)
                    raise

        return GameAssets(
            entry=asset.entry,
            game_file_path=asset.game_file_path,
            cover_path=str(destination),
            cover_candidates=(str(destination),),
            ambiguous_cover=False,
        )

    @staticmethod
    def _find_images_directory(root: Path) -> Path | None:
        """Localiza images sin crearlo."""

        try:
            for item in root.iterdir():
                if item.name.casefold() == "images":
                    if item.is_symlink() or not item.is_dir():
                        raise ValueError("El directorio images no es válido.")
                    return item

        except OSError as error:
            raise ValueError(
                f"No se pudo inspeccionar el directorio: {root}"
            ) from error

        return None

    @classmethod
    def _find_or_create_images_directory(cls, root: Path) -> Path:
        """Localiza o crea el directorio images."""

        existing = cls._find_images_directory(root)

        if existing is not None:
            return existing

        images_directory = root / "images"
        images_directory.mkdir(parents=True, exist_ok=True)

        if images_directory.is_symlink() or not images_directory.is_dir():
            raise ValueError("El directorio images no es válido.")

        return images_directory

    @staticmethod
    def _cleanup_generated_cover(
        destination: Path,
        operation_error: Exception,
    ) -> None:
        """Limpia el destino creado por una operación fallida."""

        try:
            if destination.is_symlink():
                raise ValueError(
                    "El destino es un enlace simbólico; no se eliminará por seguridad."
                )

            if destination.is_file():
                destination.unlink()

            elif destination.exists():
                raise ValueError("El destino generado no es un archivo regular.")

        except (OSError, ValueError) as cleanup_error:
            raise RuntimeError(
                "La operación de actualización falló y no se pudo "
                "limpiar el archivo generado. "
                f"Error original: {operation_error}. "
                f"Error de limpieza: {cleanup_error}. "
                f"Revisa manualmente: {destination}"
            ) from cleanup_error

    def _replace_existing_cover(
        self,
        source: Path,
        destination: Path,
    ) -> None:
        """Reemplaza una portada existente con posibilidad de restauración."""

        backup = self._create_backup(destination)

        try:
            converted_path = self._converter.convert(source, destination)

            self._validate_converted_cover(converted_path, destination)

        except Exception as conversion_error:
            try:
                backup.replace(destination)

            except OSError as rollback_error:
                raise RuntimeError(
                    "Falló la actualización de la portada y tampoco "
                    "fue posible restaurar la copia de seguridad. "
                    f"Error original: {conversion_error}. "
                    f"Error de restauración: {rollback_error}. "
                    f"Backup disponible en: {backup}"
                ) from rollback_error

            raise

        try:
            backup.unlink()

        except OSError as cleanup_error:
            raise RuntimeError(
                "La portada se actualizó correctamente, pero no se pudo "
                "eliminar su backup temporal. "
                f"Backup disponible en: {backup}. "
                f"Error: {cleanup_error}"
            ) from cleanup_error

    @staticmethod
    def _create_backup(original: Path) -> Path:
        """Crea una copia temporal de la portada original."""

        backup: Path | None = None

        try:
            with tempfile.NamedTemporaryFile(
                prefix=".cover_backup_",
                suffix=".png",
                dir=original.parent,
                delete=False,
            ) as temporary_file:
                backup = Path(temporary_file.name)

            shutil.copy2(original, backup)

            return backup

        except OSError as error:
            if backup is not None:
                backup.unlink(missing_ok=True)

            raise ValueError(
                f"No se pudo crear una copia de seguridad de {original.name}."
            ) from error

    @staticmethod
    def _validate_converted_cover(
        converted_path: Path,
        destination: Path,
    ) -> None:
        """Comprueba que el conversor haya generado el archivo esperado."""

        converted = Path(converted_path)

        if converted.resolve() != destination.resolve():
            raise ValueError("El conversor generó la portada en una ruta inesperada.")

        if converted.is_symlink() or not converted.is_file():
            raise ValueError("El conversor no generó una portada válida.")

    @staticmethod
    def _rollback_new_cover(
        destination: Path,
        removal_error: OSError,
    ) -> None:
        """Elimina la nueva portada si falla la eliminación de la anterior."""

        try:
            if destination.is_symlink():
                raise ValueError(
                    "No se puede eliminar la nueva portada: "
                    "el destino es un enlace simbólico."
                )

            if destination.exists():
                destination.unlink()

        except OSError as rollback_error:
            raise RuntimeError(
                "No se pudo eliminar la portada anterior ni completar "
                "el rollback de la nueva portada. "
                f"Error al eliminar la anterior: {removal_error}. "
                f"Error durante el rollback: {rollback_error}. "
                f"Revisa manualmente: {destination}"
            ) from rollback_error

        except ValueError as rollback_error:
            raise RuntimeError(
                "Falló la eliminación de la portada anterior y no fue "
                "posible completar el rollback de forma segura. "
                f"Error original: {removal_error}. "
                f"Error durante el rollback: {rollback_error}"
            ) from rollback_error

    @staticmethod
    def _build_cover_filename(title: str) -> str:
        """Genera un nombre de archivo seguro a partir del nombre del juego."""

        filename = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", title)
        filename = filename.strip().rstrip(" .")

        if not filename:
            raise ValueError(
                "El nombre del juego no permite generar un nombre de portada."
            )

        reserved_names = {
            "CON",
            "PRN",
            "AUX",
            "NUL",
            *(f"COM{i}" for i in range(1, 10)),
            *(f"LPT{i}" for i in range(1, 10)),
        }

        filename_base = filename.split(".", maxsplit=1)[0]

        if filename_base.upper() in reserved_names:
            filename = f"_{filename}"

        return f"{filename}.png"

    @staticmethod
    def _get_current_cover(
        asset: GameAssets,
        images_directory: Path,
    ) -> Path | None:
        if asset.cover_path is None:
            return None

        cover = Path(asset.cover_path)

        if cover.is_symlink() or not cover.is_file():
            raise ValueError("La portada actual no existe o no es un archivo válido.")

        try:
            cover.resolve().relative_to(images_directory.resolve())
        except ValueError as error:
            raise ValueError(
                "La portada actual está fuera del directorio images."
            ) from error

        return cover
