from dataclasses import dataclass

from sf3500_manager.domain.models.catalog_entry import CatalogEntry


@dataclass(frozen=True, slots=True)
class GameAssets:
    entry: CatalogEntry
    game_file_path: str | None
    cover_path: str | None
    cover_candidates: tuple[str, ...] = ()
    ambiguous_cover: bool = False

    @property
    def has_game_file(self) -> bool:
        return self.game_file_path is not None

    @property
    def has_cover(self) -> bool:
        return self.cover_path is not None
