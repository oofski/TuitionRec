"""Screen 2 — Baseline Upload (first run only) (spec §7).

The user imports their existing spreadsheets one at a time, choosing the
school/program for each.  The app reads the most recent month tab, imports the
roster and seeds the carry-forward starting values.
"""
from __future__ import annotations

from datetime import date

from PyQt6.QtWidgets import (
    QComboBox,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from .. import baseline, config
from ..service import next_month


class BaselineScreen(QWidget):
    def __init__(self, window):
        super().__init__()
        self.window = window
        self.state = window.state

        root = QVBoxLayout(self)
        root.setContentsMargins(40, 28, 40, 28)
        root.setSpacing(14)

        header = QLabel("First-time Setup — Import Existing Spreadsheets")
        header.setStyleSheet("font-size: 22px; font-weight: 700;")
        root.addWidget(header)

        info = QLabel(
            "Import each of your existing reconciliation workbooks. For every "
            "file, choose its school and program, then the app reads the most "
            "recent month tab to load the roster and carry-forward balances.\n\n"
            "Carry-forward values from the most recent sheet become the starting "
            "balances for the month you select below."
        )
        info.setWordWrap(True)
        info.setStyleSheet("color: #555;")
        root.addWidget(info)

        picker = QHBoxLayout()
        self.school_box = QComboBox()
        self.school_box.addItems(list(config.SCHOOLS.keys()))
        self.school_box.currentTextChanged.connect(self._refresh_programs)
        self.program_box = QComboBox()
        self.month_box = QComboBox()
        self._populate_months()
        picker.addWidget(QLabel("School"))
        picker.addWidget(self.school_box)
        picker.addWidget(QLabel("Program"))
        picker.addWidget(self.program_box)
        picker.addWidget(QLabel("Starting month"))
        picker.addWidget(self.month_box)
        picker.addStretch(1)
        root.addLayout(picker)

        upload_btn = QPushButton("Upload Existing Spreadsheet…")
        upload_btn.clicked.connect(self._upload)
        root.addWidget(upload_btn)

        self.log = QListWidget()
        root.addWidget(self.log, 1)

        nav = QHBoxLayout()
        back_btn = QPushButton("← Back")
        back_btn.clicked.connect(self.window.show_home)
        done_btn = QPushButton("Done — Start Using App  →")
        done_btn.setStyleSheet(
            "padding: 9px 16px; font-weight: 600; background: #1f3864; color: white;"
        )
        done_btn.clicked.connect(self._done)
        nav.addWidget(back_btn)
        nav.addStretch(1)
        nav.addWidget(done_btn)
        root.addLayout(nav)

        self._refresh_programs(self.school_box.currentText())

    def _populate_months(self) -> None:
        today = date.today()
        y, m = today.year, today.month
        items = []
        for _ in range(13):
            items.append(f"{y:04d}-{m:02d}")
            m += 1
            if m == 13:
                m = 1
                y += 1
        self.month_box.addItems(items)

    def _refresh_programs(self, school: str) -> None:
        self.program_box.clear()
        self.program_box.addItems(config.SCHOOL_PROGRAMS.get(school, []))

    def _upload(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self, "Select existing spreadsheet", "", "Excel files (*.xlsx)"
        )
        if not path:
            return
        school = self.school_box.currentText()
        program = self.program_box.currentText()
        month = self.month_box.currentText()
        try:
            sheet, entries = baseline.read_file(path, school, program)
            if not entries:
                self.log.addItem(f"⚠ {school}/{program}: no student rows found in '{sheet}'.")
                return
            count = baseline.import_entries(self.state.db, entries, month)
            self.log.addItem(
                f"✓ {school}/{program}: imported {count} students from tab '{sheet}' "
                f"(starting balances applied to {month})."
            )
        except Exception as exc:  # noqa: BLE001
            self.log.addItem(f"✗ {school}/{program}: could not import — {exc}")

    def _done(self) -> None:
        self.state.db.mark_baseline_loaded()
        QMessageBox.information(
            self, "Setup complete",
            "Baseline import complete. You can now run a monthly reconciliation.",
        )
        self.window.show_home()
