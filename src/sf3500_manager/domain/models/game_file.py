from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True, slots=True)
class GameFile:
    name: str
    filename: str
    extension: str
    path: str
    size: int
    is_directory: bool = False

    @property
    def size_mb(self) -> float:
        return self.size / (1024 * 1024)

    @classmethod
    def from_path(cls, path: Path) -> "GameFile":
        stat = path.stat()

        return cls(
            name=path.stem if path.is_file() else path.name,
            filename=path.name,
            extension=path.suffix.lower() if path.is_file() else "",
            path=str(path),
            size=stat.st_size if path.is_file() else 0,
            is_directory=path.is_dir(),
        )
