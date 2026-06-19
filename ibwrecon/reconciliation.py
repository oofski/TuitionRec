"""The reconciliation formula engine (spec §5, §6.4, §11).

Computes all calculated columns (F, J, L, M, N, R, S, T, U, V, W, X, Z, AA, AB)
for a `ReconRow`, applying the division-by-zero guards, the Col Y validation
rule and the rounding / near-zero rules.

All public functions are pure (no I/O) so they are trivially unit-testable.
"""
from __future__ import annotations

import math
from typing import List, Optional

from . import config
from .models import Cell, ReconRow

# Near-zero threshold below which a calculated value is snapped to 0.0 to remove
# floating-point artifacts like -3.6379e-13 (spec §10 / §11).
NEAR_ZERO = 0.005


def clean_round(value: float, ndigits: int = 2) -> float:
    """Round to `ndigits` and snap near-zero results to 0.0."""
    rounded = round(value, ndigits)
    if abs(rounded) < NEAR_ZERO:
        return 0.0
    return rounded


def is_number(value: Cell) -> bool:
    """True if `value` is a usable real number (not None / NaN / string)."""
    if value is None or isinstance(value, bool):
        return False
    if isinstance(value, str):
        return False
    try:
        return not math.isnan(float(value))
    except (TypeError, ValueError):
        return False


def coerce_ledger(value) -> Cell:
    """Normalise a raw Col Y (A/R Ledger Pymt) value.

    Blank, whitespace-only or non-numeric input becomes None so downstream
    formulas emit CHECK_Y instead of crashing (the Robinson #VALUE! bug).
    """
    if value is None:
        return None
    if isinstance(value, str):
        stripped = value.strip()
        if stripped == "":
            return None
        try:
            return float(stripped.replace("$", "").replace(",", ""))
        except ValueError:
            return None
    if is_number(value):
        return float(value)
    return None


def adjustment_tuition(d_tuition: float, o_hours: float, r_total_hrs: float) -> float:
    """Col J — 3-tier Return-of-TitleIV style tuition adjustment.

    Based on total hours R against the program length O (spec §6.4):
        R < 450        -> -(D/O) * (O - R)
        450 <= R < 900 -> -(D/O) * (O - 450) / 2
        R >= 900       -> 0
    Guarded so O <= 0 yields 0 (no division by zero).
    """
    if o_hours is None or o_hours <= 0:
        return 0.0
    if r_total_hrs < 450:
        return clean_round(-(d_tuition / o_hours) * (o_hours - r_total_hrs), 2)
    if r_total_hrs < 900:
        return clean_round(-(d_tuition / o_hours) * (o_hours - 450) / 2, 2)
    return 0.0


def compute_row(row: ReconRow) -> ReconRow:
    """Populate every calculated column on `row` in dependency order.

    Mutates and returns the same `ReconRow`.
    """
    d = float(row.d_tuition or 0.0)
    e = float(row.e_kit or 0.0)
    g = float(row.g_extra_charge or 0.0)
    h = float(row.h_prev_paid or 0.0)
    i = float(row.i_current_paid or 0.0)
    k = float(row.k_prior_adj or 0.0)
    o = float(row.o_total_hours or 0.0)
    p = float(row.p_prior_hours or 0.0)
    q = float(row.q_current_hours or 0.0)

    # F = D + E
    row.f_total = clean_round(d + e, 2)

    # R = P + Q   (computed before J because J depends on total hours)
    row.r_total_hrs = clean_round(p + q, 2)

    # J = tiered tuition adjustment
    row.j_adj_tuition = adjustment_tuition(d, o, row.r_total_hrs)

    # L = J - K
    row.l_new_adj = clean_round(row.j_adj_tuition - k, 2)

    # M = F - H - I + G   (A/R: what the student still owes)
    row.m_ar = clean_round(row.f_total - h - i + g, 2)

    # N = M + J
    row.n_ar_adv = clean_round(row.m_ar + row.j_adj_tuition, 2)

    # S = P (duplicate), T = O (duplicate)
    row.s_prior_hrs = clean_round(p, 2)
    row.t_max_hrs = clean_round(o, 2)

    # U = O - P - Q (remaining hours)
    row.u_remain_hrs = clean_round(o - p - q, 2)

    # V = U / O (percent unearned) — guard O > 0
    row.v_pct_unearned = round(row.u_remain_hrs / o, 4) if o > 0 else 0.0

    # W = (U / O) * (D + J) (unearned revenue) — guard O > 0
    if o > 0:
        row.w_unearned_adv = clean_round((row.u_remain_hrs / o) * (d + row.j_adj_tuition), 2)
    else:
        row.w_unearned_adv = 0.0

    # X = H + I (payments to date; feeds next month's Col H)
    row.x_pymts = clean_round(h + i, 2)

    # AA = D / O ($ per clock hour) — guard O > 0
    row.aa_per_hour = round(d / o, 4) if o > 0 else 0.0

    # Z = Y - W   (variance) — requires a valid numeric Col Y
    y = coerce_ledger(row.y_ar_ledger)
    row.y_ar_ledger = y  # store the normalised value back
    if is_number(y) and is_number(row.w_unearned_adv):
        row.z_variance = clean_round(float(y) - float(row.w_unearned_adv), 2)
    else:
        row.z_variance = config.CHECK_Y

    # AB = Z / AA   (variance expressed in hours) — guard AA != 0 and Z numeric
    if is_number(row.z_variance) and is_number(row.aa_per_hour) and row.aa_per_hour != 0:
        row.ab_do_opposite = clean_round(float(row.z_variance) / float(row.aa_per_hour), 2)
    else:
        row.ab_do_opposite = config.CHECK_Y

    return row


def compute_all(rows: List[ReconRow]) -> List[ReconRow]:
    """Compute every row in `rows` (in place) and return the list."""
    for row in rows:
        compute_row(row)
    return rows


def totals_row(rows: List[ReconRow]) -> List[Cell]:
    """Build the pinned 'Totals' row: SUM of each numeric column (spec §7/§10).

    Text/date columns and the CHECK_Y sentinel are skipped.  Computed in Python
    rather than as Excel formulas.
    """
    sums: List[Cell] = [None] * len(config.COLUMN_LETTERS)
    # Columns we never sum (identity / per-row metadata / percentages / rates).
    skip_letters = {"A", "B", "C", "V", "AA"}
    cell_matrix = [r.to_cells() for r in rows]
    for col_idx, letter in enumerate(config.COLUMN_LETTERS):
        if letter in skip_letters:
            continue
        total = 0.0
        found = False
        for cells in cell_matrix:
            val = cells[col_idx]
            if is_number(val):
                total += float(val)
                found = True
        if found:
            sums[col_idx] = clean_round(total, 2)
    if sums:
        sums[0] = "TOTAL"
    return sums
