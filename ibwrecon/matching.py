"""Fuzzy name matching across QuickBooks, Advantage and the roster (spec §6.3).

Names appear in different formats across systems ('Last, First' vs 'Last,First'
vs slight typos).  This module normalises names and scores them, returning a
confidence bucket (green/amber/red).  Confirmed matches are persisted as
aliases by the caller so the same correction auto-applies next month.

RapidFuzz is used when available; otherwise a difflib-based fallback provides an
equivalent token_sort_ratio so the logic works (and is testable) without the
optional dependency.
"""
from __future__ import annotations

import re
from difflib import SequenceMatcher
from typing import List, Optional, Tuple

from .models import (
    MATCH_AMBER,
    MATCH_GREEN,
    MATCH_RED,
    MatchResult,
    Student,
)

# Confidence thresholds (spec §6.3).
AUTO_MATCH_THRESHOLD = 85.0
REVIEW_THRESHOLD = 60.0

_PUNCT_RE = re.compile(r"[,\.\-_]+")
_WS_RE = re.compile(r"\s+")


def normalize_name(name: str) -> str:
    """Lowercase, strip punctuation (commas/periods/hyphens) and collapse space."""
    if not name:
        return ""
    text = name.lower()
    text = _PUNCT_RE.sub(" ", text)
    text = _WS_RE.sub(" ", text)
    return text.strip()


# --------------------------------------------------------------------------- #
# token_sort_ratio: prefer RapidFuzz, fall back to difflib.
# --------------------------------------------------------------------------- #
try:  # pragma: no cover - exercised indirectly depending on environment
    from rapidfuzz.fuzz import token_sort_ratio as _rf_token_sort_ratio

    def token_sort_ratio(a: str, b: str) -> float:
        return float(_rf_token_sort_ratio(a, b))

    USING_RAPIDFUZZ = True
except Exception:  # pragma: no cover
    USING_RAPIDFUZZ = False

    def _sorted_tokens(s: str) -> str:
        return " ".join(sorted(s.split()))

    def token_sort_ratio(a: str, b: str) -> float:
        a_s = _sorted_tokens(a)
        b_s = _sorted_tokens(b)
        if not a_s and not b_s:
            return 100.0
        return SequenceMatcher(None, a_s, b_s).ratio() * 100.0


def score_names(a: str, b: str) -> float:
    """Similarity score 0-100 between two raw names (normalised internally)."""
    na, nb = normalize_name(a), normalize_name(b)
    if na == nb and na != "":
        return 100.0
    return token_sort_ratio(na, nb)


def bucket_for(score: float) -> str:
    if score >= AUTO_MATCH_THRESHOLD:
        return MATCH_GREEN
    if score >= REVIEW_THRESHOLD:
        return MATCH_AMBER
    return MATCH_RED


def best_match(
    source_name: str,
    roster: List[Student],
    aliases: Optional[dict] = None,
) -> Tuple[Optional[Student], float]:
    """Find the best roster match for `source_name`.

    `aliases` maps a normalised alias -> canonical normalised name (confirmed
    corrections).  An alias hit is treated as an exact (100) match.
    Returns (student_or_None, score).
    """
    norm = normalize_name(source_name)
    if not roster:
        return None, 0.0

    # 1. Confirmed alias -> canonical name shortcut.
    if aliases:
        canonical = aliases.get(norm)
        if canonical:
            for student in roster:
                if normalize_name(student.name) == canonical:
                    return student, 100.0

    # 2. Exact normalised match.
    for student in roster:
        if normalize_name(student.name) == norm and norm != "":
            return student, 100.0

    # 3. Best fuzzy match.
    best_student: Optional[Student] = None
    best_score = 0.0
    for student in roster:
        s = token_sort_ratio(norm, normalize_name(student.name))
        if s > best_score:
            best_score = s
            best_student = student
    return best_student, best_score


def match_name(
    source_name: str,
    source: str,
    roster: List[Student],
    aliases: Optional[dict] = None,
) -> MatchResult:
    """Produce a `MatchResult` (with bucket) for one source name."""
    student, score = best_match(source_name, roster, aliases)
    bucket = bucket_for(score)
    matched = student if bucket != MATCH_RED else None
    return MatchResult(
        source_name=source_name,
        source=source,
        matched_student=matched,
        score=round(score, 1),
        bucket=bucket,
        confirmed=(bucket == MATCH_GREEN),
    )
