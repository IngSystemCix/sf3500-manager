from collections.abc import Iterable
from pathlib import Path

from textual.app import ComposeResult
from textual.screen import ModalScreen
from textual.widgets import DirectoryTree, Footer, Header, Static

SUPPORTED_EXTENSIONS = frozenset({".png", ".jpg", ".jpeg", ".webp", ".bmp"})


class ImageDirectoryTree(DirectoryTree):
    """Árbol de directorios que muestra imágenes compatibles."""

    def filter_paths(self, paths: Iterable[Path]) -> Iterable[Path]:
        return (
            path
            for path in paths
            if path.is_dir() or path.suffix.casefold() in SUPPORTED_EXTENSIONS
        )


class ImagePickerScreen(ModalScreen[Path | None]):
    """Selector de imágenes para las portadas de juegos."""

    CSS = """
    ImagePickerScreen {
        align: center middle;
        background: $background 80%;
    }

    #picker-container {
        width: 85%;
        height: 85%;
        border: round #62d6ff;
        background: #10141c;
        padding: 1 2;
    }

    #picker-title {
        height: 2;
        color: #62d6ff;
        text-style: bold;
    }

    #picker-help {
        height: 2;
        color: #94a3b8;
    }

    #image-tree {
        height: 1fr;
        border: round #344258;
        background: #10141c;
    }
    """

    def __init__(self, initial_directory: Path | None = None) -> None:
        super().__init__()
        self.initial_directory = (
            initial_directory if initial_directory is not None else Path.home()
        )

    def compose(self) -> ComposeResult:
        yield Header()

        with Static(id="picker-container"):
            yield Static("SELECCIONAR PORTADA", id="picker-title")

            yield Static(
                "Selecciona una imagen y presiona ENTER.\n"
                "Formatos: PNG, JPG, JPEG, WEBP y BMP | ESC: Cancelar",
                id="picker-help",
            )

            yield ImageDirectoryTree(
                self.initial_directory,
                id="image-tree",
            )

        yield Footer()

    def on_directory_tree_file_selected(
        self,
        event: DirectoryTree.FileSelected,
    ) -> None:
        selected_path = Path(event.path)

        if selected_path.suffix.casefold() not in SUPPORTED_EXTENSIONS:
            self.notify(
                "El archivo seleccionado no es una imagen compatible.",
                severity="warning",
            )
            return

        if selected_path.is_symlink() or not selected_path.is_file():
            self.notify(
                "El archivo seleccionado no es válido.",
                severity="error",
            )
            return

        self.dismiss(selected_path)

    def action_cancel(self) -> None:
        self.dismiss(None)
