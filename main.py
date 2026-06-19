"""Entry point for the IBW Reconciliation App.

Launches the PyQt6 desktop UI.  All data is stored locally in a single SQLite
database (see ibwrecon.config.database_path); the app runs fully offline.
"""
from __future__ import annotations

import sys


def main() -> int:
    # Imported lazily so the core package can be used / tested without PyQt6.
    from PyQt6.QtWidgets import QApplication

    from ibwrecon import APP_NAME, APP_TITLE, __version__
    from ibwrecon.database import Database
    from ibwrecon.ui.main_window import MainWindow

    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setApplicationDisplayName(f"{APP_TITLE} v{__version__}")

    db = Database()
    window = MainWindow(db)
    window.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
