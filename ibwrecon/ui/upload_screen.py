"""Screen 3 — Upload Reports (spec §7).

Two upload zones (QuickBooks .xlsx and Advantage .xls).  Both files are
validated on selection; 'Process Files' is enabled only once both validate, and
runs parsing + matching before advancing to the Name Match Review screen.
"""
from __future__ import annotations

import os

from PyQt6.QtWidgets import (
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from ..parsers import advantage, quickbooks
from ..service import build_match_results


class _UploadZone(QFrame):
    def __init__(self, title: str, hint: str, on_pick):
        super().__init__()
        self.setFrameShape(QFrame.Shape.StyledPanel)
        self.setStyleSheet(
            "QFrame { border: 2px dashed #9aa7c2; border-radius: 8px; }"
        )
        self.setMinimumHeight(150)
        layout = QVBoxLayout(self)
        self.title_lbl = QLabel(title)
        self.title_lbl.setStyleSheet("font-weight: 700; font-size: 15px; border: none;")
        self.hint_lbl = QLabel(hint)
        self.hint_lbl.setStyleSheet("color: #666; border: none;")
        self.status_lbl = QLabel("No file selected")
        self.status_lbl.setStyleSheet("color: #999; border: none;")
        self.status_lbl.setWordWrap(True)
        pick_btn = QPushButton("Choose file…")
        pick_btn.clicked.connect(on_pick)
        layout.addWidget(self.title_lbl)
        layout.addWidget(self.hint_lbl)
        layout.addStretch(1)
        layout.addWidget(self.status_lbl)
        layout.addWidget(pick_btn)

    def set_ok(self, path: str) -> None:
        self.status_lbl.setText(f"✓ {os.path.basename(path)}")
        self.status_lbl.setStyleSheet("color: #1a7f37; border: none; font-weight: 600;")
        self.setStyleSheet("QFrame { border: 2px solid #1a7f37; border-radius: 8px; }")

    def set_error(self, message: str) -> None:
        self.status_lbl.setText(f"✗ {message}")
        self.status_lbl.setStyleSheet("color: #d1242f; border: none;")
        self.setStyleSheet("QFrame { border: 2px solid #d1242f; border-radius: 8px; }")


class UploadScreen(QWidget):
    def __init__(self, window):
        super().__init__()
        self.window = window
        self.state = window.state

        root = QVBoxLayout(self)
        root.setContentsMargins(40, 28, 40, 28)
        root.setSpacing(16)

        self.header = QLabel("Upload Reports")
        self.header.setStyleSheet("font-size: 22px; font-weight: 700;")
        root.addWidget(self.header)

        self.context_lbl = QLabel("")
        self.context_lbl.setStyleSheet("color: #555;")
        root.addWidget(self.context_lbl)

        zones = QHBoxLayout()
        self.qb_zone = _UploadZone(
            "QuickBooks report (.xlsx)",
            "Accounts Receivable — Tuition export. Negative amounts are payments.",
            self._pick_qb,
        )
        self.adv_zone = _UploadZone(
            "Advantage report (.xls)",
            "Attendance summary export. One file per school per month.",
            self._pick_adv,
        )
        zones.addWidget(self.qb_zone)
        zones.addWidget(self.adv_zone)
        root.addLayout(zones)

        root.addStretch(1)

        nav = QHBoxLayout()
        back_btn = QPushButton("← Back")
        back_btn.clicked.connect(self.window.show_home)
        self.process_btn = QPushButton("Process Files  →")
        self.process_btn.setEnabled(False)
        self.process_btn.setStyleSheet(
            "padding: 9px 16px; font-weight: 600; background: #1f3864; color: white;"
        )
        self.process_btn.clicked.connect(self._process)
        nav.addWidget(back_btn)
        nav.addStretch(1)
        nav.addWidget(self.process_btn)
        root.addLayout(nav)

    def on_enter(self) -> None:
        s = self.state
        self.context_lbl.setText(
            f"{s.school}  •  {s.program}  •  {s.month}"
        )

    def _refresh_process_enabled(self) -> None:
        self.process_btn.setEnabled(bool(self.state.qb_path and self.state.adv_path))

    def _pick_qb(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self, "Select QuickBooks report", "", "Excel files (*.xlsx)"
        )
        if not path:
            return
        try:
            self.state.qb_payments = quickbooks.read_file(
                path, self.state.school, self.state.program
            )
            self.state.qb_path = path
            self.qb_zone.set_ok(path)
        except quickbooks.QBValidationError as exc:
            self.state.qb_path = None
            self.qb_zone.set_error(str(exc))
        except Exception as exc:  # noqa: BLE001 - surface any read error to the user
            self.state.qb_path = None
            self.qb_zone.set_error(f"Could not read file: {exc}")
        self._refresh_process_enabled()

    def _pick_adv(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self, "Select Advantage report", "", "Legacy Excel files (*.xls)"
        )
        if not path:
            return
        try:
            rules = self.state.db.program_version_rules()
            self.state.adv_attendance = advantage.read_file(
                path, self.state.school, self.state.program, rules
            )
            self.state.adv_path = path
            self.adv_zone.set_ok(path)
            if not self.state.adv_attendance:
                self.adv_zone.set_error(
                    f"No students found for {self.state.program} in this report. "
                    "Check the program selection."
                )
        except advantage.AdvantageValidationError as exc:
            self.state.adv_path = None
            self.adv_zone.set_error(str(exc))
        except Exception as exc:  # noqa: BLE001
            self.state.adv_path = None
            self.adv_zone.set_error(f"Could not read file: {exc}")
        self._refresh_process_enabled()

    def _process(self) -> None:
        roster = self.state.db.get_students(self.state.school, self.state.program)
        aliases = self.state.db.get_aliases()
        self.state.match_results = build_match_results(
            roster, self.state.qb_payments, self.state.adv_attendance, aliases
        )
        if not roster and (self.state.qb_payments or self.state.adv_attendance):
            QMessageBox.information(
                self,
                "No roster yet",
                "There are no roster students for this school/program. Every "
                "student found in the reports will need to be added on the next "
                "screen.",
            )
        self.window.show_match()
