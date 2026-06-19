"""Manage Roster screen + the Add/Edit Student dialog (spec §7)."""
from __future__ import annotations

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QDoubleSpinBox,
    QFormLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from .. import config
from ..models import Student


class StudentDialog(QDialog):
    """Add or edit a single roster student."""

    def __init__(self, parent, school: str, program: str,
                 student: Student = None, prefill_name: str = ""):
        super().__init__(parent)
        self.setWindowTitle("Edit Student" if student else "Add Student")
        self.setMinimumWidth(380)
        self._school = school
        self._program = program
        self._student = student

        form = QFormLayout(self)

        self.name_edit = QLineEdit(student.name if student else prefill_name)
        form.addRow("Full name (Last, First)", self.name_edit)

        self.tuition_spin = self._money(student.tuition if student else 0.0)
        form.addRow("Tuition ($)", self.tuition_spin)

        self.kit_spin = self._money(student.kit if student else 0.0)
        form.addRow("Kit ($)", self.kit_spin)

        self.start_edit = QLineEdit(student.start_date if student and student.start_date else "")
        self.start_edit.setPlaceholderText("MM/DD/YYYY")
        form.addRow("Start Date", self.start_edit)

        self.hours_spin = QDoubleSpinBox()
        self.hours_spin.setRange(0, 100000)
        self.hours_spin.setDecimals(2)
        self.hours_spin.setValue(student.program_hours if student else config.DEFAULT_PROGRAM_HOURS)
        form.addRow("Program Hours (Col O)", self.hours_spin)

        self.status_box = QComboBox()
        self.status_box.addItems(["Active", "Completed", "Graduated", "Dropped", "LOA"])
        if student and student.status:
            idx = self.status_box.findText(student.status)
            if idx >= 0:
                self.status_box.setCurrentIndex(idx)
        form.addRow("Status", self.status_box)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self._validate_accept)
        buttons.rejected.connect(self.reject)
        form.addRow(buttons)

    def _money(self, value: float) -> QDoubleSpinBox:
        spin = QDoubleSpinBox()
        spin.setRange(-1_000_000, 1_000_000)
        spin.setDecimals(2)
        spin.setPrefix("$ ")
        spin.setValue(value)
        return spin

    def _validate_accept(self) -> None:
        if not self.name_edit.text().strip():
            QMessageBox.warning(self, "Missing name", "Please enter the student's name.")
            return
        self.accept()

    def result_student(self) -> Student:
        return Student(
            id=self._student.id if self._student else None,
            name=self.name_edit.text().strip(),
            school=self._school,
            program=self._program,
            tuition=self.tuition_spin.value(),
            kit=self.kit_spin.value(),
            start_date=self.start_edit.text().strip() or None,
            program_hours=self.hours_spin.value(),
            status=self.status_box.currentText(),
        )


class RosterScreen(QWidget):
    def __init__(self, window):
        super().__init__()
        self.window = window
        self.state = window.state

        root = QVBoxLayout(self)
        root.setContentsMargins(36, 24, 36, 24)
        root.setSpacing(12)

        header = QLabel("Manage Roster")
        header.setStyleSheet("font-size: 22px; font-weight: 700;")
        root.addWidget(header)

        filters = QHBoxLayout()
        self.school_box = QComboBox()
        self.school_box.addItems(list(config.SCHOOLS.keys()))
        self.school_box.currentTextChanged.connect(self._refresh_programs)
        self.program_box = QComboBox()
        self.program_box.currentTextChanged.connect(lambda _=None: self._reload())
        filters.addWidget(QLabel("School"))
        filters.addWidget(self.school_box)
        filters.addWidget(QLabel("Program"))
        filters.addWidget(self.program_box)
        filters.addStretch(1)
        root.addLayout(filters)

        self.table = QTableWidget(0, 6)
        self.table.setHorizontalHeaderLabels(
            ["Name", "Tuition", "Kit", "Start Date", "Hours", "Status"]
        )
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.table.verticalHeader().setVisible(False)
        self.table.setSelectionBehavior(self.table.SelectionBehavior.SelectRows)
        self.table.doubleClicked.connect(lambda _=None: self._edit())
        root.addWidget(self.table, 1)

        actions = QHBoxLayout()
        add_btn = QPushButton("Add Student")
        add_btn.clicked.connect(self._add)
        edit_btn = QPushButton("Edit Selected")
        edit_btn.clicked.connect(self._edit)
        del_btn = QPushButton("Remove Selected")
        del_btn.clicked.connect(self._remove)
        back_btn = QPushButton("← Done")
        back_btn.clicked.connect(self.window.show_home)
        actions.addWidget(add_btn)
        actions.addWidget(edit_btn)
        actions.addWidget(del_btn)
        actions.addStretch(1)
        actions.addWidget(back_btn)
        root.addLayout(actions)

        self._refresh_programs(self.school_box.currentText())

    def on_enter(self) -> None:
        # Sync filters to the current session selection if set.
        if self.state.school:
            idx = self.school_box.findText(self.state.school)
            if idx >= 0:
                self.school_box.setCurrentIndex(idx)
        if self.state.program:
            idx = self.program_box.findText(self.state.program)
            if idx >= 0:
                self.program_box.setCurrentIndex(idx)
        self._reload()

    def _refresh_programs(self, school: str) -> None:
        self.program_box.clear()
        self.program_box.addItems(config.SCHOOL_PROGRAMS.get(school, []))
        self._reload()

    def _current_filters(self):
        return self.school_box.currentText(), self.program_box.currentText()

    def _reload(self) -> None:
        school, program = self._current_filters()
        if not school or not program:
            self.table.setRowCount(0)
            return
        self._students = self.state.db.get_students(school, program)
        self.table.setRowCount(len(self._students))
        for row, s in enumerate(self._students):
            values = [
                s.name,
                f"${s.tuition:,.2f}",
                f"${s.kit:,.2f}",
                s.start_date or "",
                f"{s.program_hours:,.2f}",
                s.status or "",
            ]
            for col, val in enumerate(values):
                item = QTableWidgetItem(val)
                item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsEditable)
                self.table.setItem(row, col, item)

    def _selected_student(self):
        rows = self.table.selectionModel().selectedRows()
        if not rows:
            return None
        return self._students[rows[0].row()]

    def _add(self) -> None:
        school, program = self._current_filters()
        dlg = StudentDialog(self, school, program)
        if dlg.exec():
            self.state.db.add_student(dlg.result_student())
            self._reload()

    def _edit(self) -> None:
        student = self._selected_student()
        if not student:
            QMessageBox.information(self, "Edit", "Select a student first.")
            return
        school, program = self._current_filters()
        dlg = StudentDialog(self, school, program, student=student)
        if dlg.exec():
            self.state.db.update_student(dlg.result_student())
            self._reload()

    def _remove(self) -> None:
        student = self._selected_student()
        if not student:
            QMessageBox.information(self, "Remove", "Select a student first.")
            return
        confirm = QMessageBox.question(
            self, "Remove student",
            f"Remove {student.name} from the roster? This cannot be undone.",
        )
        if confirm == QMessageBox.StandardButton.Yes:
            self.state.db.delete_student(student.id)
            self._reload()
