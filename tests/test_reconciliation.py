"""Tests for the reconciliation formula engine (spec §5, §6.4, §11)."""
import math

from ibwrecon import config
from ibwrecon.models import ReconRow
from ibwrecon.reconciliation import (
    adjustment_tuition,
    clean_round,
    compute_row,
    coerce_ledger,
    is_number,
    totals_row,
)


def test_clean_round_snaps_near_zero():
    assert clean_round(-3.6379e-13) == 0.0
    assert clean_round(0.004) == 0.0
    assert clean_round(0.006) == 0.01
    assert clean_round(1234.5678) == 1234.57


def test_is_number():
    assert is_number(3)
    assert is_number(3.5)
    assert not is_number(None)
    assert not is_number("x")
    assert not is_number(True)        # bool is not a usable amount
    assert not is_number(float("nan"))


def test_coerce_ledger_handles_blank_and_currency():
    assert coerce_ledger(None) is None
    assert coerce_ledger("   ") is None
    assert coerce_ledger("") is None
    assert coerce_ledger("$1,234.50") == 1234.50
    assert coerce_ledger(100) == 100.0
    assert coerce_ledger("abc") is None


def test_adjustment_tuition_three_tiers():
    d, o = 10000.0, 1000.0
    # R < 450: -(D/O)*(O-R)
    assert adjustment_tuition(d, o, 100) == clean_round(-(d / o) * (o - 100), 2)
    # 450 <= R < 900: -(D/O)*(O-450)/2
    assert adjustment_tuition(d, o, 600) == clean_round(-(d / o) * (o - 450) / 2, 2)
    # R >= 900: 0
    assert adjustment_tuition(d, o, 950) == 0.0
    # O <= 0 guard
    assert adjustment_tuition(d, 0, 100) == 0.0


def _basic_row(**kw) -> ReconRow:
    base = dict(
        a_student="Test, Student",
        d_tuition=10000.0,
        e_kit=500.0,
        g_extra_charge=0.0,
        h_prev_paid=2000.0,
        i_current_paid=1000.0,
        k_prior_adj=0.0,
        o_total_hours=1000.0,
        p_prior_hours=200.0,
        q_current_hours=100.0,
        y_ar_ledger=500.0,
    )
    base.update(kw)
    return ReconRow(**base)


def test_compute_row_core_formulas():
    r = compute_row(_basic_row())
    assert r.f_total == 10500.0                      # D + E
    assert r.r_total_hrs == 300.0                     # P + Q
    assert r.x_pymts == 3000.0                        # H + I
    # M = F - H - I + G
    assert r.m_ar == clean_round(10500 - 2000 - 1000 + 0, 2)
    # N = M + J
    assert r.n_ar_adv == clean_round(r.m_ar + r.j_adj_tuition, 2)
    # U = O - P - Q
    assert r.u_remain_hrs == 700.0
    # S dup of P, T dup of O
    assert r.s_prior_hrs == 200.0
    assert r.t_max_hrs == 1000.0
    # V = U / O
    assert r.v_pct_unearned == round(700 / 1000, 4)
    # AA = D / O
    assert r.aa_per_hour == round(10000 / 1000, 4)
    # Z = Y - W, AB = Z / AA (both numeric here)
    assert is_number(r.z_variance)
    assert is_number(r.ab_do_opposite)


def test_missing_ledger_yields_check_y():
    r = compute_row(_basic_row(y_ar_ledger="   "))
    assert r.z_variance == config.CHECK_Y
    assert r.ab_do_opposite == config.CHECK_Y
    assert r.has_issue


def test_zero_program_hours_no_division_error():
    r = compute_row(_basic_row(o_total_hours=0.0))
    assert r.j_adj_tuition == 0.0
    assert r.v_pct_unearned == 0.0
    assert r.w_unearned_adv == 0.0
    assert r.aa_per_hour == 0.0
    # AA == 0 -> AB cannot be computed
    assert r.ab_do_opposite == config.CHECK_Y


def test_totals_row_sums_numeric_columns_only():
    rows = [compute_row(_basic_row()), compute_row(_basic_row(i_current_paid=500.0))]
    totals = totals_row(rows)
    assert totals[0] == "TOTAL"
    i_idx = config.COLUMN_LETTERS.index("I")
    assert totals[i_idx] == 1500.0   # 1000 + 500
    # Percent / rate columns are not summed.
    assert totals[config.COLUMN_LETTERS.index("V")] is None
    assert totals[config.COLUMN_LETTERS.index("AA")] is None


def test_to_cells_length_is_28():
    assert len(compute_row(_basic_row()).to_cells()) == 28
    assert len(config.COLUMNS) == 28
