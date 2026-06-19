"""Consolidated Excel output writer (spec §10).

Produces IBW_Reconciliation_[YYYY-MM].xlsx with one sheet per school+program.
All values are written as static numbers (never Excel formulas); calculation
errors (CHECK_Y) are written as red text; numeric columns are formatted per the
spec and the header row is frozen.
"""
from __future__ import annotations

import calendar
from datetime import datetime
from typing import Dict, List, Optional, Tuple

from . import config
from .models import ReconRow
from .reconciliation import is_number, totals_row

# Styling constants.
_HEADER_FILL = "FF1F3864"   # dark blue
_HEADER_FONT = "FFFFFFFF"   # white
_ERROR_FONT = "FFFF0000"    # red
_TITLE_SIZE = 14
_MIN_COL_WIDTH = 10


def _month_label(month: str) -> str:
    """'2026-05' -> 'May 2026'."""
    try:
        year, mon = (int(x) for x in month.split("-"))
        return f"{calendar.month_name[mon]} {year}"
    except Exception:
        return month


def sheet_name(school: str, program: str) -> str:
    """e.g. ('Milwaukee', 'Barbering') -> 'IBW-Barbering' (<=31 chars)."""
    code = config.SCHOOLS.get(school, {}).get("code", school)
    name = f"{code}-{program}"
    return name[:31]


def _school_order(school: str) -> int:
    order = {"Milwaukee": 0, "Madison": 1, "Chicago": 2}
    return order.get(school, 9)


def write_workbook(
    path: str,
    month: str,
    sheets: List[Tuple[str, str, List[ReconRow]]],
) -> str:
    """Write the consolidated workbook.

    `sheets` is a list of (school, program, rows).  Sheets are ordered IBW,
    then AIM, then Chicago; alphabetical by program within each school.
    Returns the path written.
    """
    import openpyxl
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter

    wb = openpyxl.Workbook()
    wb.remove(wb.active)  # drop default sheet

    header_fill = PatternFill("solid", fgColor=_HEADER_FILL)
    header_font = Font(bold=True, color=_HEADER_FONT)
    title_font = Font(bold=True, size=_TITLE_SIZE)
    error_font = Font(color=_ERROR_FONT, bold=True)
    bold_font = Font(bold=True)
    center = Alignment(horizontal="center")

    ordered = sorted(sheets, key=lambda s: (_school_order(s[0]), s[1].lower()))

    for school, program, rows in ordered:
        ws = wb.create_sheet(title=sheet_name(school, program))
        ncols = len(config.COLUMN_LETTERS)

        # Row 1: merged school + program title.
        ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=ncols)
        title_cell = ws.cell(row=1, column=1, value=f"{school} — {program}")
        title_cell.font = title_font
        title_cell.alignment = center

        # Row 2: month + year.
        ws.merge_cells(start_row=2, start_column=1, end_row=2, end_column=ncols)
        month_cell = ws.cell(row=2, column=1, value=_month_label(month))
        month_cell.alignment = center

        # Row 3: column headers.
        for col_idx, (letter, name, _kind) in enumerate(config.COLUMNS, start=1):
            cell = ws.cell(row=3, column=col_idx, value=name)
            cell.fill = header_fill
            cell.font = header_font
            cell.alignment = center

        # Rows 4+: one per student.
        max_len = [len(n) for n in config.COLUMN_NAMES]
        excel_row = 4
        for r in rows:
            _write_row(ws, excel_row, r.to_cells(), error_font, max_len)
            excel_row += 1

        # Totals row.
        totals = totals_row(rows)
        _write_row(ws, excel_row, totals, error_font, max_len, bold=bold_font)

        # Column widths + number formats.
        for col_idx, (letter, name, kind) in enumerate(config.COLUMNS, start=1):
            col_letter = get_column_letter(col_idx)
            ws.column_dimensions[col_letter].width = max(_MIN_COL_WIDTH, max_len[col_idx - 1] + 2)

        _apply_formats(ws, first_data_row=4, last_row=excel_row)

        # Freeze the header row (row 3) so headers stay visible while scrolling.
        ws.freeze_panes = "A4"

    wb.save(path)
    return path


def _write_row(ws, excel_row, cells, error_font, max_len, bold=None) -> None:
    for col_idx, value in enumerate(cells, start=1):
        if value == config.CHECK_Y:
            cell = ws.cell(row=excel_row, column=col_idx, value=config.CHECK_Y)
            cell.font = error_font
        else:
            cell = ws.cell(row=excel_row, column=col_idx, value=value)
            if bold is not None:
                cell.font = bold
        # Track widest content for auto-fit.
        text = "" if value is None else str(value)
        if len(text) > max_len[col_idx - 1]:
            max_len[col_idx - 1] = len(text)


def _apply_formats(ws, first_data_row, last_row) -> None:
    """Apply per-column number formats to all data + totals rows."""
    for col_idx, (letter, name, kind) in enumerate(config.COLUMNS, start=1):
        fmt = config.NUMBER_FORMATS.get(kind)
        if not fmt or kind == "text":
            continue
        for excel_row in range(first_data_row, last_row + 1):
            cell = ws.cell(row=excel_row, column=col_idx)
            if cell.value is None or cell.value == config.CHECK_Y:
                continue
            if kind in ("dollar", "hours", "percent") and not is_number(cell.value):
                continue
            cell.number_format = fmt


def default_filename(month: str) -> str:
    return f"IBW_Reconciliation_{month}.xlsx"
