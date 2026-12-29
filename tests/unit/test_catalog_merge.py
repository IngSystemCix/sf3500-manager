from sf3500_manager.application.services.catalog_merge import (
    CatalogMergeService,
)
from sf3500_manager.domain.models.catalog_entry import CatalogEntry


def create_entry(
    filename: str,
    title: str,
    localized_title: str = "",
    line_number: int = 1,
) -> CatalogEntry:
    return CatalogEntry(
        filename=filename,
        title=title,
        localized_title=localized_title,
        line_number=line_number,
        file_exists=True,
    )


def test_merge_consolidates_safe_duplicates() -> None:
    entries = [
        create_entry("tekken3.img", "Tekken 3", "", 1),
        create_entry("tekken3.img", "Tekken 3", "铁拳 3", 2),
    ]

    result = CatalogMergeService().execute(entries)

    assert len(result.entries) == 1
    assert result.entries[0].filename == "tekken3.img"
    assert result.entries[0].title == "Tekken 3"
    assert result.entries[0].localized_title == "铁拳 3"
    assert result.removed_rows == 1
    assert result.pending_review_count == 0


def test_merge_preserves_groups_requiring_review() -> None:
    entries = [
        create_entry("tekken3.img", "Tekken 3", "铁拳 3", 1),
        create_entry("tekken3.img", "Tekken 5", "铁拳 5", 2),
    ]

    result = CatalogMergeService().execute(entries)

    assert len(result.entries) == 2
    assert result.removed_rows == 0
    assert result.pending_review_count == 1


def test_merge_preserves_unique_entries() -> None:
    entries = [
        create_entry("tekken3.img", "Tekken 3", line_number=1),
        create_entry("crash3.img", "Crash Bandicoot 3", line_number=2),
    ]

    result = CatalogMergeService().execute(entries)

    assert len(result.entries) == 2
    assert result.removed_rows == 0


def test_merge_groups_filenames_case_insensitively() -> None:
    entries = [
        create_entry("Tekken3.img", "Tekken 3", line_number=1),
        create_entry("tekken3.IMG", "Tekken 3", "铁拳 3", line_number=2),
    ]

    result = CatalogMergeService().execute(entries)

    assert len(result.entries) == 1
    assert result.removed_rows == 1


def test_merge_does_not_modify_original_entries() -> None:
    entries = [
        create_entry("tekken3.img", "Tekken 3", "", 1),
        create_entry("tekken3.img", "Tekken 3", "铁拳 3", 2),
    ]

    original_entries = entries.copy()

    CatalogMergeService().execute(entries)

    assert entries == original_entries
