"""Tests for fuzzy matching and program-version mapping (spec §4, §6.3)."""
from ibwrecon import matching
from ibwrecon.models import MATCH_AMBER, MATCH_GREEN, MATCH_RED, Student
from ibwrecon.program_map import is_skipped_version, map_program_version


def _roster():
    return [
        Student(id=1, name="Nagler, Monica", school="Milwaukee", program="Barbering"),
        Student(id=2, name="Alva, Jonathan", school="Milwaukee", program="Barbering"),
        Student(id=3, name="Robinson, Sarah", school="Milwaukee", program="Barbering"),
    ]


def test_normalize_name():
    assert matching.normalize_name("Nagler, Monica") == "nagler monica"
    assert matching.normalize_name("Nagler. Monica") == "nagler monica"
    assert matching.normalize_name("Nagler,Monica") == "nagler monica"
    assert matching.normalize_name("  O'Brien-Smith ") == "o'brien smith"


def test_exact_and_typo_match():
    roster = _roster()
    # Exact (different punctuation/spacing) -> 100.
    student, score = matching.best_match("Nagler. Monica", roster)
    assert student.id == 1
    assert score == 100.0
    # Advantage 'Last,First' format still maps to the right student.
    student, score = matching.best_match("Alva,Jonathan", roster)
    assert student.id == 2
    assert score == 100.0


def test_bucket_thresholds():
    assert matching.bucket_for(90) == MATCH_GREEN
    assert matching.bucket_for(85) == MATCH_GREEN
    assert matching.bucket_for(70) == MATCH_AMBER
    assert matching.bucket_for(60) == MATCH_AMBER
    assert matching.bucket_for(40) == MATCH_RED


def test_unmatched_returns_red():
    result = matching.match_name("Zzqx, Nobody", "QB", _roster())
    assert result.bucket == MATCH_RED
    assert result.matched_student is None


def test_alias_shortcut():
    roster = _roster()
    aliases = {matching.normalize_name("Nagler Monica"): matching.normalize_name("Nagler, Monica")}
    student, score = matching.best_match("Nagler Monica", roster, aliases)
    assert student.id == 1
    assert score == 100.0


def test_program_version_mapping():
    assert map_program_version("Cosmetology 2021") == "Cosmetology"
    assert map_program_version("Cos 2016") == "Cosmetology"
    assert map_program_version("Pivot Point Updated 10/14") == "Cosmetology"
    assert map_program_version("Esthiology 2022") == "Esthetics"
    assert map_program_version("Ayurveda Esthetics 7/2018") == "Ayurveda Esthetics"
    assert map_program_version("Massage Therapy 2015") == "Massage Therapy"
    assert map_program_version("Manicuring 2023 (7-1-2023)") == "Nails"
    assert map_program_version("Instructor 2017") == "Instructor"
    assert map_program_version("Barbering 2014") == "Barbering"


def test_ibtc_skipped_unless_nails():
    # IBTC legacy with no program keyword -> skipped (None).
    assert map_program_version("IBTC 2014") is None
    assert is_skipped_version("IBTC 2014")
    # IBTC variant explicitly for manicuring -> Nails.
    assert map_program_version("IBTC 4-13 Updated for Man") == "Nails"
