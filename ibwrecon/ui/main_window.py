"""Main application window: a QStackedWidget that hosts the six screens
(spec §7) plus the roster and baseline editors, with simple navigation.
"""
from __future__ import annotations

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QMainWindow, QStackedWidget

from PyQt6.QtCore import QTimer

from .. import APP_TITLE, __version__
from ..database import Database
from .baseline_screen import BaselineScreen
from .grid_screen import GridReviewScreen
from .home_screen import HomeScreen
from .import_advantage_screen import ImportAdvantageScreen
from .match_screen import MatchReviewScreen
from .roster_screen import RosterScreen
from .state import AppState
from .summary_screen import SummaryScreen
from .updates import UpdateCheckWorker, present_update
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
        self.import_advantage = ImportAdvantageScreen(self)

        for screen in (self.home, self.baseline, self.upload, self.match,
                       self.grid, self.summary, self.roster, self.import_advantage):
            self.stack.addWidget(screen)

        self.show_home()

        # Offline-first, non-blocking update check on startup (can be disabled
        # via the meta flag 'auto_update_check'). Runs shortly after the window
        # is shown so it never delays launch.
        self._update_worker = None
        if self.state.db.get_meta("auto_update_check", "1") == "1":
            QTimer.singleShot(1500, lambda: self.check_for_updates(manual=False))

    # -- auto-update ----------------------------------------------------- #
    def check_for_updates(self, manual: bool = True) -> None:
        """Kick off a background update check; present the result when done."""
        if self._update_worker is not None and self._update_worker.isRunning():
            return
        worker = UpdateCheckWorker(__version__, parent=self)
        worker.done.connect(lambda info: present_update(self, info, manual=manual))
        self._update_worker = worker
        worker.start()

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

    def show_import_advantage(self) -> None:
        self._go(self.import_advantage)
