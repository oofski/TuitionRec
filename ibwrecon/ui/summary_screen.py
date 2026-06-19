"""Screen 6 — Download & Summary (spec §7)."""
from __future__ import annotations

import os
import subprocess
import sys

from PyQt6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from .. import config
from ..reconciliation import is_number
from ..service import finalize_month


def _metric_card(title: str, value: str) -> QFrame:
    card = QFrame()
    card.setFrameShape(QFrame.Shape.StyledPanel)
    card.setStyleSheet(
        "QFrame { background: #f4f6fb; border: 1px solid #d7deec; border-radius: 8px; }"
    )
    layout = QVBoxLayout(card)
    v = QLabel(value)
    v.setStyleSheet("font-size: 22px; font-weight: 700; border: none;")
    t = QLabel(title)
    t.setStyleSheet("color: #555; border: none;")
    layout.addWidget(v)
    layout.addWidget(t)
    return card


class SummaryScreen(QWidget):
    def __init__(self, window):
        super().__init__()
        self.window = window
        self.state = window.state

        self.root = QVBoxLayout(self)
        self.root.setContentsMargins(40, 28, 40, 28)
        self.root.setSpacing(16)

        header = QLabel("Reconciliation Complete")
        header.setStyleSheet("font-size: 22px; font-weight: 700;")
        self.root.addWidget(header)

        self.path_lbl = QLabel("")
        self.path_lbl.setStyleSheet("color: #555;")
        self.path_lbl.setWordWrap(True)
        self.root.addWidget(self.path_lbl)

        self.cards_row = QHBoxLayout()
        self.root.addLayout(self.cards_row)

        issues_lbl = QLabel("Students with issues")
        issues_lbl.setStyleSheet("font-weight: 600; margin-top: 8px;")
        self.root.addWidget(issues_lbl)
        self.issues_list = QListWidget()
        self.root.addWidget(self.issues_list, 1)

        nav = QHBoxLayout()
        self.open_btn = QPushButton("Open output folder")
        self.open_btn.clicked.connect(self._open_folder)
        self.new_btn = QPushButton("Start new month  →")
        self.new_btn.setStyleSheet(
            "padding: 9px 16px; font-weight: 600; background: #1f3864; color: white;"
        )
        self.new_btn.clicked.connect(self._start_new_month)
        nav.addWidget(self.open_btn)
        nav.addStretch(1)
        nav.addWidget(self.new_btn)
        self.root.addLayout(nav)

    def on_enter(self) -> None:
        rows = self.state.recon_rows
        if self.state.output_path:
            self.path_lbl.setText(f"Saved to:  {self.state.output_path}")

        total_ar = sum(r.m_ar for r in rows if is_number(r.m_ar))
        total_unearned = sum(r.w_unearned_adv for r in rows if is_number(r.w_unearned_adv))
        total_paid = sum(r.i_current_paid for r in rows if is_number(r.i_current_paid))

        # Clear previous cards.
        while self.cards_row.count():
            item = self.cards_row.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        self.cards_row.addWidget(_metric_card("Total A/R (Col M)", f"${total_ar:,.2f}"))
        self.cards_row.addWidget(_metric_card("Total Unearned (Col W)", f"${total_unearned:,.2f}"))
        self.cards_row.addWidget(_metric_card("Paid This Month (Col I)", f"${total_paid:,.2f}"))

        self.issues_list.clear()
        for r in rows:
            if r.has_issue:
                self.issues_list.addItem(
                    f"{r.a_student} — check Col Y (A/R Ledger Pymt); variance could not be calculated"
                )
        if self.issues_list.count() == 0:
            self.issues_list.addItem("No issues — all rows calculated cleanly. ✓")

    def _open_folder(self) -> None:
        if not self.state.output_path:
            return
        folder = os.path.dirname(os.path.abspath(self.state.output_path))
        try:
            if sys.platform.startswith("win"):
                os.startfile(folder)  # type: ignore[attr-defined]
            elif sys.platform == "darwin":
                subprocess.run(["open", folder], check=False)
            else:
                subprocess.run(["xdg-open", folder], check=False)
        except Exception:  # noqa: BLE001
            QMessageBox.information(self, "Output folder", folder)

    def _start_new_month(self) -> None:
        # Persist this month and roll carry-forwards into the next month.
        try:
            nxt = finalize_month(self.state.db, self.state.month, self.state.recon_rows)
            QMessageBox.information(
                self,
                "Carry-forward complete",
                f"Saved {self.state.month}. Payments and hours have been carried "
                f"forward into {nxt}.",
            )
        except Exception as exc:  # noqa: BLE001
            QMessageBox.warning(self, "Carry-forward", f"Could not carry forward:\n{exc}")
        self.state.db.mark_baseline_loaded()
        self.window.show_home()
