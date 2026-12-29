from sf3500_manager.application.services.catalog_deduplication import (
    CatalogDeduplicationService,
)
from sf3500_manager.domain.models.catalog_entry import CatalogEntry


def test_detects_duplicate_filenames():
    entries = [
        CatalogEntry(
            "tekken3.img",
            "Tekken",
            "铁拳",
            1,
            True,
        ),
        CatalogEntry(
            "tekken3.img",
            "Tekken 3",
            "铁拳 3",
            2,
            True,
        ),
    ]

    result = CatalogDeduplicationService().execute(entries)

    assert result.duplicate_groups == 1
    assert result.duplicate_rows == 1


def test_recommends_more_complete_entry():
    entries = [
        CatalogEntry(
            "tekken3.img",
            "Tekken",
            "铁拳",
            1,
            True,
        ),
        CatalogEntry(
            "tekken3.img",
            "Tekken 3",
            "铁拳 3",
            2,
            True,
        ),
    ]

    result = CatalogDeduplicationService().execute(entries)
    group = result.groups[0]

    assert group.recommended_entry.line_number == 2
    assert group.merged_entry.title == "Tekken 3"
    assert group.merged_entry.localized_title == "铁拳 3"


def test_groups_filenames_case_insensitively():
    entries = [
        CatalogEntry("Tekken3.img", "Tekken", "铁拳", 1, True),
        CatalogEntry("tekken3.IMG", "Tekken 3", "铁拳 3", 2, True),
    ]

    result = CatalogDeduplicationService().execute(entries)

    assert result.duplicate_groups == 1
    assert result.duplicate_rows == 1


def test_does_not_modify_original_entries():
    original = CatalogEntry(
        "tekken3.img",
        "Tekken",
        "铁拳",
        1,
        True,
    )

    entries = [
        original,
        CatalogEntry(
            "tekken3.img",
            "Tekken 3",
            "铁拳 3",
            2,
            True,
        ),
    ]

    CatalogDeduplicationService().execute(entries)

    assert original.title == "Tekken"
    assert original.line_number == 1
