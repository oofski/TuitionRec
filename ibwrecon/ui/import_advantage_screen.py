"""Import Students from Advantage (v0.0.2).

A one-stop roster onboarding flow: upload a single Advantage .xls, pick the
school, and the app scans EVERY program section in the file and adds/refreshes
the roster.  All statuses are imported by default (extra students are harmless
because the QuickBooks upload determines who is actually reconciled); a checkbox
narrows the import to Currently Attending only.
"""
from __future__ import annotations

import os

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFileDialog,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QMessageBox,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from .. import config
from ..parsers import advantage
from ..service import import_roster_from_advantage


class ImportAdvantageScreen(QWidget):
    def __init__(self, window):
        super().__init__()
        self.window = window
        self.state = window.state
        self._attendance = []
        self._path = None

        root = QVBoxLayout(self)
        root.setContentsMargins(36, 24, 36, 24)
        root.setSpacing(12)

        header = QLabel("Import Students from Advantage")
        header.setStyleSheet("font-size: 22px; font-weight: 700;")
        root.addWidget(header)

        info = QLabel(
            "Upload one Advantage attendance export and choose its school. The app "
            "reads every program section in the file and builds your roster — one "
            "place, all programs."
        )
        info.setWordWrap(True)
        info.setStyleSheet("color: #555;")
        root.addWidget(info)

        controls = QHBoxLayout()
        controls.addWidget(QLabel("School"))
        self.school_box = QComboBox()
        self.school_box.addItems(list(config.SCHOOLS.keys()))
        self.school_box.currentTextChanged.connect(lambda _=None: self._reparse())
        controls.addWidget(self.school_box)

        self.ca_only = QCheckBox("Only Currently Attending")
        self.ca_only.stateChanged.connect(lambda _=None: self._reparse())
        controls.addWidget(self.ca_only)

        self.pick_btn = QPushButton("Choose Advantage file…")
        self.pick_btn.clicked.connect(self._pick)
        controls.addWidget(self.pick_btn)
        controls.addStretch(1)
        root.addLayout(controls)

        self.summary_lbl = QLabel("No file loaded.")
        self.summary_lbl.setStyleSheet("color: #777;")
        root.addWidget(self.summary_lbl)

        self.table = QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels(["Name", "Program", "Status", "This-Month Hours"])
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.table.verticalHeader().setVisible(False)
        root.addWidget(self.table, 1)

        nav = QHBoxLayout()
        back_btn = QPushButton("← Back")
        back_btn.clicked.connect(self.window.show_home)
        self.import_btn = QPushButton("Import to Roster")
        self.import_btn.setEnabled(False)
        self.import_btn.setStyleSheet(
            "padding: 9px 16px; font-weight: 600; background: #1f3864; color: white;"
        )
        self.import_btn.clicked.connect(self._import)
        nav.addWidget(back_btn)
        nav.addStretch(1)
        nav.addWidget(self.import_btn)
        root.addLayout(nav)

    def on_enter(self) -> None:
        if self.state.school:
            idx = self.school_box.findText(self.state.school)
            if idx >= 0:
                self.school_box.setCurrentIndex(idx)

    def _pick(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self, "Select Advantage report", "", "Legacy Excel files (*.xls)"
        )
        if not path:
            return
        self._path = path
        self._reparse()

    def _reparse(self) -> None:
        if not self._path:
            return
        try:
            rules = self.state.db.program_version_rules()
            self._attendance = advantage.read_all_file(
                self._path,
                self.school_box.currentText(),
                rules,
                only_currently_attending=self.ca_only.isChecked(),
            )
        except advantage.AdvantageValidationError as exc:
            QMessageBox.warning(self, "Invalid file", str(exc))
            self._attendance = []
        except Exception as exc:  # noqa: BLE001
            QMessageBox.critical(self, "Read error", f"Could not read file:\n{exc}")
            self._attendance = []
        self._render()

    def _render(self) -> None:
        att = self._attendance
        self.table.setRowCount(len(att))
        per_program = {}
        for r, a in enumerate(att):
            per_program[a.program] = per_program.get(a.program, 0) + 1
            for c, val in enumerate([a.name, a.program, a.status, f"{a.monthly_hours:,.2f}"]):
                item = QTableWidgetItem(val)
                item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsEditable)
                self.table.setItem(r, c, item)
        if att:
            breakdown = ", ".join(f"{p}: {n}" for p, n in sorted(per_program.items()))
            self.summary_lbl.setText(
                f"{os.path.basename(self._path)} — {len(att)} students across "
                f"{len(per_program)} programs  ({breakdown})"
            )
            self.import_btn.setEnabled(True)
        else:
            self.summary_lbl.setText(f"{os.path.basename(self._path)} — no students found.")
            self.import_btn.setEnabled(False)

    def _import(self) -> None:
        school = self.school_box.currentText()
        stats = import_roster_from_advantage(
            self.state.db, school, self._attendance,
            only_currently_attending=self.ca_only.isChecked(),
        )
        added = sum(v["added"] for v in stats.values())
        updated = sum(v["updated"] for v in stats.values())
        self.state.db.mark_baseline_loaded()
        lines = [f"  • {p}: +{v['added']} new, {v['updated']} updated"
                 for p, v in sorted(stats.items())]
        QMessageBox.information(
            self, "Import complete",
            f"Imported into {school}: {added} new, {updated} updated.\n\n"
            + "\n".join(lines),
        )
        self.window.show_home()
