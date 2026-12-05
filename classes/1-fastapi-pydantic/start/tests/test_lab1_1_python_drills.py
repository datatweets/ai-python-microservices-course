"""Lab 1.1: Python warm-up drills (drills/python_drills.py)."""

from __future__ import annotations

import dataclasses
from pathlib import Path

import pytest

from drills.python_drills import (
    Equipment,
    SiteConfigError,
    count_by_severity,
    load_site_config,
    normalize_symptoms,
    parse_firmware,
    top_n,
)

pytestmark = pytest.mark.lab1_1


def test_parse_firmware_returns_three_ints() -> None:
    assert parse_firmware("4.2.1") == (4, 2, 1), "parse_firmware('4.2.1') should be (4, 2, 1)"
    assert parse_firmware("10.0.12") == (10, 0, 12), "Each part can have several digits"


@pytest.mark.parametrize("bad", ["4.2", "4.2.1.0", "four.two.one", ""])
def test_parse_firmware_rejects_bad_versions(bad: str) -> None:
    with pytest.raises(ValueError):
        parse_firmware(bad)


def test_normalize_symptoms_trims_lowercases_and_dedupes() -> None:
    raw = ["  PA fan alarm ", "pa fan alarm", "", "   ", "Tx power LOW"]
    assert normalize_symptoms(raw) == ["pa fan alarm", "tx power low"], (
        "Expected trimmed, lowercased symptoms without blanks or repeats, in the original order"
    )


def test_count_by_severity_counts_each_value() -> None:
    inspections = [{"severity": "high"}, {"severity": "low"}, {"severity": "high"}]
    result = count_by_severity(inspections)
    assert result == {"high": 2, "low": 1}
    assert type(result) is dict, "Return a plain dict (wrap a Counter with dict(...))"


def test_count_by_severity_of_nothing_is_empty() -> None:
    assert count_by_severity([]) == {}


def test_equipment_is_legacy_below_major_version_4() -> None:
    assert Equipment("RX-200", "NW-AAAA1111", "3.9.9").is_legacy is True, "3.x is legacy"
    assert Equipment("RX-200", "NW-AAAA1111", "4.0.0").is_legacy is False, "4.x is not legacy"


def test_equipment_is_frozen() -> None:
    unit = Equipment("PX-50", "NW-BBBB2222", "4.1.0")
    with pytest.raises(dataclasses.FrozenInstanceError):
        unit.model = "RX-300"  # type: ignore[misc]


def test_load_site_config_reads_json(tmp_path: Path) -> None:
    config_file = tmp_path / "site.json"
    config_file.write_text('{"siteId": "SITE-0042", "racks": 3}', encoding="utf-8")
    assert load_site_config(config_file) == {"siteId": "SITE-0042", "racks": 3}


def test_load_site_config_explains_missing_and_broken_files(tmp_path: Path) -> None:
    with pytest.raises(SiteConfigError) as missing:
        load_site_config(tmp_path / "nope.json")
    assert isinstance(missing.value.__cause__, FileNotFoundError), (
        "Use `raise SiteConfigError(...) from exc` so the original error is kept"
    )

    broken = tmp_path / "broken.json"
    broken.write_text("{not json", encoding="utf-8")
    with pytest.raises(SiteConfigError):
        load_site_config(broken)


def test_top_n_sorts_by_count_then_name() -> None:
    counts = {"fan": 3, "psu": 5, "antenna": 3, "cable": 1}
    assert top_n(counts, 3) == [("psu", 5), ("antenna", 3), ("fan", 3)], (
        "Highest count first; equal counts sorted by name A-Z"
    )
    assert top_n(counts, 10) == [("psu", 5), ("antenna", 3), ("fan", 3), ("cable", 1)]
