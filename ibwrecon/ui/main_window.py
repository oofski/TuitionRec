"""Main application window: a QStackedWidget that hosts the six screens
(spec §7) plus the roster and baseline editors, with simple navigation.
"""
from __future__ import annotations

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QMainWindow, QStackedWidget

from .. import APP_TITLE, __version__
from ..database import Database
from .baseline_screen import BaselineScreen
from .grid_screen import GridReviewScreen
from .home_screen import HomeScreen
from .match_screen import MatchReviewScreen
from .roster_screen import RosterScreen
from .state import AppState
from .summary_screen import SummaryScreen
from .upload_screen import UploadScreen


class MainWindow(QMainWindow):
    def __init__(self, db: Database):
        super().__init__()
        self.state = AppState(db=db)
        self.setWindowTitle(f"{APP_TITLE}  v{__version__}")
        self.resize(1180, 760)

        self.stack = QStackedWidget()
        self.setCentralWidget(self.stack)

        # Instantiate screens.  Each screen receives the window so it can
        # navigate and read/write shared state.
        self.home = HomeScreen(self)
        self.baseline = BaselineScreen(self)
        self.upload = UploadScreen(self)
        self.match = MatchReviewScreen(self)
        self.grid = GridReviewScreen(self)
        self.summary = SummaryScreen(self)
        self.roster = RosterScreen(self)

        for screen in (self.home, self.baseline, self.upload, self.match,
                       self.grid, self.summary, self.roster):
            self.stack.addWidget(screen)

        self.show_home()

    # -- navigation helpers --------------------------------------------- #
    def _go(self, screen) -> None:
        if hasattr(screen, "on_enter"):
            screen.on_enter()
        self.stack.setCurrentWidget(screen)

    def show_home(self) -> None:
        self._go(self.home)

    def show_baseline(self) -> None:
        self._go(self.baseline)

    def show_upload(self) -> None:
        self._go(self.upload)

    def show_match(self) -> None:
        self._go(self.match)

    def show_grid(self) -> None:
        self._go(self.grid)

    def show_summary(self) -> None:
        self._go(self.summary)

    def show_roster(self) -> None:
        self._go(self.roster)
