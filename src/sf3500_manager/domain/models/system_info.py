from dataclasses import dataclass, field


@dataclass(frozen=True, slots=True)
class SystemInfo:
    """Inventario de un sistema o directorio de la SD."""

    name: str
    directory: str
    file_count: int
    total_size: int
    extensions: dict[str, int] = field(default_factory=dict)
    has_filelist: bool = False
    has_images_directory: bool = False
    image_count: int = 0
    scan_errors: int = 0

    @property
    def size_mb(self) -> float:
        return self.total_size / (1024 * 1024)

    @property
    def extension_summary(self) -> str:
        if not self.extensions:
            return "Sin extensiones"
        return ", ".join(
            f"{extension} ({count})"
            for extension, count in sorted(
                self.extensions.items(),
                key=lambda item: item[1],
                reverse=True,
            )
        )
