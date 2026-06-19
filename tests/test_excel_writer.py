"""Tests for the Excel output writer (spec §10)."""
import os

import openpyxl

from ibwrecon import config
from ibwrecon.excel_writer import default_filename, sheet_name, write_workbook
from ibwrecon.models import ReconRow
from ibwrecon.reconciliation import compute_row


def test_sheet_name_and_filename():
    assert sheet_name("Milwaukee", "Barbering") == "IBW-Barbering"
    assert sheet_name("Madison", "Cosmetology") == "AIM-Cosmetology"
    assert default_filename("2026-05") == "IBW_Reconciliation_2026-05.xlsx"


def _row(name, ledger=500.0):
    return compute_row(ReconRow(
        a_student=name, d_tuition=10000.0, e_kit=500.0, h_prev_paid=2000.0,
        i_current_paid=1000.0, o_total_hours=1000.0, p_prior_hours=200.0,
        q_current_hours=100.0, y_ar_ledger=ledger,
    ))


def test_write_workbook_structure(tmp_path):
    path = os.path.join(tmp_path, default_filename("2026-05"))
    rows = [_row("Alva, Jonathan"), _row("Nagler, Monica", ledger="   ")]
    write_workbook(path, "2026-05", [("Milwaukee", "Barbering", rows)])

    assert os.path.exists(path)
    wb = openpyxl.load_workbook(path)
    assert "IBW-Barbering" in wb.sheetnames
    ws = wb["IBW-Barbering"]

    # Row 1 title, row 2 month, row 3 headers.
    assert "Barbering" in str(ws.cell(row=1, column=1).value)
    assert ws.cell(row=2, column=1).value == "May 2026"
    assert ws.cell(row=3, column=1).value == "Student"
    assert ws.cell(row=3, column=len(config.COLUMNS)).value == "Do Opposite"

    # Header row frozen.
    assert ws.freeze_panes == "A4"

    # CHECK Y string appears for the row with a blank ledger (Cols Z and AB).
    z_col = config.COLUMN_LETTERS.index("Z") + 1
    values = [ws.cell(row=r, column=z_col).value for r in range(4, 7)]
    assert config.CHECK_Y in values

    # A totals row exists with the TOTAL label.
    last_row = ws.max_row
    assert ws.cell(row=last_row, column=1).value == "TOTAL"


def test_sheet_ordering(tmp_path):
    path = os.path.join(tmp_path, "out.xlsx")
    rows = [_row("X")]
    write_workbook(path, "2026-05", [
        ("Madison", "Cosmetology", rows),
        ("Milwaukee", "Cosmetology", rows),
        ("Milwaukee", "Barbering", rows),
    ])
    wb = openpyxl.load_workbook(path)
    # IBW first (alpha by program), then AIM.
    assert wb.sheetnames == ["IBW-Barbering", "IBW-Cosmetology", "AIM-Cosmetology"]
