"""Screen 5 — Reconciliation Grid Review (spec §7).

Shows the full 28-column reconciliation grid.  Editable manual columns (B, G, Y)
recalculate dependent columns on change.  Calculation errors (CHECK Y) and
missing-ledger rows are highlighted.  A pinned totals row sums numeric columns.
'Download Excel' writes the consolidated workbook.
"""
from __future__ import annotations

import os

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QBrush, QColor
from PyQt6.QtWidgets import (
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from .. import config
from ..excel_writer import default_filename, write_workbook
from ..reconciliation import coerce_ledger, compute_row, is_number, totals_row

# Manual / editable columns in the grid (spec §7).
EDITABLE_LETTERS = {"B", "G", "Y"}
_ERROR_BG = QColor("#fde7e9")
_EDIT_BG = QColor("#fffbe6")
_TOTAL_BG = QColor("#eef1f7")


class GridReviewScreen(QWidget):
    def __init__(self, window):
        super().__init__()
        self.window = window
        self.state = window.state
        self._loading = False

        root = QVBoxLayout(self)
        root.setContentsMargins(24, 18, 24, 18)
        root.setSpacing(10)

        top = QHBoxLayout()
        self.header = QLabel("Reconciliation Grid")
        self.header.setStyleSheet("font-size: 22px; font-weight: 700;")
        top.addWidget(self.header)
        top.addStretch(1)
        self.context_lbl = QLabel("")
        self.context_lbl.setStyleSheet("color: #555;")
        top.addWidget(self.context_lbl)
        root.addLayout(top)

        hint = QLabel("Editable columns (B · LDA, G · Extra Charge, Y · A/R Ledger Pymt) "
                      "recalculate the row when changed.")
        hint.setStyleSheet("color: #777;")
        root.addWidget(hint)

        # 28 spec columns + a trailing app-only Status column.
        self.letters = config.COLUMN_LETTERS + ["Status"]
        self.table = QTableWidget(0, len(self.letters))
        headers = [f"{ltr}\n{name}" for ltr, name, _ in config.COLUMNS] + ["Status"]
        self.table.setHorizontalHeaderLabels(headers)
        self.table.verticalHeader().setVisible(False)
        self.table.itemChanged.connect(self._on_item_changed)
        root.addWidget(self.table, 1)

        nav = QHBoxLayout()
        back_btn = QPushButton("← Back")
        back_btn.clicked.connect(self.window.show_match)
        self.download_btn = QPushButton("Download Excel  ⬇")
        self.download_btn.setStyleSheet(
            "padding: 9px 16px; font-weight: 600; background: #1a7f37; color: white;"
        )
        self.download_btn.clicked.connect(self._download)
        nav.addWidget(back_btn)
        nav.addStretch(1)
        nav.addWidget(self.download_btn)
        root.addLayout(nav)

    def on_enter(self) -> None:
        self.context_lbl.setText(
            f"{self.state.school} • {self.state.program} • {self.state.month}"
        )
        self._reload()

    # -- rendering ------------------------------------------------------- #
    def _fmt(self, value, kind: str) -> str:
        if value is None:
            return ""
        if value == config.CHECK_Y:
            return config.CHECK_Y
        if isinstance(value, (int, float)):
            if kind == "percent":
                return f"{value * 100:.2f}%"
            if kind in ("dollar", "hours"):
                return f"{value:,.2f}"
        return str(value)

    def _reload(self) -> None:
        self._loading = True
        rows = self.state.recon_rows
        self.table.setRowCount(len(rows) + 1)  # +1 totals row

        for r_idx, row in enumerate(rows):
            cells = row.to_cells()
            for c_idx, (letter, name, kind) in enumerate(config.COLUMNS):
                item = QTableWidgetItem(self._fmt(cells[c_idx], kind))
                editable = letter in EDITABLE_LETTERS
                if editable:
                    item.setBackground(_EDIT_BG)
                else:
                    item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsEditable)
                if cells[c_idx] == config.CHECK_Y:
                    item.setBackground(_ERROR_BG)
                    item.setForeground(QBrush(QColor("#d1242f")))
                self.table.setItem(r_idx, c_idx, item)
            status_item = QTableWidgetItem(row.status or "")
            status_item.setFlags(status_item.flags() & ~Qt.ItemFlag.ItemIsEditable)
            self.table.setItem(r_idx, len(config.COLUMNS), status_item)

        self._render_totals(len(rows))
        self.table.resizeColumnsToContents()
        self._loading = False

    def _render_totals(self, total_row_idx: int) -> None:
        totals = totals_row(self.state.recon_rows)
        for c_idx, (letter, name, kind) in enumerate(config.COLUMNS):
            text = self._fmt(totals[c_idx], kind) if totals[c_idx] is not None else ""
            item = QTableWidgetItem(text if c_idx else "TOTAL")
            item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsEditable)
            item.setBackground(_TOTAL_BG)
            font = item.font()
            font.setBold(True)
            item.setFont(font)
            self.table.setItem(total_row_idx, c_idx, item)
        last = QTableWidgetItem("")
        last.setFlags(last.flags() & ~Qt.ItemFlag.ItemIsEditable)
        last.setBackground(_TOTAL_BG)
        self.table.setItem(total_row_idx, len(config.COLUMNS), last)

    # -- editing --------------------------------------------------------- #
    def _on_item_changed(self, item: QTableWidgetItem) -> None:
        if self._loading:
            return
        r_idx = item.row()
        c_idx = item.column()
        if r_idx >= len(self.state.recon_rows) or c_idx >= len(config.COLUMNS):
            return
        letter = config.COLUMN_LETTERS[c_idx]
        if letter not in EDITABLE_LETTERS:
            return
        row = self.state.recon_rows[r_idx]
        text = item.text().strip()

        if letter == "B":
            row.b_lda = text or None
        elif letter == "G":
            row.g_extra_charge = coerce_ledger(text) or 0.0
        elif letter == "Y":
            row.y_ar_ledger = coerce_ledger(text)

        compute_row(row)
        self._loading = True
        self._refresh_row(r_idx, row)
        self._render_totals(len(self.state.recon_rows))
        self._loading = False

    def _refresh_row(self, r_idx: int, row) -> None:
        cells = row.to_cells()
        for c_idx, (letter, name, kind) in enumerate(config.COLUMNS):
            item = self.table.item(r_idx, c_idx)
            if item is None:
                continue
            item.setText(self._fmt(cells[c_idx], kind))
            if cells[c_idx] == config.CHECK_Y:
                item.setBackground(_ERROR_BG)
                item.setForeground(QBrush(QColor("#d1242f")))
            elif letter in EDITABLE_LETTERS:
                item.setBackground(_EDIT_BG)
                item.setForeground(QBrush(QColor("#000000")))
            else:
                item.setBackground(QColor("#ffffff"))
                item.setForeground(QBrush(QColor("#000000")))

    # -- download -------------------------------------------------------- #
    def _download(self) -> None:
        suggested = default_filename(self.state.month)
        path, _ = QFileDialog.getSaveFileName(
            self, "Save reconciliation workbook", suggested, "Excel files (*.xlsx)"
        )
        if not path:
            return
        try:
            write_workbook(
                path,
                self.state.month,
                [(self.state.school, self.state.program, self.state.recon_rows)],
            )
            self.state.output_path = path
            self.window.show_summary()
        except Exception as exc:  # noqa: BLE001
            QMessageBox.critical(self, "Export failed", f"Could not write file:\n{exc}")
