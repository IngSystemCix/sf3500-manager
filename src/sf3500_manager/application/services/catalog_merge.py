from collections.abc import Mapping, Sequence

from sf3500_manager.application.services.catalog_deduplication import (
    CatalogDeduplicationService,
)
from sf3500_manager.domain.models.catalog_duplicate import DuplicateGroup
from sf3500_manager.domain.models.catalog_entry import CatalogEntry
from sf3500_manager.domain.models.catalog_merge import CatalogMergeResult


class CatalogMergeService:
    """Construye un catálogo consolidado sin decidir conflictos por el usuario."""

    def __init__(
        self,
        deduplication_service: CatalogDeduplicationService | None = None,
    ) -> None:
        self._deduplication_service = (
            deduplication_service or CatalogDeduplicationService()
        )

    def execute(
        self,
        entries: Sequence[CatalogEntry],
        selections: Mapping[str, CatalogEntry] | None = None,
    ) -> CatalogMergeResult:
        original_entries = list(entries)
        analysis = self._deduplication_service.execute(original_entries)

        selections_by_filename = {
            self._normalize_filename(filename): entry
            for filename, entry in (selections or {}).items()
        }

        groups_by_filename = {
            self._normalize_filename(group.filename): group
            for group in analysis.groups
        }

        # Rechazar decisiones obsoletas o que no correspondan a un grupo.
        pending_keys = {
            self._normalize_filename(group.filename)
            for group in analysis.groups
            if group.requires_review
        }
        unknown_keys = selections_by_filename.keys() - pending_keys
        if unknown_keys:
            raise ValueError(
                "Se recibieron decisiones para grupos que no requieren revisión."
            )

        for key, selected_entry in selections_by_filename.items():
            group = groups_by_filename[key]
            if selected_entry not in group.entries:
                raise ValueError(
                    f"La selección para '{group.filename}' no pertenece al grupo."
                )

        merged_entries: list[CatalogEntry] = []
        processed_groups: set[str] = set()
        consolidated_groups: list[DuplicateGroup] = []
        pending_groups: list[DuplicateGroup] = []

        for group in analysis.groups:
            key = self._normalize_filename(group.filename)
            if not group.requires_review or key in selections_by_filename:
                consolidated_groups.append(group)
            else:
                pending_groups.append(group)

        for entry in original_entries:
            key = self._normalize_filename(entry.filename)
            current_group = groups_by_filename.get(key)

            if current_group is None:
                merged_entries.append(entry)
                continue

            if current_group.requires_review and key not in selections_by_filename:
                merged_entries.append(entry)
                continue

            if key in processed_groups:
                continue

            if current_group.requires_review:
                merged_entries.append(selections_by_filename[key])
            else:
                merged_entries.append(current_group.merged_entry)

            processed_groups.add(key)

        return CatalogMergeResult(
            entries=tuple(merged_entries),
            consolidated_groups=tuple(consolidated_groups),
            pending_review_groups=tuple(pending_groups),
            original_rows=len(original_entries),
        )

    @staticmethod
    def _normalize_filename(filename: str) -> str:
        return filename.strip().casefold()
