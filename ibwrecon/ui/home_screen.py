"""Screen 1 — Home / Session Setup (spec §7)."""
from __future__ import annotations

from datetime import date

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QComboBox,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from .. import APP_TITLE, __version__, config


def _month_choices():
    """Recent + upcoming months as 'YYYY-MM' for the selector."""
    today = date.today()
    months = []
    y, m = today.year, today.month
    # 12 prior months through the current month.
    start_y, start_m = y, m - 11
    while start_m <= 0:
        start_m += 12
        start_y -= 1
    yy, mm = start_y, start_m
    while (yy, mm) <= (y, m):
        months.append(f"{yy:04d}-{mm:02d}")
        mm += 1
        if mm == 13:
            mm = 1
            yy += 1
    return list(reversed(months))


class HomeScreen(QWidget):
    def __init__(self, window):
        super().__init__()
        self.window = window
        self.state = window.state

        root = QVBoxLayout(self)
        root.setContentsMargins(48, 36, 48, 36)
        root.setSpacing(16)

        title = QLabel(APP_TITLE)
        title.setStyleSheet("font-size: 26px; font-weight: 700;")
        subtitle = QLabel("Monthly tuition reconciliation  •  Institute of Beauty and Wellness")
        subtitle.setStyleSheet("color: #555;")
        root.addWidget(title)
        root.addWidget(subtitle)
        root.addSpacing(12)

        form = QFormLayout()
        form.setSpacing(12)

        self.month_box = QComboBox()
        self.month_box.addItems(_month_choices())
        form.addRow("Month", self.month_box)

        self.school_box = QComboBox()
        self.school_box.addItems(list(config.SCHOOLS.keys()))
        self.school_box.currentTextChanged.connect(self._refresh_programs)
        form.addRow("School", self.school_box)

        self.program_box = QComboBox()
        form.addRow("Program", self.program_box)
        root.addLayout(form)

        root.addStretch(1)

        # Primary / secondary actions.
        buttons = QHBoxLayout()
        self.start_btn = QPushButton("Start Reconciliation  →")
        self.start_btn.setStyleSheet(
            "padding: 10px 18px; font-weight: 600; background: #1f3864; color: white;"
        )
        self.start_btn.clicked.connect(self._start)

        self.roster_btn = QPushButton("Manage Roster")
        self.roster_btn.clicked.connect(self.window.show_roster)

        self.import_btn = QPushButton("Import Students from Advantage")
        self.import_btn.clicked.connect(self.window.show_import_advantage)

        self.baseline_link = QPushButton("First-time setup — import existing spreadsheets")
        self.baseline_link.setFlat(True)
        self.baseline_link.setStyleSheet("color: #1f3864; text-decoration: underline;")
        self.baseline_link.clicked.connect(self.window.show_baseline)

        buttons.addWidget(self.start_btn)
        buttons.addWidget(self.roster_btn)
        buttons.addWidget(self.import_btn)
        buttons.addStretch(1)
        root.addLayout(buttons)
        root.addWidget(self.baseline_link)

        self.status_lbl = QLabel("")
        self.status_lbl.setStyleSheet("color: #777;")
        root.addWidget(self.status_lbl)

        # Footer: version + manual update check.
        footer = QHBoxLayout()
        self.version_lbl = QLabel(f"v{__version__}")
        self.version_lbl.setStyleSheet("color: #999;")
        self.update_btn = QPushButton("Check for Updates")
        self.update_btn.setFlat(True)
        self.update_btn.setStyleSheet("color: #1f3864;")
        self.update_btn.clicked.connect(lambda: self.window.check_for_updates(manual=True))
        footer.addWidget(self.version_lbl)
        footer.addStretch(1)
        footer.addWidget(self.update_btn)
        root.addLayout(footer)

        self._refresh_programs(self.school_box.currentText())

    def _refresh_programs(self, school: str) -> None:
        self.program_box.clear()
        self.program_box.addItems(config.SCHOOL_PROGRAMS.get(school, []))

    def on_enter(self) -> None:
        # Restore last-used selections where possible.
        last_month = self.state.db.get_meta("last_used_month")
        if last_month and self.month_box.findText(last_month) >= 0:
            self.month_box.setCurrentText(last_month)
        # Show / hide the baseline link depending on whether data exists.
        has_baseline = self.state.db.has_baseline()
        self.baseline_link.setVisible(not has_baseline)
        if not has_baseline:
            self.status_lbl.setText(
                "No baseline loaded yet — import your existing spreadsheets first, "
                "or add students via Manage Roster."
            )
        else:
            self.status_lbl.setText("")

    def _start(self) -> None:
        self.state.reset_session()
        self.state.month = self.month_box.currentText()
        self.state.school = self.school_box.currentText()
        self.state.program = self.program_box.currentText()
        self.state.db.set_meta("last_used_month", self.state.month)
        self.window.show_upload()
