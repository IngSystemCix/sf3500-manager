
import os
import shutil
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol
from uuid import uuid4

from sf3500_manager.domain.models.catalog_entry import CatalogEntry
from sf3500_manager.domain.models.game_assets import GameAssets


class CatalogWriterProtocol(Protocol):
    def write(
        self,
        csv_path: str | Path,
        entries: Sequence[CatalogEntry],
        encoding: str,
        delimiter: str,
    ) -> Path:
        ...


@dataclass(frozen=True, slots=True)
class GameDeletionPlan:
    selected_filenames: tuple[str, ...]
    removed_entries: tuple[CatalogEntry, ...]
    remaining_entries: tuple[CatalogEntry, ...]
    game_files: tuple[Path, ...]
    cover_files: tuple[Path, ...]
    skipped_ambiguous_covers: int
    skipped_shared_covers: int

    @property
    def selected_games(self) -> int:
        return len(self.selected_filenames)


@dataclass(frozen=True, slots=True)
class GameDeletionResult:
    removed_entries: int
    deleted_games: int
    deleted_covers: int
    skipped_ambiguous_covers: int
    skipped_shared_covers: int
    backup_path: Path
    quarantine_path: Path | None = None


class DeleteGamesService:
    """Elimina juegos y portadas de forma controlada."""

    def __init__(self, writer: CatalogWriterProtocol) -> None:
        self.writer = writer

    def prepare(
        self,
        csv_path: str | Path,
        entries: Sequence[CatalogEntry],
        assets: Sequence[GameAssets],
        selected_filenames: set[str],
    ) -> GameDeletionPlan:
        if not selected_filenames:
            raise ValueError("No se seleccionaron juegos.")

        csv_file = Path(csv_path)

        if csv_file.is_symlink() or not csv_file.is_file():
            raise ValueError("El catálogo no es un archivo válido.")

        root = csv_file.parent.resolve(strict=True)

        selected_keys = {
            self._normalize_filename(filename)
            for filename in selected_filenames
        }

        entries_by_key = {
            self._normalize_filename(entry.filename)
            for entry in entries
        }

        unknown_keys = selected_keys - entries_by_key

        if unknown_keys:
            raise ValueError(
                "Hay juegos seleccionados que ya no pertenecen al catálogo."
            )

        removed_entries = tuple(
            entry
            for entry in entries
            if self._normalize_filename(entry.filename) in selected_keys
        )

        remaining_entries = tuple(
            entry
            for entry in entries
            if self._normalize_filename(entry.filename) not in selected_keys
        )

        selected_assets = [
            asset
            for asset in assets
            if self._normalize_filename(asset.entry.filename) in selected_keys
        ]

        game_files: dict[str, Path] = {}
        cover_files: dict[str, Path] = {}

        # Identificar las portadas que todavía utiliza algún juego
        # que NO ha sido seleccionado.
        unselected_cover_references: set[str] = set()

        for asset in assets:
            if self._normalize_filename(asset.entry.filename) in selected_keys:
                continue

            references = list(asset.cover_candidates)

            if asset.cover_path is not None:
                references.append(asset.cover_path)

            for reference in references:
                unselected_cover_references.add(
                    self._normalize_path(reference)
                )

        skipped_ambiguous = 0
        skipped_shared = 0

        for asset in selected_assets:
            if asset.game_file_path is not None:
                game_path = self._validate_game_path(
                    asset.game_file_path,
                    root,
                )

                game_files[str(game_path)] = game_path

            if asset.ambiguous_cover:
                skipped_ambiguous += 1
                continue

            if asset.cover_path is None:
                continue

            cover_path = self._validate_cover_path(
                asset.cover_path,
                root,
            )

            cover_key = str(cover_path)

            if cover_key in unselected_cover_references:
                skipped_shared += 1
                continue

            cover_files[cover_key] = cover_path

        return GameDeletionPlan(
            selected_filenames=tuple(sorted(selected_keys)),
            removed_entries=removed_entries,
            remaining_entries=remaining_entries,
            game_files=tuple(game_files.values()),
            cover_files=tuple(cover_files.values()),
            skipped_ambiguous_covers=skipped_ambiguous,
            skipped_shared_covers=skipped_shared,
        )

    def execute(
        self,
        plan: GameDeletionPlan,
        csv_path: str | Path,
        encoding: str,
        delimiter: str,
    ) -> GameDeletionResult:
        target = Path(csv_path)

        if target.is_symlink() or not target.is_file():
            raise ValueError("El catálogo ya no es válido.")

        root = target.parent.resolve(strict=True)

        # Volver a validar los archivos justo antes de moverlos.
        for game_path in plan.game_files:
            self._validate_game_path(game_path, root)

        for cover_path in plan.cover_files:
            self._validate_cover_path(cover_path, root)

        quarantine: Path | None = None
        moved_files: list[tuple[Path, Path]] = []

        try:
            files_to_move = [
                (path, "games")
                for path in plan.game_files
            ] + [
                (path, "images")
                for path in plan.cover_files
            ]

            if files_to_move:
                quarantine = root / (
                    f".sf3500-manager-quarantine-{uuid4().hex}"
                )
                quarantine.mkdir(mode=0o700)

                for source, category in files_to_move:
                    destination_directory = quarantine / category
                    destination_directory.mkdir(
                        parents=True,
                        exist_ok=True,
                    )

                    destination = destination_directory / source.name

                    if destination.exists():
                        raise FileExistsError(
                            f"Ya existe un archivo en cuarentena: {destination}"
                        )

                    os.replace(source, destination)
                    moved_files.append((destination, source))

            # Actualizar el CSV después de apartar los archivos físicos.
            backup_path = self.writer.write(
                csv_path=target,
                entries=plan.remaining_entries,
                encoding=encoding,
                delimiter=delimiter,
            )

        except Exception as error:
            restoration_errors: list[str] = []

            for staged_path, original_path in reversed(moved_files):
                try:
                    if staged_path.exists():
                        os.replace(staged_path, original_path)
                except OSError as restore_error:
                    restoration_errors.append(
                        f"{original_path}: {restore_error}"
                    )

            if quarantine is not None and not restoration_errors:
                shutil.rmtree(quarantine, ignore_errors=True)

            if restoration_errors:
                quarantine_info = (
                    f" Cuarentena: {quarantine}"
                    if quarantine is not None
                    else ""
                )

                raise RuntimeError(
                    f"La operación falló: {error}. "
                    "Algunos archivos no pudieron restaurarse: "
                    + "; ".join(restoration_errors)
                    + quarantine_info
                ) from error

            raise

        # El CSV ya fue actualizado. Eliminar definitivamente
        # los archivos que permanecen en cuarentena.
        if quarantine is not None:
            try:
                shutil.rmtree(quarantine)
                quarantine = None
            except OSError:
                # No ocultar el problema: la carpeta queda informada
                # para que el usuario pueda revisar los archivos.
                pass

        return GameDeletionResult(
            removed_entries=len(plan.removed_entries),
            deleted_games=len(plan.game_files),
            deleted_covers=len(plan.cover_files),
            skipped_ambiguous_covers=plan.skipped_ambiguous_covers,
            skipped_shared_covers=plan.skipped_shared_covers,
            backup_path=backup_path,
            quarantine_path=quarantine,
        )

    @staticmethod
    def _normalize_filename(filename: str) -> str:
        return filename.strip().casefold()

    @staticmethod
    def _normalize_path(path: str | Path) -> str:
        return str(Path(path).resolve(strict=False))

    @staticmethod
    def _validate_game_path(path: str | Path, root: Path) -> Path:
        candidate = Path(path)

        if candidate.is_symlink():
            raise ValueError(
                f"No se permite eliminar un enlace simbólico: {candidate}"
            )

        resolved = candidate.resolve(strict=True)

        if resolved.parent != root or not resolved.is_file():
            raise ValueError(
                f"Ruta de juego fuera del directorio permitido: {candidate}"
            )

        return resolved

    @staticmethod
    def _validate_cover_path(path: str | Path, root: Path) -> Path:
        candidate = Path(path)

        if candidate.is_symlink():
            raise ValueError(
                f"No se permite eliminar una portada simbólica: {candidate}"
            )

        resolved = candidate.resolve(strict=True)

        if (
            resolved.parent.parent != root
            or resolved.parent.name.casefold() != "images"
            or not resolved.is_file()
        ):
            raise ValueError(
                f"Ruta de portada fuera del directorio permitido: {candidate}"
            )

        return resolved
