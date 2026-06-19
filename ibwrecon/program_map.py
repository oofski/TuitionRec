"""Map Advantage 'Program Version' strings to reconciliation programs (spec §4).

The mapping is a list of (program, keyword) rules.  A version string maps to the
first program whose keyword it contains (case-insensitive).  Versions that only
match an IBTC skip token (and no real program) return None so they are skipped
in V1 rather than mis-filed.
"""
from __future__ import annotations

from typing import List, Optional, Tuple

from . import config

Rule = Tuple[str, str]  # (program_name, keyword)


def default_rules() -> List[Rule]:
    return list(config.DEFAULT_PROGRAM_VERSION_MAP)


def map_program_version(version: str, rules: Optional[List[Rule]] = None) -> Optional[str]:
    """Return the program name for an Advantage version string, or None to skip.

    `rules` defaults to the built-in mapping; pass the DB-loaded rules to honour
    user customisations.
    """
    if not version:
        return None
    if rules is None:
        rules = default_rules()
    text = version.lower()
    for program, keyword in rules:
        if keyword.lower() in text:
            return program
    return None  # no program keyword matched (e.g. IBTC legacy -> skip in V1)


def is_skipped_version(version: str) -> bool:
    """True if a version is a known-but-unmapped legacy version (e.g. IBTC)."""
    if not version:
        return False
    text = version.lower()
    return any(tok in text for tok in config.PROGRAM_VERSION_SKIP_TOKENS)
