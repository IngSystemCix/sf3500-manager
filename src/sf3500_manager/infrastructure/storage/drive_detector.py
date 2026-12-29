import os
from ctypes import create_unicode_buffer
from dataclasses import dataclass
from pathlib import Path
from typing import Final

import psutil

SF3500_DIRECTORY: Final[set[str]] = {
    "ebook",
    "fc",
    "rootfs",
    "cubegm",
    "gb",
    "gba",
    "gbc",
    "gg",
    "mame",
    "md",
    "movie",
    "music",
    "ngpc",
    "pce",
    "photo",
    "ps",
    "roms",
    "sfc",
    "sms",
    "wsc",
    "atari",
    "bgm",
}

DRIVE_REMOVABLE = 2  # Esto indica que la unidad es extraíble (como una memoria USB o un disco duro externo).


@dataclass(
    frozen=True, slots=True
)  # Esto hace que la clase sea inmutable y más eficiente en memoria.
class DriveInfo:
    mountpoint: str
    label: str
    filesystem: str
    total_size: int
    used_size: int
    free_size: int
    removable: bool
    sf3500_matches: tuple[
        str, ...
    ]  # Esto es una tupla de cadenas que contiene los nombres de las carpetas que coinciden con SF3500_DIRECTORY.

    def is_sf3500(self) -> bool:
        return (
            len(self.sf3500_matches) > 2
        )  # Esto indica que si hay más de dos coincidencias con las carpetas esperadas, se considera que la unidad es un SF3500.


def get_drive_type(path: str) -> int:
    from ctypes import (
        windll,  # Esto importa la biblioteca de Windows para llamar a funciones de la API de Windows.
    )

    if os.name != "nt":
        return 0  # Solo se implementa para Windows, por lo que si no es Windows, devuelve 0.

    return windll.kernel32.GetDriveTypeW(
        path
    )  # Esto llama a la función GetDriveTypeW de la API de Windows para obtener el tipo de unidad (por ejemplo, extraíble, fija, etc.) para la ruta dada.


def get_volumen_label(path: str) -> str:
    from ctypes import (
        windll,  # Esto importa la biblioteca de Windows para llamar a funciones de la API de Windows.
    )

    if os.name != "nt":
        return (
            Path(path).name or path
        )  # Solo se implementa para Windows, por lo que si no es Windows, devuelve el nombre del directorio o la ruta.

    label = create_unicode_buffer(
        261
    )  # Crea un búfer de caracteres Unicode para almacenar la etiqueta del volumen.
    filesystem = create_unicode_buffer(
        261
    )  # Crea un búfer de caracteres Unicode para almacenar el sistema de archivos.

    success = windll.kernel32.GetVolumeInformationW(
        path,
        label,
        len(label),
        None,
        None,
        None,
        filesystem,
        len(filesystem),
    )  # Esto llama a la función GetVolumeInformationW de la API de Windows para obtener información sobre el volumen, incluyendo la etiqueta y el sistema de archivos.

    return (
        label.value if success else "Sin etiqueta"
    )  # Si la llamada fue exitosa, devuelve la etiqueta del volumen; de lo contrario, devuelve "Sin etiqueta".


def detect_sf3500_directories(path: str) -> tuple[str, ...]:
    try:
        directories = {
            item.name.lower() for item in Path(path).iterdir() if item.is_dir()
        }
    except (PermissionError, OSError):
        return ()  # Si hay un error de permisos o de sistema de archivos, devuelve una tupla vacía.

    return tuple(
        sorted(directories & SF3500_DIRECTORY)
    )  # Devuelve una tupla de nombres de directorios que coinciden con SF3500_DIRECTORY, ordenados alfabéticamente.


def detect_drives() -> list[DriveInfo]:
    detected: list[DriveInfo] = []

    for partition in psutil.disk_partitions(
        all=False
    ):  # Itera sobre todas las particiones de disco detectadas por psutil.
        mountpoint = partition.mountpoint

        try:
            usage = psutil.disk_usage(
                mountpoint
            )  # Obtiene el uso del disco para la partición actual.
        except (PermissionError, OSError):
            continue  # Si hay un error de permisos o de sistema de archivos, continúa con la siguiente partición.

        drive_type = get_drive_type(
            mountpoint
        )  # Obtiene el tipo de unidad (extraíble, fija, etc.) para la partición actual.
        removable = (
            drive_type == DRIVE_REMOVABLE
        )  # Determina si la unidad es extraíble comparando el tipo de unidad con DRIVE_REMOVABLE.

        matches = detect_sf3500_directories(
            mountpoint
        )  # Detecta las carpetas que coinciden con SF3500_DIRECTORY en la partición actual.

        if not removable and len(matches) <= 2:
            continue  # Si la unidad no es extraíble y tiene menos de o igual a dos coincidencias, continúa con la siguiente partición.

        detected.append(
            DriveInfo(
                mountpoint=mountpoint,
                label=get_volumen_label(mountpoint),
                filesystem=partition.fstype or "Desconocido",
                total_size=usage.total,
                used_size=usage.used,
                free_size=usage.free,
                removable=removable,
                sf3500_matches=matches,
            )
        )

    return sorted(
        detected,
        key=lambda drive: (
            not drive.is_sf3500(),  # Esto asegura que las unidades que son SF3500 se ordenen antes que las que no lo son.
            drive.mountpoint,  # Esto asegura que las unidades se ordenen alfabéticamente por su punto de montaje dentro de cada grupo (SF3500 y no SF3500).
        ),
    )


def format_bytes(value: int) -> str:
    units = ("B", "KB", "MB", "GB", "TB")
    size = float(value)

    for unit in units:
        if size < 1024:
            return f"{size:.2f} {unit}"
        size /= 1024

    return f"{size:.2f} PB"  # Si el tamaño es mayor que 1 TB, devuelve el tamaño en PB (petabytes).
