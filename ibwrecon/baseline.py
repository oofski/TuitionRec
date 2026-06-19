"""Baseline import of existing reconciliation spreadsheets (spec §7 screen 2).

On first run the user uploads their existing per-school/program workbooks.  The
app reads the most recent month tab (same 28-column layout as the output it
produces) and extracts the roster plus the carry-forward starting values.

The carry-OUT of the most recent sheet becomes the carry-IN of the first month
the app will reconcile:
    next Previous Paid (H) = this sheet's Pymts (X)
    next Prior Hours  (P) = this sheet's Total Hrs (R)
    next Prior Adj    (K) = this sheet's New Adj Class (L)

`parse_baseline_sheet` works on a row matrix so it is unit-testable; `read_file`
loads an .xlsx and picks the most recently dated sheet.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import List, Optional, Sequence, Tuple

from . import config
from .matching import normalize_name
from .models import Student

# Column indexes within the 28-column sheet.
C_NAME = 0       # A
C_START = 2      # C
C_TUITION = 3    # D
C_KIT = 4        # E
C_NEW_ADJ = 11   # L  -> next month's Prior Adj (K)
C_TOTAL_HRS = 17  # R  -> next month's Prior Hours (P)
C_PROGRAM_HRS = 14  # O
C_PYMTS = 23     # X  -> next month's Previous Paid (H)


@dataclass
class BaselineEntry:
    student: Student
    carry_prev_paid: float    # -> H
    carry_prior_hours: float  # -> P
    carry_prior_adj: float    # -> K


def _to_float(value, default: float = 0.0) -> float:
    if value is None:
        return default
    if isinstance(value, (int, float)):
        return float(value)
    s = str(value).strip().replace("$", "").replace(",", "")
    if s in ("", config.CHECK_Y):
        return default
    try:
        return float(s)
    except ValueError:
        return default


def _find_header_row(rows: Sequence[Sequence]) -> Optional[int]:
    for idx, row in enumerate(rows):
        if not row:
            continue
        first = str(row[0]).strip().lower() if row[0] is not None else ""
        if first == "student":
            return idx
    return None


def parse_baseline_sheet(
    rows: Sequence[Sequence],
    school: str,
    program: str,
) -> List[BaselineEntry]:
    """Extract roster + carry-forward values from one sheet's rows."""
    header_idx = _find_header_row(rows)
    start = (header_idx + 1) if header_idx is not None else 3  # default: data at row 4
    entries: List[BaselineEntry] = []

    for row in rows[start:]:
        if not row or len(row) <= C_NAME:
            continue
        name = "" if row[C_NAME] is None else str(row[C_NAME]).strip()
        if name == "":
            continue
        if name.lower().startswith("total"):
            break

        student = Student(
            id=None,
            name=name,
            school=school,
            program=program,
            tuition=_to_float(row[C_TUITION]) if len(row) > C_TUITION else 0.0,
            kit=_to_float(row[C_KIT]) if len(row) > C_KIT else 0.0,
            start_date=(str(row[C_START]).strip() if len(row) > C_START and row[C_START] else None),
            program_hours=_to_float(row[C_PROGRAM_HRS], config.DEFAULT_PROGRAM_HOURS)
            if len(row) > C_PROGRAM_HRS else config.DEFAULT_PROGRAM_HOURS,
            status="Active",
        )
        entries.append(
            BaselineEntry(
                student=student,
                carry_prev_paid=_to_float(row[C_PYMTS]) if len(row) > C_PYMTS else 0.0,
                carry_prior_hours=_to_float(row[C_TOTAL_HRS]) if len(row) > C_TOTAL_HRS else 0.0,
                carry_prior_adj=_to_float(row[C_NEW_ADJ]) if len(row) > C_NEW_ADJ else 0.0,
            )
        )
    return entries


def import_entries(db, entries: List[BaselineEntry], target_month: str) -> int:
    """Persist baseline entries: add students and seed carry-ins for target_month.

    Returns the number of students imported.  Existing students with the same
    normalised name in the same school+program are updated rather than duplicated.
    """
    existing = {
        normalize_name(s.name): s
        for s in db.get_students(entries[0].student.school, entries[0].student.program)
    } if entries else {}

    count = 0
    for entry in entries:
        key = normalize_name(entry.student.name)
        if key in existing:
            student = existing[key]
            student.tuition = entry.student.tuition
            student.kit = entry.student.kit
            student.start_date = entry.student.start_date
            student.program_hours = entry.student.program_hours
            db.update_student(student)
            sid = student.id
        else:
            sid = db.add_student(entry.student)
        db.upsert_monthly(
            sid,
            target_month,
            prior_paid=round(entry.carry_prev_paid, 2),
            prior_hours=round(entry.carry_prior_hours, 2),
            prior_adj=round(entry.carry_prior_adj, 2),
        )
        count += 1
    return count


def _sheet_sort_key(name: str):
    """Best-effort 'most recent tab' heuristic by trailing month/year in name."""
    import re

    months = {m.lower(): i for i, m in enumerate(
        ["jan", "feb", "mar", "apr", "may", "jun",
         "jul", "aug", "sep", "oct", "nov", "dec"], start=1)}
    lower = name.lower()
    year = 0
    ym = re.search(r"(20\d{2})", lower)
    if ym:
        year = int(ym.group(1))
    mon = 0
    for key, val in months.items():
        if key in lower:
            mon = val
            break
    return (year, mon)


def read_file(path: str, school: str, program: str) -> Tuple[str, List[BaselineEntry]]:
    """Load an .xlsx, pick the most recent sheet and parse it.

    Returns (sheet_name, entries).
    """
    import openpyxl

    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    try:
        sheet = max(wb.sheetnames, key=_sheet_sort_key)
        ws = wb[sheet]
        rows = [list(r) for r in ws.iter_rows(values_only=True)]
    finally:
        wb.close()
    return sheet, parse_baseline_sheet(rows, school, program)
