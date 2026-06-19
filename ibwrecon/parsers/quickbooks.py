"""QuickBooks transaction report parser (spec §3.1, §6.1, §11).

The QB export is a custom A/R — Tuition report (.xlsx).  Each row carries a
student memo ('Last, First PROGRAMCODE'), an amount (negative = payment
received, positive = refund/returned check) and a Class (school) value.

Parsing is split in two so the logic is testable without a real file:
  * `parse_rows`  -> works on an iterable of row tuples.
  * `read_file`   -> reads an .xlsx with openpyxl and delegates to `parse_rows`.
"""
from __future__ import annotations

import re
from typing import Dict, Iterable, List, Optional, Sequence, Tuple

from .. import config
from ..matching import normalize_name
from ..models import QBPayment

# Column indexes within the QB report (spec §3.1).
COL_MEMO = 1      # Column B (index 1) — Account / Student memo
COL_DATE = 2      # Column C
COL_TYPE = 3      # Column D — Transaction Type
COL_DESC = 4      # Column E — Memo / Description (same as B in most rows)
COL_AMOUNT = 5    # Column F — Amount
COL_CLASS = 6     # Column G — Class (school location)

DATA_START_ROW = 5  # 0-based; data starts at spreadsheet row 6 (spec §6.1)

# Trailing descriptors appended to a memo on refund/returned-check rows, e.g.
# 'Nagler, Monica Barb - Return Check'.  We strip from the ' - ' onward so the
# row still nets against the student's payments under the same name.
_DESC_SPLIT_RE = re.compile(r"\s+-\s+")

_TOTAL_PREFIXES = ("total for", "total")


class QBValidationError(ValueError):
    """Raised when an uploaded file does not look like a QB report."""


def _to_float(value) -> Optional[float]:
    if value is None:
        return None
    if isinstance(value, (int, float)):
        return float(value)
    if isinstance(value, str):
        s = value.strip().replace("$", "").replace(",", "")
        if s == "":
            return None
        # Accounting-style parentheses denote negatives.
        neg = s.startswith("(") and s.endswith(")")
        if neg:
            s = s[1:-1]
        try:
            f = float(s)
            return -f if neg else f
        except ValueError:
            return None
    return None


def split_name_and_code(memo: str) -> Tuple[Optional[str], Optional[str]]:
    """Split a QB memo into (student_name, program_code).

    'Alva, Jonathan BARB'                 -> ('Alva, Jonathan', 'BARB')
    'Nagler, Monica Barb - Return Check'  -> ('Nagler, Monica', 'BARB')
    'BARB' / 'drop'                       -> (None, 'BARB' / 'DROP')  (no name)
    """
    if memo is None:
        return None, None
    text = str(memo).strip()
    if text == "":
        return None, None

    # Drop any trailing ' - Return Check' style descriptor before tokenising.
    text = _DESC_SPLIT_RE.split(text)[0].strip()
    tokens = text.split()
    if not tokens:
        return None, None

    code = tokens[-1].upper()
    name = text[: text.rfind(tokens[-1])].strip()

    # Memo that is only a program code / 'drop' -> no student name.
    if name == "":
        return None, code
    return name, code


def parse_rows(
    rows: Iterable[Sequence],
    school: str,
    program: str,
) -> List[QBPayment]:
    """Aggregate QB payment rows for one school+program.

    Returns one `QBPayment` per student, with `amount` = the positive payment
    figure for Col I (the signed net is negated so payments are positive).
    """
    qb_class = config.SCHOOLS.get(school, {}).get("qb_class", school)
    # name -> [display_name, signed_sum, count]
    grouped: Dict[str, List] = {}

    for idx, row in enumerate(rows):
        if idx < DATA_START_ROW:
            continue
        if row is None or len(row) <= COL_AMOUNT:
            continue

        memo = row[COL_MEMO] if len(row) > COL_MEMO else None
        amount = _to_float(row[COL_AMOUNT]) if len(row) > COL_AMOUNT else None
        klass = row[COL_CLASS] if len(row) > COL_CLASS else None

        memo_str = "" if memo is None else str(memo).strip()

        # Stop at the summary rows at the bottom of the report. The label may
        # appear in either the memo column (B) or the first column (A), so check
        # both before skipping otherwise-blank rows.
        first_cell = str(row[0]).strip().lower() if len(row) > 0 and row[0] is not None else ""
        if memo_str.lower().startswith(_TOTAL_PREFIXES) or first_cell.startswith(_TOTAL_PREFIXES):
            break

        if memo_str == "":
            continue
        if amount is None:
            continue

        name, code = split_name_and_code(memo_str)
        # Skip program-code-only / drop adjustment rows (no student name).
        if name is None:
            continue
        if code in config.QB_EXCLUDE_TOKENS:
            continue

        # Filter by selected program (cross-program payments excluded, spec §11).
        mapped_program = config.QB_PROGRAM_CODES.get(code)
        if mapped_program != program:
            continue

        # Filter by school via the Class column when present.
        if klass is not None and str(klass).strip() != "":
            if normalize_name(str(klass)) != normalize_name(qb_class):
                continue

        key = normalize_name(name)
        if key not in grouped:
            grouped[key] = [name, 0.0, 0]
        grouped[key][1] += amount
        grouped[key][2] += 1

    payments: List[QBPayment] = []
    for display_name, signed_sum, count in grouped.values():
        payments.append(
            QBPayment(
                name=display_name,
                school=school,
                program=program,
                amount=round(-signed_sum, 2),  # negate: payments -> positive
                raw_sum=round(signed_sum, 2),
                txn_count=count,
            )
        )
    payments.sort(key=lambda p: normalize_name(p.name))
    return payments


def validate_workbook_rows(rows: Sequence[Sequence]) -> None:
    """Lightweight structural check for a QB upload (spec §7 screen 3).

    Confirms the file has a Class column populated and numeric amounts.  Raises
    QBValidationError with a user-facing message otherwise.
    """
    has_amount = False
    has_class = False
    for idx, row in enumerate(rows):
        if idx < DATA_START_ROW or row is None:
            continue
        if len(row) > COL_AMOUNT and _to_float(row[COL_AMOUNT]) is not None:
            has_amount = True
        if len(row) > COL_CLASS and row[COL_CLASS] not in (None, ""):
            has_class = True
        if has_amount and has_class:
            return
    if not has_class:
        raise QBValidationError(
            "This file does not contain a Class column — is this the Advantage "
            "file? Please upload the QuickBooks report here."
        )
    if not has_amount:
        raise QBValidationError(
            "No numeric amounts found in the Amount column — this does not look "
            "like a QuickBooks transaction report."
        )


def read_file(path: str, school: str, program: str) -> List[QBPayment]:
    """Read a QB .xlsx with openpyxl and parse payments for school+program."""
    import openpyxl

    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    try:
        ws = wb.active
        rows = [list(r) for r in ws.iter_rows(values_only=True)]
    finally:
        wb.close()
    validate_workbook_rows(rows)
    return parse_rows(rows, school, program)
