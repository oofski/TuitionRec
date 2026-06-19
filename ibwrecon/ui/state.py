"""Shared mutable state for one reconciliation session.

A single AppState instance is created by the main window and passed to each
screen.  It holds the current selections, the parsed source data, the
name-match results and the computed reconciliation rows.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from typing import Dict, List, Optional

from ..database import Database
from ..models import AdvAttendance, MatchResult, QBPayment, ReconRow


@dataclass
class AppState:
    db: Database
    month: str = field(default_factory=lambda: date.today().strftime("%Y-%m"))
    school: str = "Milwaukee"
    program: str = "Barbering"

    qb_path: Optional[str] = None
    adv_path: Optional[str] = None
    qb_payments: List[QBPayment] = field(default_factory=list)
    adv_attendance: List[AdvAttendance] = field(default_factory=list)

    match_results: List[MatchResult] = field(default_factory=list)
    # normalised source name -> roster student id (confirmed matches)
    overrides: Dict[str, int] = field(default_factory=dict)

    recon_rows: List[ReconRow] = field(default_factory=list)
    output_path: Optional[str] = None

    def reset_session(self) -> None:
        self.qb_path = None
        self.adv_path = None
        self.qb_payments = []
        self.adv_attendance = []
        self.match_results = []
        self.overrides = {}
        self.recon_rows = []
        self.output_path = None
