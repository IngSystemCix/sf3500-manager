from pathlib import Path
from tempfile import NamedTemporaryFile

from PIL import Image, ImageOps, UnidentifiedImageError

SUPPORTED_INPUT_EXTENSIONS = frozenset({".png", ".jpg", ".jpeg", ".webp", ".bmp"})


class PngCoverConverter:
    """Convierte portadas compatibles al formato RGB PNG."""

    @staticmethod
    def convert(source: Path, destination: Path) -> Path:
        source = Path(source)
        destination = Path(destination)

        if source.is_symlink() or not source.is_file():
            raise ValueError(f"Archivo de portada no válido: {source}")

        if source.suffix.casefold() not in SUPPORTED_INPUT_EXTENSIONS:
            raise ValueError(f"Formato de portada no permitido: {source.suffix}")

        if destination.suffix.casefold() != ".png":
            raise ValueError("El destino de la portada debe tener extensión .png.")

        destination.parent.mkdir(parents=True, exist_ok=True)

        temporary_path: Path | None = None

        try:
            with Image.open(source) as original:
                original.load()

                oriented = ImageOps.exif_transpose(original)
                rgb_image = oriented.convert("RGB")

                with NamedTemporaryFile(
                    suffix=".png",
                    prefix=".cover_",
                    dir=destination.parent,
                    delete=False,
                ) as temporary_file:
                    temporary_path = Path(temporary_file.name)

                rgb_image.save(
                    temporary_path,
                    format="PNG",
                    optimize=True,
                )

            temporary_path.replace(destination)

        except (UnidentifiedImageError, OSError, ValueError) as error:
            raise ValueError(
                f"No se pudo convertir la portada {source.name}: {error}"
            ) from error

        finally:
            if temporary_path is not None:
                temporary_path.unlink(missing_ok=True)

        return destination
