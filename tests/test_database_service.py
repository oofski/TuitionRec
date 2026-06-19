"""Tests for the SQLite layer and the reconciliation service (spec §6, §9)."""
import os

from ibwrecon.database import Database
from ibwrecon.models import AdvAttendance, QBPayment, Student
from ibwrecon.service import (
    build_match_results,
    finalize_month,
    next_month,
    prior_month,
    reconcile,
)


def _db(tmp_path) -> Database:
    return Database(os.path.join(tmp_path, "test.db"))


def test_month_helpers():
    assert prior_month("2026-01") == "2025-12"
    assert next_month("2026-12") == "2027-01"
    assert next_month("2026-05") == "2026-06"


def test_seed_program_version_map(tmp_path):
    db = _db(tmp_path)
    rules = db.program_version_rules()
    assert ("Cosmetology", "cosmetology") in rules
    assert any(p == "Barbering" for p, _ in rules)
    db.close()


def test_student_crud_and_aliases(tmp_path):
    db = _db(tmp_path)
    sid = db.add_student(Student(None, "Alva, Jonathan", "Milwaukee", "Barbering",
                                 tuition=10000, kit=500, program_hours=1000))
    assert sid
    students = db.get_students("Milwaukee", "Barbering")
    assert len(students) == 1
    s = students[0]
    s.tuition = 12000
    db.update_student(s)
    assert db.get_student(sid).tuition == 12000

    db.add_alias("Alva, Jonathan", "Alva,Jonathan", "Advantage")
    aliases = db.get_aliases()
    assert aliases["alva jonathan"] == "alva jonathan"
    db.close()


def test_baseline_flag(tmp_path):
    db = _db(tmp_path)
    assert not db.has_baseline()
    db.mark_baseline_loaded()
    assert db.has_baseline()
    db.close()


def test_reconcile_end_to_end(tmp_path):
    db = _db(tmp_path)
    sid = db.add_student(Student(None, "Alva, Jonathan", "Milwaukee", "Barbering",
                                 tuition=10000, kit=500, program_hours=1000,
                                 start_date="01/01/2026"))
    month = "2026-05"
    # Seed carry-forward + manual values for the month.
    db.upsert_monthly(sid, month, prior_paid=2000, prior_hours=200,
                      extra_charge=0, ar_ledger_pymt=500.0, prior_adj=0)

    qb = [QBPayment(name="Alva,Jonathan", school="Milwaukee", program="Barbering",
                    amount=1000.0, raw_sum=-1000.0, txn_count=2)]
    adv = [AdvAttendance(student_id="1", name="Alva, Jonathan", school="Milwaukee",
                         program="Barbering", status="Currently Attending",
                         monthly_hours=100.0, cumulative_hours=300.0)]

    rows = reconcile(db, "Milwaukee", "Barbering", month, qb, adv)
    assert len(rows) == 1
    r = rows[0]
    assert r.i_current_paid == 1000.0     # matched from QB (fuzzy, no-space)
    assert r.q_current_hours == 100.0     # matched from Advantage
    assert r.h_prev_paid == 2000.0        # carry-in
    assert r.p_prior_hours == 200.0
    assert r.f_total == 10500.0
    assert r.x_pymts == 3000.0
    db.close()


def test_match_results_merges_both_sources(tmp_path):
    db = _db(tmp_path)
    db.add_student(Student(None, "Alva, Jonathan", "Milwaukee", "Barbering"))
    roster = db.get_students()
    qb = [QBPayment("Alva, Jonathan", "Milwaukee", "Barbering", 100, -100, 1)]
    adv = [AdvAttendance("1", "Alva,Jonathan", "Milwaukee", "Barbering", "Active", 10, 10)]
    results = build_match_results(roster, qb, adv)
    assert len(results) == 1
    assert results[0].source == "Both"
    assert results[0].bucket == "green"
    db.close()


def test_finalize_month_carries_forward(tmp_path):
    db = _db(tmp_path)
    sid = db.add_student(Student(None, "Alva, Jonathan", "Milwaukee", "Barbering",
                                 tuition=10000, kit=500, program_hours=1000))
    month = "2026-05"
    db.upsert_monthly(sid, month, prior_paid=2000, prior_hours=200, ar_ledger_pymt=0.0)
    qb = [QBPayment("Alva, Jonathan", "Milwaukee", "Barbering", 1000, -1000, 1)]
    adv = [AdvAttendance("1", "Alva, Jonathan", "Milwaukee", "Barbering", "Active", 100, 300)]
    rows = reconcile(db, "Milwaukee", "Barbering", month, qb, adv)

    nxt = finalize_month(db, month, rows)
    assert nxt == "2026-06"
    carried = db.get_monthly(sid, nxt)
    # next H = X = H + I = 3000 ; next P = R = P + Q = 300
    assert carried["prior_paid"] == 3000.0
    assert carried["prior_hours"] == 300.0
    db.close()
