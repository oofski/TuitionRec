"""Screen 4 — Name Match Review (spec §7).

Shows every student found in the uploaded reports next to its matched roster
entry, colour-coded green/amber/red.  All red (unmatched) rows must be resolved
— by picking a roster student or adding a new one — before continuing.
"""
from __future__ import annotations

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QColor
from PyQt6.QtWidgets import (
    QComboBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from .. import config
from ..matching import normalize_name
from ..models import MATCH_AMBER, MATCH_GREEN, MATCH_RED, Student
from ..service import reconcile
from .roster_screen import StudentDialog

_GREEN = QColor("#e6f4ea")
_AMBER = QColor("#fff4e5")
_RED = QColor("#fde7e9")

_ADD_NEW = "➕  Add as New Student…"
_UNSELECTED = "— select roster student —"


class MatchReviewScreen(QWidget):
    def __init__(self, window):
        super().__init__()
        self.window = window
        self.state = window.state
        self._roster = []

        root = QVBoxLayout(self)
        root.setContentsMargins(36, 24, 36, 24)
        root.setSpacing(12)

        top = QHBoxLayout()
        header = QLabel("Name Match Review")
        header.setStyleSheet("font-size: 22px; font-weight: 700;")
        top.addWidget(header)
        top.addStretch(1)
        self.badge = QLabel("")
        self.badge.setStyleSheet("font-weight: 700;")
        top.addWidget(self.badge)
        root.addLayout(top)

        hint = QLabel(
            "Green = auto-matched (≥85%). Amber = please confirm (60–84%). "
            "Red = no match (<60%) — pick a student or add a new one."
        )
        hint.setStyleSheet("color: #555;")
        root.addWidget(hint)

        self.table = QTableWidget(0, 5)
        self.table.setHorizontalHeaderLabels(
            ["Source Name", "Source", "Matched / Roster Student", "Score", "Status"]
        )
        self.table.horizontalHeader().setSectionResizeMode(
            2, QHeaderView.ResizeMode.Stretch
        )
        self.table.horizontalHeader().setSectionResizeMode(
            0, QHeaderView.ResizeMode.Stretch
        )
        self.table.verticalHeader().setVisible(False)
        root.addWidget(self.table, 1)

        nav = QHBoxLayout()
        back_btn = QPushButton("← Back")
        back_btn.clicked.connect(self.window.show_upload)
        self.continue_btn = QPushButton("Confirm All & Continue  →")
        self.continue_btn.setStyleSheet(
            "padding: 9px 16px; font-weight: 600; background: #1f3864; color: white;"
        )
        self.continue_btn.clicked.connect(self._continue)
        nav.addWidget(back_btn)
        nav.addStretch(1)
        nav.addWidget(self.continue_btn)
        root.addLayout(nav)

    # -- population ------------------------------------------------------ #
    def on_enter(self) -> None:
        self._roster = self.state.db.get_students(self.state.school, self.state.program)
        self._build_table()

    def _roster_names(self):
        return [s.name for s in self._roster]

    def _build_table(self) -> None:
        results = self.state.match_results
        self.table.setRowCount(len(results))
        for row, mr in enumerate(results):
            name_item = QTableWidgetItem(mr.source_name)
            name_item.setFlags(name_item.flags() & ~Qt.ItemFlag.ItemIsEditable)
            self.table.setItem(row, 0, name_item)

            src_item = QTableWidgetItem(mr.source)
            src_item.setFlags(src_item.flags() & ~Qt.ItemFlag.ItemIsEditable)
            self.table.setItem(row, 1, src_item)

            combo = QComboBox()
            combo.addItem(_UNSELECTED, None)
            for s in self._roster:
                combo.addItem(s.name, s.id)
            combo.addItem(_ADD_NEW, "__add__")
            if mr.matched_student is not None:
                idx = combo.findData(mr.matched_student.id)
                if idx >= 0:
                    combo.setCurrentIndex(idx)
            combo.currentIndexChanged.connect(
                lambda _i, r=row, c=combo: self._on_combo_changed(r, c)
            )
            self.table.setCellWidget(row, 2, combo)

            score_item = QTableWidgetItem(f"{mr.score:.0f}%")
            score_item.setFlags(score_item.flags() & ~Qt.ItemFlag.ItemIsEditable)
            self.table.setItem(row, 3, score_item)

            self.table.setItem(row, 4, QTableWidgetItem(""))
            self._apply_row_state(row, mr)

        self._refresh_badge()

    def _apply_row_state(self, row: int, mr) -> None:
        combo = self.table.cellWidget(row, 2)
        selected = combo.currentData() if combo else None
        if selected not in (None, "__add__"):
            color, label = _GREEN, "Matched"
        elif mr.bucket == MATCH_AMBER:
            color, label = _AMBER, "Confirm"
        else:
            color, label = _RED, "Unmatched"
        for col in (0, 1, 3, 4):
            item = self.table.item(row, col)
            if item:
                item.setBackground(color)
        status_item = self.table.item(row, 4)
        if status_item:
            status_item.setText(label)

    def _on_combo_changed(self, row: int, combo: QComboBox) -> None:
        if combo.currentData() == "__add__":
            self._add_new_student(row, combo)
            return
        self._apply_row_state(row, self.state.match_results[row])
        self._refresh_badge()

    def _add_new_student(self, row: int, combo: QComboBox) -> None:
        prefill = self.state.match_results[row].source_name
        dlg = StudentDialog(self, self.state.school, self.state.program, prefill_name=prefill)
        if dlg.exec():
            student = dlg.result_student()
            new_id = self.state.db.add_student(student)
            self._roster = self.state.db.get_students(self.state.school, self.state.program)
            # Rebuild every combo so the new student is selectable everywhere.
            self._refresh_combos(select_for_row=row, student_id=new_id)
        else:
            combo.setCurrentIndex(0)
            self._apply_row_state(row, self.state.match_results[row])
        self._refresh_badge()

    def _refresh_combos(self, select_for_row: int, student_id: int) -> None:
        for row in range(self.table.rowCount()):
            combo = self.table.cellWidget(row, 2)
            current = combo.currentData()
            combo.blockSignals(True)
            combo.clear()
            combo.addItem(_UNSELECTED, None)
            for s in self._roster:
                combo.addItem(s.name, s.id)
            combo.addItem(_ADD_NEW, "__add__")
            target = student_id if row == select_for_row else current
            idx = combo.findData(target) if target not in (None, "__add__") else 0
            combo.setCurrentIndex(idx if idx >= 0 else 0)
            combo.blockSignals(False)
            self._apply_row_state(row, self.state.match_results[row])

    def _unmatched_count(self) -> int:
        count = 0
        for row in range(self.table.rowCount()):
            combo = self.table.cellWidget(row, 2)
            if combo.currentData() in (None, "__add__"):
                count += 1
        return count

    def _refresh_badge(self) -> None:
        n = self._unmatched_count()
        if n:
            self.badge.setText(f"{n} unmatched")
            self.badge.setStyleSheet("color: #d1242f; font-weight: 700;")
            self.continue_btn.setEnabled(False)
        else:
            self.badge.setText("All matched ✓")
            self.badge.setStyleSheet("color: #1a7f37; font-weight: 700;")
            self.continue_btn.setEnabled(True)

    # -- continue -------------------------------------------------------- #
    def _continue(self) -> None:
        overrides = {}
        for row in range(self.table.rowCount()):
            combo = self.table.cellWidget(row, 2)
            sid = combo.currentData()
            if sid in (None, "__add__"):
                continue
            mr = self.state.match_results[row]
            norm = normalize_name(mr.source_name)
            overrides[norm] = sid
            # Persist confirmed alias so the same correction applies next month.
            student = next((s for s in self._roster if s.id == sid), None)
            if student and normalize_name(student.name) != norm:
                src = "QB" if mr.source in ("QB", "Both") else "Advantage"
                self.state.db.add_alias(student.name, mr.source_name, src, confirmed=True)
        self.state.overrides = overrides

        self.state.recon_rows = reconcile(
            self.state.db,
            self.state.school,
            self.state.program,
            self.state.month,
            self.state.qb_payments,
            self.state.adv_attendance,
            overrides,
        )
        self.window.show_grid()
