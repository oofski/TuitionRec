"""Tests for the baseline spreadsheet importer (spec §7 screen 2)."""
import os

from ibwrecon import config
from ibwrecon.baseline import import_entries, parse_baseline_sheet
from ibwrecon.database import Database


def _sheet_rows():
    # Row 0 title, row 1 month, row 2 headers, rows 3+ data (output layout).
    title = ["Milwaukee — Barbering"] + [None] * 27
    month = ["May 2026"] + [None] * 27
    header = list(config.COLUMN_NAMES)  # 'Student' in col A
    header[0] = "Student"
    # Build a data row with values at the indices the importer reads.
    row = [None] * 28
    row[0] = "Alva, Jonathan"   # A name
    row[2] = "01/01/2026"       # C start
    row[3] = 10000.0            # D tuition
    row[4] = 500.0             # E kit
    row[11] = -25.0            # L new adj -> next K
    row[14] = 1000.0           # O program hours
    row[17] = 300.0            # R total hrs -> next P
    row[23] = 3000.0           # X pymts -> next H
    total = ["TOTAL"] + [None] * 27
    return [title, month, header, row, total]


def test_parse_baseline_sheet():
    entries = parse_baseline_sheet(_sheet_rows(), "Milwaukee", "Barbering")
    assert len(entries) == 1
    e = entries[0]
    assert e.student.name == "Alva, Jonathan"
    assert e.student.tuition == 10000.0
    assert e.student.kit == 500.0
    assert e.student.program_hours == 1000.0
    assert e.student.start_date == "01/01/2026"
    # Carry-out becomes next month's carry-in.
    assert e.carry_prev_paid == 3000.0    # X -> H
    assert e.carry_prior_hours == 300.0   # R -> P
    assert e.carry_prior_adj == -25.0     # L -> K


def test_import_entries_seeds_monthly(tmp_path):
    db = Database(os.path.join(tmp_path, "b.db"))
    entries = parse_baseline_sheet(_sheet_rows(), "Milwaukee", "Barbering")
    count = import_entries(db, entries, "2026-06")
    assert count == 1
    students = db.get_students("Milwaukee", "Barbering")
    assert len(students) == 1
    monthly = db.get_monthly(students[0].id, "2026-06")
    assert monthly["prior_paid"] == 3000.0
    assert monthly["prior_hours"] == 300.0
    assert monthly["prior_adj"] == -25.0

    # Re-importing updates rather than duplicating.
    import_entries(db, entries, "2026-06")
    assert len(db.get_students("Milwaukee", "Barbering")) == 1
    db.close()
