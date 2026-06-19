"""Tests for whole-file Advantage extraction + roster import (v0.0.2).

The fixture mirrors the real MKE export structure (multiple program-version
sections incl. IBTC legacy and mixed statuses) WITHOUT using any real names.
"""
import os

from ibwrecon.database import Database
from ibwrecon.parsers import advantage
from ibwrecon.service import import_roster_from_advantage


def _rows():
    header = [[None] * 10 for _ in range(10)]   # rows 0-9 skipped
    data = [
        [None, "Program Version: Cosmetology 2021", None, None, 0, 0, 0, 0, 0, 0],
        [5001, "Aaa,Anna", "Currently Attending", 110.0, 0, 0, 0, 0, 0, 900.0],
        [5002, "Bbb,Beth", "Graduated", 40.0, 0, 0, 0, 0, 0, 1000.0],
        ["Total", 2, None, 150.0, 0, 0, 0, 0, 0, 1900.0],
        [None, "Program Version: Cos 2016", None, None, 0, 0, 0, 0, 0, 0],
        [5003, "Ccc,Cara", "Currently Attending", 95.0, 0, 0, 0, 0, 0, 800.0],
        [None, "Program Version: Esthiology 2022", None, None, 0, 0, 0, 0, 0, 0],
        [6001, "Ddd,Dana", "Currently Attending", 80.0, 0, 0, 0, 0, 0, 500.0],
        [6002, "Eee,Erin", "Dropped Out", 0.0, 0, 0, 0, 0, 0, 600.0],
        # IBTC legacy section -> skipped entirely.
        [None, "Program Version: IBTC 2014", None, None, 0, 0, 0, 0, 0, 0],
        [7001, "Fff,Faye", "Incomplete", 0.0, 0, 0, 0, 0, 0, 1500.0],
    ]
    return header + data


def test_parse_all_covers_every_mapped_program():
    allrows = advantage.parse_all(_rows(), "Milwaukee")
    progs = {a.program for a in allrows}
    assert progs == {"Cosmetology", "Esthetics"}      # IBTC excluded
    # Two Cosmetology sections (2021 + Cos 2016) both map to Cosmetology.
    cos = [a for a in allrows if a.program == "Cosmetology"]
    assert {a.name for a in cos} == {"Aaa,Anna", "Bbb,Beth", "Ccc,Cara"}
    # Faye (IBTC) is never returned.
    assert all(a.name != "Fff,Faye" for a in allrows)


def test_parse_all_currently_attending_filter():
    ca = advantage.parse_all(_rows(), "Milwaukee", only_currently_attending=True)
    statuses = {a.status for a in ca}
    assert statuses == {"Currently Attending"}
    assert {a.name for a in ca} == {"Aaa,Anna", "Ccc,Cara", "Ddd,Dana"}


def test_import_roster_all_statuses(tmp_path):
    db = Database(os.path.join(tmp_path, "imp.db"))
    attendance = advantage.parse_all(_rows(), "Milwaukee")
    stats = import_roster_from_advantage(db, "Milwaukee", attendance)
    assert stats["Cosmetology"]["added"] == 3
    assert stats["Esthetics"]["added"] == 2

    cos = db.get_students("Milwaukee", "Cosmetology")
    assert len(cos) == 3
    # Status is carried from the file.
    beth = next(s for s in cos if s.name == "Bbb,Beth")
    assert beth.status == "Graduated"

    # Re-importing updates rather than duplicating.
    stats2 = import_roster_from_advantage(db, "Milwaukee", attendance)
    assert stats2["Cosmetology"]["added"] == 0
    assert stats2["Cosmetology"]["updated"] == 3
    assert len(db.get_students("Milwaukee", "Cosmetology")) == 3
    db.close()


def test_import_roster_only_currently_attending(tmp_path):
    db = Database(os.path.join(tmp_path, "imp2.db"))
    attendance = advantage.parse_all(_rows(), "Milwaukee")
    stats = import_roster_from_advantage(
        db, "Milwaukee", attendance, only_currently_attending=True
    )
    # Esthetics: Dana imported, Erin (Dropped) skipped.
    assert stats["Esthetics"]["added"] == 1
    assert stats["Esthetics"]["skipped"] == 1
    assert {s.name for s in db.get_students("Milwaukee", "Esthetics")} == {"Ddd,Dana"}
    db.close()
