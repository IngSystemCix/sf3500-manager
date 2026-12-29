
import csv
import os
import shutil
import tempfile
from collections.abc import Sequence
from datetime import datetime
from pathlib import Path

from sf3500_manager.domain.models.catalog_entry import CatalogEntry


class CatalogWriter:
    """Escribe un catálogo consolidado conservando backup del original."""

    def write(
        self,
        csv_path: str | Path,
        entries: Sequence[CatalogEntry],
        encoding: str,
        delimiter: str,
    ) -> Path:
        target = Path(csv_path)

        if not target.is_file():
            raise FileNotFoundError(
                f"No existe el catálogo: {target}"
            )

        if target.is_symlink():
            raise ValueError(
                "No se permite sobrescribir un catálogo simbólico."
            )

        if len(delimiter) != 1:
            raise ValueError(
                "El delimitador debe ser un único carácter."
            )

        records = [
            [
                entry.filename,
                entry.title,
                entry.localized_title,
            ]
            for entry in entries
        ]

        if any(
            len(record) != 3
            or any(not isinstance(value, str) for value in record)
            for record in records
        ):
            raise ValueError(
                "Todos los registros deben contener 3 campos de texto."
            )

        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

        backup = target.with_name(
            f"{target.stem}.backup_{timestamp}{target.suffix}"
        )

        if backup.exists():
            raise FileExistsError(
                f"El backup ya existe: {backup}"
            )

        temp_path: Path | None = None

        try:
            # 1. Crear CSV temporal en el mismo directorio.
            with tempfile.NamedTemporaryFile(
                mode="w",
                encoding=encoding,
                newline="",
                dir=target.parent,
                prefix=f".{target.name}.",
                suffix=".tmp",
                delete=False,
            ) as temp_file:
                temp_path = Path(temp_file.name)

                writer = csv.writer(
                    temp_file,
                    delimiter=delimiter,
                    lineterminator="\n",
                )

                writer.writerows(records)

                temp_file.flush()
                os.fsync(temp_file.fileno())

            # 2. Verificar que el CSV temporal conserva los registros.
            with temp_path.open(
                mode="r",
                encoding=encoding,
                newline="",
            ) as temp_file:
                reader = csv.reader(
                    temp_file,
                    delimiter=delimiter,
                    strict=True,
                )

                written_records = list(reader)

            if written_records != records:
                raise ValueError(
                    "La validación del CSV temporal no coincide "
                    "con los registros esperados."
                )

            # 3. Crear backup del catálogo original.
            shutil.copy2(target, backup)

            # 4. Reemplazar el catálogo original.
            os.replace(temp_path, target)
            temp_path = None

            return backup

        finally:
            # 5. Limpiar el temporal si ocurrió algún error.
            if temp_path is not None:
                temp_path.unlink(missing_ok=True)
