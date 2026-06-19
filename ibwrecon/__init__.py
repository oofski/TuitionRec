"""IBW Reconciliation App.

A standalone Windows desktop application that replaces the manual monthly
tuition reconciliation process at the Institute of Beauty and Wellness.

The package is split into UI-independent core logic (parsers, fuzzy matching,
the reconciliation formula engine, the Excel writer and the SQLite layer) and
a PyQt6 user interface.  The core logic has no GUI dependencies so it can be
unit-tested in isolation.
"""

__version__ = "0.0.2"
APP_NAME = "IBWReconApp"
APP_TITLE = "IBW Reconciliation"

# Repository used by the (best-effort, offline-safe) auto-update check.
# Overridable at runtime via the IBWRECON_UPDATE_REPO environment variable.
GITHUB_REPO = "oofski/TuitionRec"
