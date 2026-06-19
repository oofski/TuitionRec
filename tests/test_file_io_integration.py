"""End-to-end integration test exercising the real file readers.

Creates an actual QuickBooks .xlsx and a legacy Advantage .xls, parses them
through the real openpyxl / pandas+xlrd readers, reconciles against a roster and
writes the consolidated output workbook.
"""
import os

import openpyxl
import pytest

from ibwrecon.database import Database
from ibwrecon.excel_writer import write_workbook
from ibwrecon.models import Student
from ibwrecon.parsers import advantage, quickbooks
from ibwrecon.service import reconcile


def _write_qb_xlsx(path):
    wb = openpyxl.Workbook()
    ws = wb.active
    for _ in range(5):                      # 5 header rows (skipped)
        ws.append([None] * 7)
    ws.append([None, "Alva, Jonathan BARB", None, None, None, -500.0, "Milwaukee"])
    ws.append([None, "Alva, Jonathan BARB", None, None, None, -250.0, "Milwaukee"])
    ws.append([None, "Alva, Jonathan Barb - Return Check", None, None, None, 100.0, "Milwaukee"])
    ws.append([None, "Smith, Jane COS", None, None, None, -300.0, "Milwaukee"])  # other program
    ws.append(["Total for Accounts Receivable", None, None, None, None, -9999.0, None])
    wb.save(path)


def _write_adv_xls(path):
    xlwt = pytest.importorskip("xlwt")
    book = xlwt.Workbook()
    sheet = book.add_sheet("Attendance")
    for r in range(10):                     # 10 header rows (skipped)
        sheet.write(r, 0, "")
    sheet.write(10, 1, "Program Version: Barbering 2014")
    sheet.write(11, 0, 2001)
    sheet.write(11, 1, "Alva, Jonathan")
    sheet.write(11, 2, "Currently Attending")
    sheet.write(11, 3, 100.0)               # Col D (index 3) this-month hours
    sheet.write(11, 9, 300.0)               # Col J (index 9) cumulative
    sheet.write(12, 0, "Total")             # subtotal row -> skipped
    book.save(path)


def test_full_pipeline(tmp_path):
    qb_path = os.path.join(tmp_path, "qb.xlsx")
    adv_path = os.path.join(tmp_path, "adv.xls")
    _write_qb_xlsx(qb_path)
    _write_adv_xls(adv_path)

    # Real readers.
    payments = quickbooks.read_file(qb_path, "Milwaukee", "Barbering")
    assert len(payments) == 1
    assert payments[0].amount == 650.0      # -500 -250 +100 -> +650

    attendance = advantage.read_file(adv_path, "Milwaukee", "Barbering")
    assert len(attendance) == 1
    assert attendance[0].monthly_hours == 100.0

    # Roster + reconcile.
    db = Database(os.path.join(tmp_path, "io.db"))
    sid = db.add_student(Student(None, "Alva, Jonathan", "Milwaukee", "Barbering",
                                 tuition=10000, kit=500, program_hours=1000))
    db.upsert_monthly(sid, "2026-05", prior_paid=2000, prior_hours=200, ar_ledger_pymt=500.0)
    rows = reconcile(db, "Milwaukee", "Barbering", "2026-05", payments, attendance)
    assert rows[0].i_current_paid == 650.0
    assert rows[0].q_current_hours == 100.0

    # Output workbook.
    out = os.path.join(tmp_path, "out.xlsx")
    write_workbook(out, "2026-05", [("Milwaukee", "Barbering", rows)])
    assert os.path.exists(out)
    wb = openpyxl.load_workbook(out)
    assert "IBW-Barbering" in wb.sheetnames
    db.close()
