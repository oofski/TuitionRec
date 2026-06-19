"""Local SQLite persistence (spec §9).

Stores the student roster, per-month values, confirmed name aliases and the
editable program-version mapping.  A single .db file lives in the app data
directory (see config.database_path()).  All state the app needs to carry
forward between months lives here.
"""
from __future__ import annotations

import sqlite3
from datetime import datetime
from typing import List, Optional

from . import config
from .models import Student

SCHEMA = """
CREATE TABLE IF NOT EXISTS students (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    school TEXT NOT NULL,
    program TEXT NOT NULL,
    tuition REAL DEFAULT 0,
    kit REAL DEFAULT 0,
    start_date TEXT,
    program_hours REAL DEFAULT 1000,
    status TEXT DEFAULT 'Active',
    created_at TEXT,
    updated_at TEXT
);

CREATE TABLE IF NOT EXISTS monthly_data (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    student_id INTEGER REFERENCES students(id) ON DELETE CASCADE,
    month TEXT NOT NULL,            -- 'YYYY-MM'
    prior_paid REAL DEFAULT 0,      -- Col H
    current_paid REAL DEFAULT 0,    -- Col I
    prior_hours REAL DEFAULT 0,     -- Col P
    current_hours REAL DEFAULT 0,   -- Col Q
    extra_charge REAL DEFAULT 0,    -- Col G
    ar_ledger_pymt REAL,            -- Col Y (NULL = blank)
    prior_adj REAL DEFAULT 0,       -- Col K
    created_at TEXT,
    UNIQUE(student_id, month)
);

CREATE TABLE IF NOT EXISTS name_aliases (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    canonical_name TEXT NOT NULL,
    alias TEXT NOT NULL,
    source TEXT,                    -- 'QB' or 'Advantage'
    confirmed_by_user INTEGER DEFAULT 0,
    UNIQUE(alias, source)
);

CREATE TABLE IF NOT EXISTS program_version_map (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    advantage_version TEXT NOT NULL,   -- keyword to match
    program_name TEXT NOT NULL,
    school TEXT                        -- NULL = applies to all schools
);

CREATE TABLE IF NOT EXISTS meta (
    key TEXT PRIMARY KEY,
    value TEXT
);

CREATE INDEX IF NOT EXISTS idx_students_sp ON students(school, program);
CREATE INDEX IF NOT EXISTS idx_monthly_student ON monthly_data(student_id, month);
"""


class Database:
    """Thin wrapper around a sqlite3 connection with domain helpers."""

    def __init__(self, path: Optional[str] = None):
        self.path = path or config.database_path()
        self.conn = sqlite3.connect(self.path)
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA foreign_keys = ON")
        self._init_schema()

    # -- lifecycle ------------------------------------------------------- #
    def _init_schema(self) -> None:
        self.conn.executescript(SCHEMA)
        self.conn.commit()
        self._seed_program_version_map()

    def close(self) -> None:
        self.conn.close()

    def __enter__(self) -> "Database":
        return self

    def __exit__(self, *exc) -> None:
        self.close()

    @staticmethod
    def _now() -> str:
        return datetime.utcnow().isoformat(timespec="seconds")

    # -- meta ------------------------------------------------------------ #
    def get_meta(self, key: str, default: Optional[str] = None) -> Optional[str]:
        row = self.conn.execute("SELECT value FROM meta WHERE key=?", (key,)).fetchone()
        return row["value"] if row else default

    def set_meta(self, key: str, value: str) -> None:
        self.conn.execute(
            "INSERT INTO meta(key, value) VALUES(?, ?) "
            "ON CONFLICT(key) DO UPDATE SET value=excluded.value",
            (key, str(value)),
        )
        self.conn.commit()

    def has_baseline(self) -> bool:
        return self.get_meta("baseline_loaded") == "1"

    def mark_baseline_loaded(self) -> None:
        self.set_meta("baseline_loaded", "1")

    # -- program version map -------------------------------------------- #
    def _seed_program_version_map(self) -> None:
        count = self.conn.execute(
            "SELECT COUNT(*) AS c FROM program_version_map"
        ).fetchone()["c"]
        if count:
            return
        self.conn.executemany(
            "INSERT INTO program_version_map(advantage_version, program_name, school) "
            "VALUES(?, ?, NULL)",
            [(kw, prog) for prog, kw in config.DEFAULT_PROGRAM_VERSION_MAP],
        )
        self.conn.commit()

    def program_version_rules(self) -> List[tuple]:
        """Return mapping rules as (program_name, keyword) for program_map."""
        rows = self.conn.execute(
            "SELECT program_name, advantage_version FROM program_version_map ORDER BY id"
        ).fetchall()
        return [(r["program_name"], r["advantage_version"]) for r in rows]

    # -- students -------------------------------------------------------- #
    def _row_to_student(self, row: sqlite3.Row) -> Student:
        return Student(
            id=row["id"],
            name=row["name"],
            school=row["school"],
            program=row["program"],
            tuition=row["tuition"] or 0.0,
            kit=row["kit"] or 0.0,
            start_date=row["start_date"],
            program_hours=row["program_hours"] or config.DEFAULT_PROGRAM_HOURS,
            status=row["status"] or "Active",
        )

    def add_student(self, student: Student) -> int:
        now = self._now()
        cur = self.conn.execute(
            "INSERT INTO students(name, school, program, tuition, kit, start_date, "
            "program_hours, status, created_at, updated_at) "
            "VALUES(?,?,?,?,?,?,?,?,?,?)",
            (
                student.name, student.school, student.program, student.tuition,
                student.kit, student.start_date, student.program_hours,
                student.status, now, now,
            ),
        )
        self.conn.commit()
        return cur.lastrowid

    def update_student(self, student: Student) -> None:
        self.conn.execute(
            "UPDATE students SET name=?, school=?, program=?, tuition=?, kit=?, "
            "start_date=?, program_hours=?, status=?, updated_at=? WHERE id=?",
            (
                student.name, student.school, student.program, student.tuition,
                student.kit, student.start_date, student.program_hours,
                student.status, self._now(), student.id,
            ),
        )
        self.conn.commit()

    def delete_student(self, student_id: int) -> None:
        self.conn.execute("DELETE FROM students WHERE id=?", (student_id,))
        self.conn.commit()

    def get_students(
        self, school: Optional[str] = None, program: Optional[str] = None
    ) -> List[Student]:
        sql = "SELECT * FROM students"
        params: list = []
        clauses = []
        if school:
            clauses.append("school=?")
            params.append(school)
        if program:
            clauses.append("program=?")
            params.append(program)
        if clauses:
            sql += " WHERE " + " AND ".join(clauses)
        sql += " ORDER BY name"
        rows = self.conn.execute(sql, params).fetchall()
        return [self._row_to_student(r) for r in rows]

    def get_student(self, student_id: int) -> Optional[Student]:
        row = self.conn.execute(
            "SELECT * FROM students WHERE id=?", (student_id,)
        ).fetchone()
        return self._row_to_student(row) if row else None

    # -- monthly data ---------------------------------------------------- #
    def upsert_monthly(self, student_id: int, month: str, **values) -> None:
        """Insert or update a monthly_data row for (student_id, month)."""
        fields = {
            "prior_paid": 0.0, "current_paid": 0.0, "prior_hours": 0.0,
            "current_hours": 0.0, "extra_charge": 0.0, "ar_ledger_pymt": None,
            "prior_adj": 0.0,
        }
        fields.update({k: v for k, v in values.items() if k in fields})
        self.conn.execute(
            "INSERT INTO monthly_data(student_id, month, prior_paid, current_paid, "
            "prior_hours, current_hours, extra_charge, ar_ledger_pymt, prior_adj, "
            "created_at) VALUES(?,?,?,?,?,?,?,?,?,?) "
            "ON CONFLICT(student_id, month) DO UPDATE SET "
            "prior_paid=excluded.prior_paid, current_paid=excluded.current_paid, "
            "prior_hours=excluded.prior_hours, current_hours=excluded.current_hours, "
            "extra_charge=excluded.extra_charge, ar_ledger_pymt=excluded.ar_ledger_pymt, "
            "prior_adj=excluded.prior_adj",
            (
                student_id, month, fields["prior_paid"], fields["current_paid"],
                fields["prior_hours"], fields["current_hours"], fields["extra_charge"],
                fields["ar_ledger_pymt"], fields["prior_adj"], self._now(),
            ),
        )
        self.conn.commit()

    def get_monthly(self, student_id: int, month: str) -> Optional[dict]:
        row = self.conn.execute(
            "SELECT * FROM monthly_data WHERE student_id=? AND month=?",
            (student_id, month),
        ).fetchone()
        return dict(row) if row else None

    # -- name aliases ---------------------------------------------------- #
    def add_alias(self, canonical_name: str, alias: str, source: str,
                  confirmed: bool = True) -> None:
        self.conn.execute(
            "INSERT INTO name_aliases(canonical_name, alias, source, confirmed_by_user) "
            "VALUES(?,?,?,?) ON CONFLICT(alias, source) DO UPDATE SET "
            "canonical_name=excluded.canonical_name, "
            "confirmed_by_user=excluded.confirmed_by_user",
            (canonical_name, alias, source, 1 if confirmed else 0),
        )
        self.conn.commit()

    def get_aliases(self) -> dict:
        """Return {normalised_alias: normalised_canonical_name}."""
        from .matching import normalize_name

        rows = self.conn.execute(
            "SELECT canonical_name, alias FROM name_aliases"
        ).fetchall()
        return {normalize_name(r["alias"]): normalize_name(r["canonical_name"]) for r in rows}

    # -- carry-forward --------------------------------------------------- #
    def roll_forward(self, from_month: str, to_month: str,
                     school: Optional[str] = None, program: Optional[str] = None) -> int:
        """Copy current_paid -> prior_paid and current_hours -> prior_hours
        and New Adj (prior_adj) into the next month (spec §9).

        Returns the number of student-months created/updated.
        """
        students = self.get_students(school, program)
        count = 0
        for s in students:
            prev = self.get_monthly(s.id, from_month)
            if not prev:
                continue
            # New Adj (Col L) = J - K is recomputed by the engine; here we carry
            # the recorded prior_adj forward unchanged unless the caller supplied
            # an updated value via monthly_data.
            self.upsert_monthly(
                s.id,
                to_month,
                prior_paid=round((prev["current_paid"] or 0.0) + (prev["prior_paid"] or 0.0), 2),
                prior_hours=round((prev["current_hours"] or 0.0) + (prev["prior_hours"] or 0.0), 2),
                prior_adj=prev.get("prior_adj") or 0.0,
            )
            count += 1
        return count
