"""Plain data structures shared across the core logic and the UI."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional, Union

from . import config

# A calculated cell is either a number or the CHECK_Y sentinel string.
Cell = Union[float, int, str, None]


@dataclass
class Student:
    """A roster entry (mirrors the `students` SQLite table)."""

    id: Optional[int]
    name: str
    school: str
    program: str
    tuition: float = 0.0
    kit: float = 0.0
    start_date: Optional[str] = None
    program_hours: float = config.DEFAULT_PROGRAM_HOURS
    status: str = "Active"


@dataclass
class QBPayment:
    """Aggregated QuickBooks payment for one student (Col I source)."""

    name: str            # student name as parsed from the QB memo
    school: str
    program: str
    amount: float        # Col I = positive payment (sum of QB rows, sign-flipped)
    raw_sum: float       # signed net of all QB amounts (negative = paid)
    txn_count: int = 0


@dataclass
class AdvAttendance:
    """Aggregated Advantage attendance for one student (Col Q source)."""

    student_id: Optional[str]
    name: str            # student name as parsed from the Advantage row
    school: str
    program: str
    status: str
    monthly_hours: float       # Col D (index 3) -> Col Q
    cumulative_hours: float    # Col J (index 9) -> cross-check Col R
    program_version: str = ""


# Match confidence buckets used by the name-match review screen.
MATCH_GREEN = "green"   # confidence >= 85: auto-matched
MATCH_AMBER = "amber"   # 60-84: needs confirmation
MATCH_RED = "red"       # < 60: unmatched


@dataclass
class MatchResult:
    """One row on the Name Match Review screen."""

    source_name: str           # name as it appeared in QB / Advantage
    source: str                # 'QB' or 'Advantage' (or 'Both')
    matched_student: Optional[Student]
    score: float
    bucket: str                # MATCH_GREEN / MATCH_AMBER / MATCH_RED
    confirmed: bool = False


@dataclass
class ReconRow:
    """A fully computed 28-column reconciliation row for one student.

    Calculated fields default to None and are filled in by
    `reconciliation.compute_row`.  Values that cannot be computed because the
    A/R Ledger payment (Col Y) is missing hold the CHECK_Y sentinel string.
    """

    # Identity / inputs ---------------------------------------------------- #
    student_id: Optional[int] = None
    a_student: str = ""                       # A
    b_lda: Optional[str] = None               # B (manual)
    c_start_date: Optional[str] = None        # C
    d_tuition: float = 0.0                     # D
    e_kit: float = 0.0                         # E
    g_extra_charge: float = 0.0               # G (manual)
    h_prev_paid: float = 0.0                  # H (carry)
    i_current_paid: float = 0.0               # I (QB)
    k_prior_adj: float = 0.0                  # K (carry)
    o_total_hours: float = 0.0               # O
    p_prior_hours: float = 0.0               # P (carry)
    q_current_hours: float = 0.0             # Q (ADV)
    y_ar_ledger: Cell = None                  # Y (manual; None = blank)
    status: str = "Active"

    # Calculated ----------------------------------------------------------- #
    f_total: Cell = None                      # F
    j_adj_tuition: Cell = None                # J
    l_new_adj: Cell = None                    # L
    m_ar: Cell = None                         # M
    n_ar_adv: Cell = None                     # N
    r_total_hrs: Cell = None                  # R
    s_prior_hrs: Cell = None                  # S (dup of P)
    t_max_hrs: Cell = None                    # T (dup of O)
    u_remain_hrs: Cell = None                 # U
    v_pct_unearned: Cell = None               # V
    w_unearned_adv: Cell = None               # W
    x_pymts: Cell = None                      # X
    z_variance: Cell = None                   # Z
    aa_per_hour: Cell = None                  # AA
    ab_do_opposite: Cell = None               # AB

    def to_cells(self) -> list:
        """Return the 28 cell values in column order (A..AB)."""
        return [
            self.a_student,        # A
            self.b_lda,            # B
            self.c_start_date,     # C
            self.d_tuition,        # D
            self.e_kit,            # E
            self.f_total,          # F
            self.g_extra_charge,   # G
            self.h_prev_paid,      # H
            self.i_current_paid,   # I
            self.j_adj_tuition,    # J
            self.k_prior_adj,      # K
            self.l_new_adj,        # L
            self.m_ar,             # M
            self.n_ar_adv,         # N
            self.o_total_hours,    # O
            self.p_prior_hours,    # P
            self.q_current_hours,  # Q
            self.r_total_hrs,      # R
            self.s_prior_hrs,      # S
            self.t_max_hrs,        # T
            self.u_remain_hrs,     # U
            self.v_pct_unearned,   # V
            self.w_unearned_adv,   # W
            self.x_pymts,          # X
            self.y_ar_ledger,      # Y
            self.z_variance,       # Z
            self.aa_per_hour,      # AA
            self.ab_do_opposite,   # AB
        ]

    @property
    def has_issue(self) -> bool:
        return self.z_variance == config.CHECK_Y or self.ab_do_opposite == config.CHECK_Y
