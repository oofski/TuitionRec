"""Static configuration: schools, programs, QB program codes, the 28-column
specification and the default Advantage 'Program Version' mapping.

These values come directly from the IBW Reconciliation Technical Spec
(sections 3, 4 and 5).  The program-version mapping is seeded into SQLite on
first run so it can be edited later without changing code.
"""
from __future__ import annotations

import os

# --------------------------------------------------------------------------- #
# Schools
# --------------------------------------------------------------------------- #
# Each school has a display name, the short code used in output sheet names and
# the value that appears in the QuickBooks "Class" column (Col G).
SCHOOLS = {
    "Milwaukee": {"code": "IBW", "qb_class": "Milwaukee"},
    "Madison": {"code": "AIM", "qb_class": "Madison"},
    "Chicago": {"code": "Chicago", "qb_class": "Chicago"},
}

# Programs offered per school (used to populate the program dropdown).
SCHOOL_PROGRAMS = {
    "Milwaukee": [
        "Barbering",
        "Cosmetology",
        "Esthetics",
        "Ayurveda Esthetics",
        "Massage Therapy",
        "Nails",
        "Instructor",
    ],
    "Madison": [
        "Barbering",
        "Cosmetology",
        "Esthetics",
        "Massage Therapy",
        "Nails",
    ],
    # Chicago is TBD in V1 — assume same programs as Milwaukee (spec §4/§12).
    "Chicago": [
        "Barbering",
        "Cosmetology",
        "Esthetics",
        "Ayurveda Esthetics",
        "Massage Therapy",
        "Nails",
        "Instructor",
    ],
}

# --------------------------------------------------------------------------- #
# QuickBooks program codes (suffix in the QB memo) -> reconciliation program.
# Keys are upper-case.  'DROP' is excluded from per-student totals.
# --------------------------------------------------------------------------- #
QB_PROGRAM_CODES = {
    "BARB": "Barbering",
    "COS": "Cosmetology",
    "ESTHI": "Esthetics",
    "MASS": "Massage Therapy",
    "MASSAGE": "Massage Therapy",
    "MANI": "Nails",
    "NAILS": "Nails",
    "INST": "Instructor",
    "AE": "Ayurveda Esthetics",
}

# Program-code tokens that are adjustments, not students.
QB_EXCLUDE_TOKENS = {"DROP"}

# --------------------------------------------------------------------------- #
# Default Advantage 'Program Version' -> program mapping.
# A version string maps to a program if it CONTAINS any keyword (case
# insensitive).  IBTC legacy versions are intentionally skipped in V1 unless
# they explicitly belong to Nails (e.g. "IBTC 4-13 Updated for Man").
# Order matters: the first program whose keyword matches wins, so the Nails
# 'updated for man' keyword is checked before the IBTC skip rule.
# --------------------------------------------------------------------------- #
DEFAULT_PROGRAM_VERSION_MAP = [
    # (program, keyword)
    ("Cosmetology", "cosmetology"),
    ("Cosmetology", "cos 2016"),
    ("Cosmetology", "pivot point"),
    ("Esthetics", "esthiology"),
    ("Ayurveda Esthetics", "ayurveda"),
    ("Massage Therapy", "massage"),
    ("Nails", "manicuring"),
    ("Nails", "updated for man"),
    ("Instructor", "instructor"),
    ("Barbering", "barbering"),
]

# Versions that contain this token but match no program keyword are skipped
# (logged as backlog/IBTC) rather than treated as an error.
PROGRAM_VERSION_SKIP_TOKENS = {"ibtc"}

# --------------------------------------------------------------------------- #
# The 28-column reconciliation specification (Col A .. AB).
# Each entry: (letter, name, kind) where kind is one of:
#   'dollar', 'hours', 'percent', 'date', 'text'
# Used by the Excel writer for number formatting and by the grid UI.
# --------------------------------------------------------------------------- #
COLUMNS = [
    ("A", "Student", "text"),
    ("B", "LDA", "date"),
    ("C", "Start Date", "date"),
    ("D", "Tuition", "dollar"),
    ("E", "Kit", "dollar"),
    ("F", "Total", "dollar"),
    ("G", "Extra Charge", "dollar"),
    ("H", "Previous Paid", "dollar"),
    ("I", "Current Paid", "dollar"),
    ("J", "Adjustment Tuition", "dollar"),
    ("K", "Prior Adj Class", "dollar"),
    ("L", "New Adj Class", "dollar"),
    ("M", "A/R", "dollar"),
    ("N", "A/R Advantage", "dollar"),
    ("O", "Total Hours", "hours"),
    ("P", "Prior Hours", "hours"),
    ("Q", "Current Hours", "hours"),
    ("R", "Total Hrs", "hours"),
    ("S", "Prior Hrs", "hours"),
    ("T", "Max Hrs", "hours"),
    ("U", "Remain Hours", "hours"),
    ("V", "% Unearned", "percent"),
    ("W", "Unearned Advantage", "dollar"),
    ("X", "Pymts", "dollar"),
    ("Y", "A/R Ledger Pymt", "dollar"),
    ("Z", "Variance", "dollar"),
    ("AA", "$ per Hour", "dollar"),
    ("AB", "Do Opposite", "dollar"),
]

COLUMN_LETTERS = [c[0] for c in COLUMNS]
COLUMN_NAMES = [c[1] for c in COLUMNS]

# Excel number-format strings per column kind.
NUMBER_FORMATS = {
    "dollar": "$#,##0.00",
    "hours": "#,##0.00",
    "percent": "0.00%",
    "date": "MM/DD/YYYY",
    "text": "General",
}

# Sentinel written when a value cannot be calculated because Col Y is missing.
CHECK_Y = "CHECK Y"

# Default program length in clock hours when not otherwise known.
DEFAULT_PROGRAM_HOURS = 1000.0


# --------------------------------------------------------------------------- #
# Local data directory / database path.
# Windows: C:\Users\<user>\AppData\Local\IBWReconApp\data.db  (spec §9)
# Other platforms fall back to a sensible per-user location for development.
# --------------------------------------------------------------------------- #
def data_dir() -> str:
    if os.name == "nt":
        base = os.environ.get("LOCALAPPDATA", os.path.expanduser("~"))
        path = os.path.join(base, "IBWReconApp")
    else:
        base = os.environ.get(
            "XDG_DATA_HOME", os.path.join(os.path.expanduser("~"), ".local", "share")
        )
        path = os.path.join(base, "IBWReconApp")
    os.makedirs(path, exist_ok=True)
    return path


def database_path() -> str:
    # Allow tests / portable installs to override the location.
    override = os.environ.get("IBWRECON_DB")
    if override:
        os.makedirs(os.path.dirname(os.path.abspath(override)), exist_ok=True)
        return override
    return os.path.join(data_dir(), "data.db")
