from dataclasses import dataclass

from sf3500_manager.domain.models.catalog_duplicate import DuplicateGroup
from sf3500_manager.domain.models.catalog_entry import CatalogEntry


@dataclass(frozen=True, slots=True)
class CatalogMergeResult:
    entries: tuple[CatalogEntry, ...]
    consolidated_groups: tuple[DuplicateGroup, ...]
    pending_review_groups: tuple[DuplicateGroup, ...]
    original_rows: int

    @property
    def output_rows(self) -> int:
        return len(self.entries)

    @property
    def removed_rows(self) -> int:
        return self.original_rows - self.output_rows

    @property
    def pending_review_count(self) -> int:
        return len(self.pending_review_groups)
