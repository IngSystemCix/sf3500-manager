from dataclasses import dataclass

from sf3500_manager.domain.models.catalog_entry import CatalogEntry


@dataclass(frozen=True, slots=True)
class DuplicateGroup:
    filename: str
    entries: tuple[CatalogEntry, ...]
    recommended_entry: CatalogEntry
    merged_entry: CatalogEntry
    conflicting_titles: tuple[str, ...]
    conflicting_localized_titles: tuple[str, ...]

    @property
    def duplicate_count(self) -> int:
        return len(self.entries) - 1

    @property
    def requires_review(self) -> bool:
        return (
            len(self.conflicting_titles) > 1
            or len(self.conflicting_localized_titles) > 1
        )


@dataclass(frozen=True, slots=True)
class CatalogDeduplicationResult:
    groups: tuple[DuplicateGroup, ...]

    @property
    def duplicate_groups(self) -> int:
        return len(self.groups)

    @property
    def duplicate_rows(self) -> int:
        return sum(group.duplicate_count for group in self.groups)

    @property
    def rows_after_consolidation(self) -> int:
        return sum(len(group.entries) for group in self.groups) - self.duplicate_rows
