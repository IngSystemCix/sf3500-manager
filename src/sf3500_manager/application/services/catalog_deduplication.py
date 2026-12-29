from collections import defaultdict

from sf3500_manager.domain.models import catalog_duplicate
from sf3500_manager.domain.models.catalog_entry import CatalogEntry

CatalogDeduplicationResult = catalog_duplicate.CatalogDeduplicationResult
DuplicateGroup = catalog_duplicate.DuplicateGroup


class CatalogDeduplicationService:
    def execute(
        self,
        entries: list[CatalogEntry],
    ) -> CatalogDeduplicationResult:
        grouped: dict[str, list[CatalogEntry]] = defaultdict(list)

        for entry in entries:
            key = entry.filename.strip().casefold()
            if key:
                grouped[key].append(entry)

        duplicate_groups = []

        for group_entries in grouped.values():
            if len(group_entries) < 2:
                continue

            duplicate_groups.append(self._build_duplicate_group(group_entries))

        duplicate_groups.sort(key=lambda group: group.filename.casefold())

        return CatalogDeduplicationResult(groups=tuple(duplicate_groups))

    def _build_duplicate_group(
        self,
        entries: list[CatalogEntry],
    ) -> DuplicateGroup:
        recommended = max(
            entries,
            key=self._entry_score,
        )

        best_title = self._best_value(entry.title for entry in entries)

        best_localized_title = self._best_value(
            entry.localized_title for entry in entries
        )

        merged = CatalogEntry(
            filename=recommended.filename,
            title=best_title,
            localized_title=best_localized_title,
            line_number=min(entry.line_number for entry in entries),
            file_exists=any(entry.file_exists for entry in entries),
        )

        return DuplicateGroup(
            filename=recommended.filename,
            entries=tuple(entries),
            recommended_entry=recommended,
            merged_entry=merged,
            conflicting_titles=self._distinct_values(entry.title for entry in entries),
            conflicting_localized_titles=self._distinct_values(
                entry.localized_title for entry in entries
            ),
        )

    @staticmethod
    def _entry_score(entry: CatalogEntry) -> tuple[int, int, int]:
        title = entry.title.strip()
        localized = entry.localized_title.strip()

        return (
            int(bool(title)) + int(bool(localized)),
            len(title) + len(localized),
            int(entry.file_exists),
        )

    @staticmethod
    def _best_value(values) -> str:
        candidates = [value.strip() for value in values if value and value.strip()]

        if not candidates:
            return ""

        # En caso de empate conserva el primer valor encontrado.
        return max(candidates, key=len)

    @staticmethod
    def _distinct_values(values) -> tuple[str, ...]:
        distinct: dict[str, str] = {}

        for value in values:
            cleaned = value.strip()

            if cleaned:
                distinct.setdefault(cleaned.casefold(), cleaned)

        return tuple(distinct.values())
