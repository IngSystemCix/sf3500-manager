from collections import Counter
from pathlib import Path

from sf3500_manager.domain.models.sd_analysis import SDAnalysis
from sf3500_manager.domain.models.system_info import SystemInfo


# Directorios observados en la estructura de la SF3500.
# La clasificación es provisional hasta verificar su contenido.
KNOWN_DIRECTORIES = {
    "ebook": "Ebook",
    "fc": "FC",
    "gb": "Game Boy",
    "gba": "Game Boy Advance",
    "gbc": "Game Boy Color",
    "gg": "Game Gear",
    "mame": "MAME",
    "md": "Mega Drive",
    "movie": "Movies",
    "music": "Music",
    "ngpc": "Neo Geo Pocket Color",
    "pce": "PC Engine",
    "photo": "Photos",
    "ps": "PlayStation",
    "sfc": "Super Nintendo",
    "sms": "Sega Master System",
    "wsc": "WonderSwan Color",
    "atari": "Atari",
    "bgm": "Background Music",
}

PENDING_DIRECTORIES = {"roms", "cubegm"}
PROTECTED_DIRECTORIES = {"rootfs"}

IMAGE_EXTENSIONS = {
    ".png", ".jpg", ".jpeg", ".bmp", ".gif", ".webp"
}


class SDScanner:

    def scan(self, root_path: str | Path) -> SDAnalysis:
        root = Path(root_path)

        if not root.exists() or not root.is_dir():
            raise ValueError(f"La unidad no existe o no es válida: {root}")

        systems: list[SystemInfo] = []
        total_errors = 0

        for directory in sorted(root.iterdir(), key=lambda p: p.name.lower()):
            if not directory.is_dir():
                continue

            name = directory.name.lower()

            if name in PROTECTED_DIRECTORIES:
                continue

            if name not in KNOWN_DIRECTORIES and name not in PENDING_DIRECTORIES:
                continue

            display_name = KNOWN_DIRECTORIES.get(
                name,
                f"{directory.name} (pendiente de identificar)",
            )

            info = self._scan_directory(
                directory=directory,
                display_name=display_name,
            )

            systems.append(info)
            total_errors += info.scan_errors

        return SDAnalysis(
            root_path=str(root.resolve()),
            systems=systems,
            scan_errors=total_errors,
        )

    def _scan_directory(
        self,
        directory: Path,
        display_name: str,
    ) -> SystemInfo:
        file_count = 0
        total_size = 0
        extension_counter: Counter[str] = Counter()
        image_count = 0
        scan_errors = 0

        has_filelist = any(
            item.is_file() and item.name.lower() == "filelist.csv"
            for item in self._safe_iterdir(directory)
        )

        image_directories = [
            item
            for item in self._safe_iterdir(directory)
            if item.is_dir() and item.name.lower() == "img"
        ]

        has_images_directory = bool(image_directories)

        for current_root, dirs, files in self._walk(directory):
            # Evita recorrer enlaces simbólicos y directorios img
            # como parte del inventario de juegos.
            dirs[:] = [
                name for name in dirs
                if not (Path(current_root) / name).is_symlink()
            ]

            for filename in files:
                file_path = Path(current_root) / filename

                try:
                    if file_path.is_symlink():
                        continue

                    size = file_path.stat().st_size
                    extension = file_path.suffix.lower() or "[sin extensión]"

                    file_count += 1
                    total_size += size
                    extension_counter[extension] += 1

                    if extension in IMAGE_EXTENSIONS:
                        image_count += 1

                except (PermissionError, OSError):
                    scan_errors += 1

        return SystemInfo(
            name=display_name,
            directory=directory.name,
            file_count=file_count,
            total_size=total_size,
            extensions=dict(extension_counter),
            has_filelist=has_filelist,
            has_images_directory=has_images_directory,
            image_count=image_count,
            scan_errors=scan_errors,
        )

    @staticmethod
    def _safe_iterdir(directory: Path) -> list[Path]:
        try:
            return list(directory.iterdir())
        except (PermissionError, OSError):
            return []

    @staticmethod
    def _walk(directory: Path):
        import os

        def on_error(_error: OSError) -> None:
            # El recorrido continúa cuando un subdirectorio no es accesible.
            return

        for current_root, dirs, files in os.walk(
            directory,
            followlinks=False,
            onerror=on_error,
        ):
            yield current_root, dirs, files