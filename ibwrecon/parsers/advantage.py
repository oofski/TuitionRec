"""Advantage attendance summary parser (spec §3.2, §6.2, §11).

The Advantage export is a legacy .xls file covering ALL programs at one school.
Students are grouped under 'Program Version: X' section headers; the app maps
those versions to reconciliation programs and filters to the selected one.

As with the QB parser, parsing is split so the logic is testable without a real
.xls file:
  * `parse_rows` -> works on a row matrix (list of lists).
  * `read_file`  -> reads the .xls via pandas + xlrd and delegates.
"""
from __future__ import annotations

from typing import List, Optional, Sequence

from .. import config
from ..models import AdvAttendance
from ..program_map import is_skipped_version, map_program_version

# Column indexes within the Advantage report (spec §3.2).
COL_ID = 0          # Col A — Student ID ('Total'/'ID No' = subtotal/header)
COL_NAME = 1        # Col B — 'Last, First, MI' + 'Program Version:' headers
COL_STATUS = 2      # Col C — Student Status
COL_MONTH_HRS = 3   # Col D (index 3) — THIS MONTH hours -> Col Q
COL_CUMUL_HRS = 9   # Col J (index 9) — CUMULATIVE hours -> cross-check Col R

DATA_START_ROW = 10   # 0-based; skip rows 0-9 (title/header section)

_VERSION_MARKER = "program version:"
_SKIP_ID_TOKENS = {"total", "id no", "id no.", ""}


class AdvantageValidationError(ValueError):
    """Raised when an uploaded file does not look like an Advantage report."""


def _cell_str(value) -> str:
    if value is None:
        return ""
    return str(value).strip()


def _to_float(value) -> float:
    if value is None:
        return 0.0
    if isinstance(value, (int, float)):
        try:
            f = float(value)
            return 0.0 if f != f else f  # NaN guard
        except (TypeError, ValueError):
            return 0.0
    s = str(value).strip().replace(",", "")
    if s == "":
        return 0.0
    try:
        return float(s)
    except ValueError:
        return 0.0


def _is_student_id(value) -> bool:
    """A real student row has a numeric ID in Col A."""
    s = _cell_str(value)
    if s.lower() in _SKIP_ID_TOKENS:
        return False
    try:
        float(s)
        return True
    except ValueError:
        return False


def _iter_attendance(
    rows: Sequence[Sequence],
    school: str,
    rules: Optional[list],
):
    """Yield an AdvAttendance for every student under a *mapped* program section.

    Tracks the current 'Program Version:' header and maps it to a reconciliation
    program; rows under an unmapped (e.g. IBTC legacy) section are skipped.
    Each yielded item carries the program it was mapped to.
    """
    current_version = ""
    current_program: Optional[str] = None

    for idx, row in enumerate(rows):
        if idx < DATA_START_ROW or row is None:
            continue

        name_cell = _cell_str(row[COL_NAME]) if len(row) > COL_NAME else ""

        # Section header: 'Program Version: Cosmetology 2021'
        if name_cell and _VERSION_MARKER in name_cell.lower():
            current_version = name_cell.split(":", 1)[1].strip()
            current_program = map_program_version(current_version, rules)
            continue

        if len(row) <= COL_MONTH_HRS:
            continue
        if not _is_student_id(row[COL_ID]):
            continue
        if current_program is None:
            continue  # unmapped section (e.g. IBTC legacy) -> skip in V1

        status = _cell_str(row[COL_STATUS]) if len(row) > COL_STATUS else ""
        monthly = _to_float(row[COL_MONTH_HRS]) if len(row) > COL_MONTH_HRS else 0.0
        cumulative = _to_float(row[COL_CUMUL_HRS]) if len(row) > COL_CUMUL_HRS else 0.0

        yield AdvAttendance(
            student_id=_cell_str(row[COL_ID]),
            name=name_cell,
            school=school,
            program=current_program,
            status=status or "Active",
            monthly_hours=round(monthly, 2),
            cumulative_hours=round(cumulative, 2),
            program_version=current_version,
        )


def parse_rows(
    rows: Sequence[Sequence],
    school: str,
    program: str,
    rules: Optional[list] = None,
) -> List[AdvAttendance]:
    """Extract attendance rows for one school+program from a row matrix."""
    return [a for a in _iter_attendance(rows, school, rules) if a.program == program]


def parse_all(
    rows: Sequence[Sequence],
    school: str,
    rules: Optional[list] = None,
    only_currently_attending: bool = False,
) -> List[AdvAttendance]:
    """Extract attendance for *every* mapped program in the file (one pass).

    Used by the 'Import Students from Advantage' flow so a single upload covers
    the whole school.  Set `only_currently_attending` to drop other statuses.
    """
    out = list(_iter_attendance(rows, school, rules))
    if only_currently_attending:
        out = [a for a in out if "attend" in (a.status or "").lower()]
    return out


def available_programs(rows: Sequence[Sequence], rules: Optional[list] = None) -> set:
    """Return the set of programs present in the file (for validation messages)."""
    programs = set()
    for idx, row in enumerate(rows):
        if idx < DATA_START_ROW or row is None or len(row) <= COL_NAME:
            continue
        name_cell = _cell_str(row[COL_NAME])
        if name_cell and _VERSION_MARKER in name_cell.lower():
            version = name_cell.split(":", 1)[1].strip()
            mapped = map_program_version(version, rules)
            if mapped:
                programs.add(mapped)
    return programs


def validate_matrix(rows: Sequence[Sequence]) -> None:
    """Lightweight structural check for an Advantage upload (spec §7 screen 3)."""
    saw_version = False
    saw_student = False
    for idx, row in enumerate(rows):
        if row is None:
            continue
        name_cell = _cell_str(row[COL_NAME]) if len(row) > COL_NAME else ""
        if name_cell and _VERSION_MARKER in name_cell.lower():
            saw_version = True
        if idx >= DATA_START_ROW and len(row) > COL_ID and _is_student_id(row[COL_ID]):
            saw_student = True
        if saw_version and saw_student:
            return
    if not saw_version:
        raise AdvantageValidationError(
            "No 'Program Version' sections found — is this the QuickBooks file? "
            "Please upload the Advantage attendance report here."
        )
    if not saw_student:
        raise AdvantageValidationError(
            "No student attendance rows found in this Advantage report."
        )


def read_file(
    path: str,
    school: str,
    program: str,
    rules: Optional[list] = None,
) -> List[AdvAttendance]:
    """Read a legacy .xls with pandas + xlrd and parse attendance."""
    import pandas as pd

    df = pd.read_excel(path, header=None, engine="xlrd")
    rows = df.values.tolist()
    validate_matrix(rows)
    return parse_rows(rows, school, program, rules)


def read_all_file(
    path: str,
    school: str,
    rules: Optional[list] = None,
    only_currently_attending: bool = False,
) -> List[AdvAttendance]:
    """Read a legacy .xls and extract every mapped program (roster import)."""
    import pandas as pd

    df = pd.read_excel(path, header=None, engine="xlrd")
    rows = df.values.tolist()
    validate_matrix(rows)
    return parse_all(rows, school, rules, only_currently_attending)
