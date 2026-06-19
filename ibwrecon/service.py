"""Reconciliation orchestration (spec §2 data flow, §6, §9).

Ties the roster (SQLite), parsed QuickBooks payments and Advantage attendance
together via fuzzy matching, builds the 28-column rows, runs the formula engine
and handles month-to-month carry-forward.

This layer is still UI-independent: it takes already-parsed payment/attendance
objects and a Database, and returns ReconRow / MatchResult objects.
"""
from __future__ import annotations

from typing import Dict, List, Optional

from . import matching
from .database import Database
from .models import (
    AdvAttendance,
    MatchResult,
    QBPayment,
    ReconRow,
    Student,
)
from .reconciliation import compute_all


def prior_month(month: str) -> str:
    """'2026-05' -> '2026-04'."""
    year, mon = (int(x) for x in month.split("-"))
    mon -= 1
    if mon == 0:
        mon = 12
        year -= 1
    return f"{year:04d}-{mon:02d}"


def next_month(month: str) -> str:
    """'2026-05' -> '2026-06'."""
    year, mon = (int(x) for x in month.split("-"))
    mon += 1
    if mon == 13:
        mon = 1
        year += 1
    return f"{year:04d}-{mon:02d}"


def build_match_results(
    roster: List[Student],
    qb_payments: List[QBPayment],
    adv_attendance: List[AdvAttendance],
    aliases: Optional[dict] = None,
) -> List[MatchResult]:
    """One MatchResult per distinct source name across QB + Advantage.

    Sources appearing in both reports are merged into a single row labelled
    'Both'.  The review screen uses the bucket (green/amber/red) to drive
    colour-coding and which rows require user action.
    """
    aliases = aliases or {}
    by_norm: Dict[str, MatchResult] = {}

    def add(name: str, source: str) -> None:
        key = matching.normalize_name(name)
        existing = by_norm.get(key)
        if existing is None:
            by_norm[key] = matching.match_name(name, source, roster, aliases)
        elif existing.source != source and existing.source != "Both":
            existing.source = "Both"

    for pay in qb_payments:
        add(pay.name, "QB")
    for att in adv_attendance:
        add(att.name, "Advantage")

    return sorted(by_norm.values(), key=lambda m: matching.normalize_name(m.source_name))


def import_roster_from_advantage(
    db: Database,
    school: str,
    attendance: List[AdvAttendance],
    only_currently_attending: bool = False,
) -> Dict[str, dict]:
    """Add/refresh roster students from Advantage attendance (spec §7 / v0.0.2).

    A single Advantage upload covers every program at a school; this groups the
    extracted students by their mapped program and inserts new ones / updates
    the status of existing ones (matched by normalised name).  Tuition, kit and
    program hours are left untouched for existing students and defaulted for new
    ones (those come from QuickBooks / the roster editor, not Advantage).

    Returns {program: {"added": n, "updated": m, "skipped": k}}.
    """
    stats: Dict[str, dict] = {}
    roster_cache: Dict[str, Dict[str, Student]] = {}

    def roster_for(program: str) -> Dict[str, Student]:
        if program not in roster_cache:
            roster_cache[program] = {
                matching.normalize_name(s.name): s
                for s in db.get_students(school, program)
            }
        return roster_cache[program]

    for att in attendance:
        program = att.program
        bucket = stats.setdefault(program, {"added": 0, "updated": 0, "skipped": 0})

        if only_currently_attending and "attend" not in (att.status or "").lower():
            bucket["skipped"] += 1
            continue

        existing = roster_for(program)
        key = matching.normalize_name(att.name)
        if key in existing:
            student = existing[key]
            if att.status and student.status != att.status:
                student.status = att.status
                db.update_student(student)
            bucket["updated"] += 1
        else:
            new_student = Student(
                id=None,
                name=att.name,
                school=school,
                program=program,
                status=att.status or "Active",
            )
            new_id = db.add_student(new_student)
            new_student.id = new_id
            existing[key] = new_student
            bucket["added"] += 1

    return stats


def reconcile(
    db: Database,
    school: str,
    program: str,
    month: str,
    qb_payments: List[QBPayment],
    adv_attendance: List[AdvAttendance],
    overrides: Optional[Dict[str, int]] = None,
) -> List[ReconRow]:
    """Build and compute reconciliation rows for one school+program+month.

    `overrides` maps a normalised source name -> student id, supplying the
    user's confirmed matches from the review screen.  Source names that resolve
    to no roster student are ignored here (the UI requires reds to be resolved
    or added before this point).
    """
    overrides = overrides or {}
    roster = db.get_students(school, program)
    aliases = db.get_aliases()

    rows_by_id: Dict[int, ReconRow] = {}
    students_by_id: Dict[int, Student] = {s.id: s for s in roster}

    # Seed one row per roster student with carry-forward + manual values.
    for s in roster:
        monthly = db.get_monthly(s.id, month) or {}
        rows_by_id[s.id] = ReconRow(
            student_id=s.id,
            a_student=s.name,
            c_start_date=s.start_date,
            d_tuition=s.tuition or 0.0,
            e_kit=s.kit or 0.0,
            o_total_hours=s.program_hours or 0.0,
            status=s.status or "Active",
            h_prev_paid=monthly.get("prior_paid") or 0.0,
            p_prior_hours=monthly.get("prior_hours") or 0.0,
            k_prior_adj=monthly.get("prior_adj") or 0.0,
            g_extra_charge=monthly.get("extra_charge") or 0.0,
            y_ar_ledger=monthly.get("ar_ledger_pymt"),
        )

    def resolve(name: str) -> Optional[int]:
        norm = matching.normalize_name(name)
        if norm in overrides:
            return overrides[norm]
        student, score = matching.best_match(name, roster, aliases)
        if student and score >= matching.AUTO_MATCH_THRESHOLD:
            return student.id
        return None

    # Apply QB payments -> Col I.
    for pay in qb_payments:
        sid = resolve(pay.name)
        if sid in rows_by_id:
            rows_by_id[sid].i_current_paid = round(
                rows_by_id[sid].i_current_paid + pay.amount, 2
            )

    # Apply Advantage attendance -> Col Q (+ status carry).
    for att in adv_attendance:
        sid = resolve(att.name)
        if sid in rows_by_id:
            rows_by_id[sid].q_current_hours = round(
                rows_by_id[sid].q_current_hours + att.monthly_hours, 2
            )
            if att.status:
                rows_by_id[sid].status = att.status

    rows = list(rows_by_id.values())
    compute_all(rows)

    # Sort: active first, then completed/graduated, then dropped (spec §10).
    def sort_key(r: ReconRow):
        order = {"active": 0, "currently attending": 0}
        s = (r.status or "").lower()
        group = order.get(s, 1)
        if "drop" in s or "expel" in s:
            group = 2
        return (group, matching.normalize_name(r.a_student))

    rows.sort(key=sort_key)
    return rows


def save_month(db: Database, month: str, rows: List[ReconRow]) -> None:
    """Persist the editable + QB/ADV-derived values for the month."""
    for r in rows:
        if r.student_id is None:
            continue
        db.upsert_monthly(
            r.student_id,
            month,
            prior_paid=r.h_prev_paid,
            current_paid=r.i_current_paid,
            prior_hours=r.p_prior_hours,
            current_hours=r.q_current_hours,
            extra_charge=r.g_extra_charge,
            ar_ledger_pymt=(r.y_ar_ledger if isinstance(r.y_ar_ledger, (int, float)) else None),
            prior_adj=r.k_prior_adj,
        )


def finalize_month(db: Database, month: str, rows: List[ReconRow]) -> str:
    """Carry the current month forward into the next month (spec §9).

    Uses the computed rows so the carry-ins are exact:
        next H (prior_paid) = X  (= H + I)
        next P (prior_hours) = R (= P + Q)
        next K (prior_adj)   = L (= J - K)
    Returns the next month string.
    """
    save_month(db, month, rows)
    nxt = next_month(month)
    for r in rows:
        if r.student_id is None:
            continue
        carry_paid = r.x_pymts if isinstance(r.x_pymts, (int, float)) else 0.0
        carry_hours = r.r_total_hrs if isinstance(r.r_total_hrs, (int, float)) else 0.0
        carry_adj = r.l_new_adj if isinstance(r.l_new_adj, (int, float)) else 0.0
        db.upsert_monthly(
            r.student_id,
            nxt,
            prior_paid=round(carry_paid, 2),
            prior_hours=round(carry_hours, 2),
            prior_adj=round(carry_adj, 2),
        )
    db.set_meta("last_month", month)
    return nxt
