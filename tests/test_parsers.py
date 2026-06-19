"""Tests for the QuickBooks and Advantage parsers (spec §3, §6, §11)."""
from ibwrecon.parsers import advantage, quickbooks
from ibwrecon.parsers.quickbooks import split_name_and_code


# --------------------------------------------------------------------------- #
# QuickBooks
# --------------------------------------------------------------------------- #
def test_split_name_and_code():
    assert split_name_and_code("Alva, Jonathan BARB") == ("Alva, Jonathan", "BARB")
    assert split_name_and_code("Nagler. Monica BARB") == ("Nagler. Monica", "BARB")
    # Returned-check descriptor stripped; still nets under the same name.
    assert split_name_and_code("Nagler, Monica Barb - Return Check") == (
        "Nagler, Monica",
        "BARB",
    )
    # Program-code-only / drop rows have no student name.
    assert split_name_and_code("BARB") == (None, "BARB")
    assert split_name_and_code("drop") == (None, "DROP")
    assert split_name_and_code("") == (None, None)


def _qb_rows():
    # First 5 rows are header (skipped). Columns: A..G (index 0..6).
    header = [[None] * 7 for _ in range(5)]
    data = [
        # A,    B(memo),                 C, D, E, F(amount), G(class)
        [None, "Alva, Jonathan BARB",   None, None, None, -500.0, "Milwaukee"],
        [None, "Alva, Jonathan BARB",   None, None, None, -250.0, "Milwaukee"],
        # Returned check (positive) nets against the payment above.
        [None, "Alva, Jonathan Barb - Return Check", None, None, None, 100.0, "Milwaukee"],
        # Different program -> excluded for Barbering.
        [None, "Smith, Jane COS",       None, None, None, -300.0, "Milwaukee"],
        # Different school -> excluded.
        [None, "Doe, John BARB",        None, None, None, -400.0, "Madison"],
        # Drop adjustment -> excluded.
        [None, "drop",                  None, None, None, -999.0, "Milwaukee"],
        # Program-code-only journal entry -> excluded.
        [None, "BARB",                  None, None, None, -50.0, "Milwaukee"],
        ["Total for Accounts Receivable", None, None, None, None, -12345.0, None],
        # Anything after the total row must not be read.
        [None, "Ghost, Student BARB",   None, None, None, -1.0, "Milwaukee"],
    ]
    return header + data


def test_quickbooks_parse_rows_nets_and_filters():
    payments = quickbooks.parse_rows(_qb_rows(), "Milwaukee", "Barbering")
    assert len(payments) == 1
    p = payments[0]
    assert p.name == "Alva, Jonathan"
    # Net signed sum = -500 -250 +100 = -650; Col I = +650.
    assert p.amount == 650.0
    assert p.raw_sum == -650.0
    assert p.txn_count == 3


def test_quickbooks_validation_detects_wrong_file():
    rows = [["Last,First", "Status", 12.0] for _ in range(15)]  # no Class col
    try:
        quickbooks.validate_workbook_rows(rows)
        assert False, "expected QBValidationError"
    except quickbooks.QBValidationError as exc:
        assert "Class" in str(exc)


# --------------------------------------------------------------------------- #
# Advantage
# --------------------------------------------------------------------------- #
def _adv_rows():
    header = [[None] * 10 for _ in range(10)]  # rows 0-9 skipped
    data = [
        # Program Version section header in Col B.
        [None, "Program Version: Cosmetology 2021", None, None, None, None, None, None, None, None],
        # id,  name,                status,             D(month), ..., J(cumul)
        [1001, "Brown, Alice",     "Currently Attending", 80.0, 0, 0, 0, 0, 0, 520.0],
        [1002, "Green, Bob",       "Graduated",           40.0, 0, 0, 0, 0, 0, 1000.0],
        # Subtotal row -> skipped.
        ["Total", None, None, 120.0, 0, 0, 0, 0, 0, 1520.0],
        # A different program section.
        [None, "Program Version: Barbering 2014", None, None, None, None, None, None, None, None],
        [2001, "Black, Carol",     "Currently Attending", 60.0, 0, 0, 0, 0, 0, 300.0],
        # IBTC legacy -> skipped in V1.
        [None, "Program Version: IBTC 2014", None, None, None, None, None, None, None, None],
        [3001, "Gray, Dave",       "Dropped Out",         10.0, 0, 0, 0, 0, 0, 90.0],
    ]
    return header + data


def test_advantage_parse_filters_by_program_version():
    cos = advantage.parse_rows(_adv_rows(), "Milwaukee", "Cosmetology")
    names = sorted(s.name for s in cos)
    assert names == ["Brown, Alice", "Green, Bob"]
    alice = next(s for s in cos if s.name == "Brown, Alice")
    assert alice.monthly_hours == 80.0          # Col D (this month)
    assert alice.cumulative_hours == 520.0       # Col J (cross-check)
    assert alice.program_version == "Cosmetology 2021"


def test_advantage_includes_all_statuses_but_skips_ibtc():
    barb = advantage.parse_rows(_adv_rows(), "Milwaukee", "Barbering")
    assert [s.name for s in barb] == ["Black, Carol"]
    # IBTC student is not returned for any normal program.
    cos = advantage.parse_rows(_adv_rows(), "Milwaukee", "Cosmetology")
    assert all(s.name != "Gray, Dave" for s in cos)


def test_advantage_available_programs():
    progs = advantage.available_programs(_adv_rows())
    assert "Cosmetology" in progs
    assert "Barbering" in progs


def test_advantage_validation_detects_wrong_file():
    rows = [[i, "Foo", -10.0] for i in range(15)]  # no Program Version sections
    try:
        advantage.validate_matrix(rows)
        assert False, "expected AdvantageValidationError"
    except advantage.AdvantageValidationError as exc:
        assert "Program Version" in str(exc)
