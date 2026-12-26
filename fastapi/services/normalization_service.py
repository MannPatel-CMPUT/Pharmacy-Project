"""Deterministic medication normalization and alias matching."""

from __future__ import annotations

import re
from typing import Optional
from sqlalchemy.orm import Session

from database import DrugAlias

_SPLIT_PATTERN = re.compile(r"[,;\n]")
_NON_ALNUM_PATTERN = re.compile(r"[^a-z0-9\s-]")
_THOUSANDS_PATTERN = re.compile(r"(?<=\d),(?=\d{3}(?!\d))")

_UNIT = r"(?:mg|mcg|µg|ug|g|grams?|ml|units?|iu|meq|mmol|%)"
# 5mg, 2.5 mg, 100 units/ml, 5 mg/325 mg. A number without a unit is kept, as in vitamin b12.
_DOSE_PATTERN = re.compile(
    rf"(?<![\w-])\d+(?:\.\d+)?\s*{_UNIT}(?:\s*/\s*(?:\d+(?:\.\d+)?\s*)?(?:{_UNIT}|h|hr|hour|day|dose))?(?!\w)",
    re.IGNORECASE,
)
_TIMING_PATTERN = re.compile(
    r"\b(?:(?:every|q)\s*\d+\s*(?:hours?|hrs?|h|days?)|(?:a|per) day|at bedtime|as needed|by mouth)\b",
    re.IGNORECASE,
)
# Only removed from the end, so a second drug in the same entry is never dropped silently.
_DIRECTION_WORDS = frozenset(
    "tablet tablets tab tabs capsule capsules cap caps pill pills po prn qd od bid tid qid qhs "
    "daily nightly weekly once twice".split()
)

CLASS_TO_DRUGS: dict[str, list[str]] = {
    "nsaids": ["ibuprofen", "naproxen", "aspirin"],
    "nsaid": ["ibuprofen", "naproxen", "aspirin"],
    "opioids": ["hydrocodone", "oxycodone", "morphine"],
    "opioid": ["hydrocodone", "oxycodone", "morphine"],
    "benzodiazepines": ["alprazolam", "lorazepam", "diazepam"],
    "benzodiazepine": ["alprazolam", "lorazepam", "diazepam"],
}

# The large dataset and the seed list use different names for the same drug.
SYNONYMS: list[set[str]] = [{"aspirin", "asa", "acetylsalicylic acid"}]

_DRUG_TO_CLASSES: dict[str, set[str]] = {}
for class_name, members in CLASS_TO_DRUGS.items():
    for member in members:
        _DRUG_TO_CLASSES.setdefault(member, set()).add(class_name)


def normalize_token(value: str) -> str:
    cleaned = _NON_ALNUM_PATTERN.sub("", (value or "").strip().lower())
    return " ".join(cleaned.split())


def split_medications(raw_medications: Optional[str]) -> list[str]:
    if not raw_medications:
        return []
    parts = _SPLIT_PATTERN.split(_THOUSANDS_PATTERN.sub("", raw_medications))
    return [name for name in (_drug_name(part) for part in parts) if name]


def _drug_name(entry: str) -> str:
    """The medicine in one entry, without its dose or directions: 'Warfarin 5 mg daily' -> 'warfarin'."""
    words = normalize_token(_TIMING_PATTERN.sub(" ", _DOSE_PATTERN.sub(" ", entry))).split()
    while len(words) > 1 and words[-1] in _DIRECTION_WORDS:
        words.pop()
    return " ".join(words)


def resolve_alias(db: Session, token: str) -> str:
    if not token:
        return token
    alias = db.query(DrugAlias).filter(DrugAlias.alias == token).first()
    if alias and alias.drug:
        return alias.drug.generic_name
    return token


def normalize_and_match(raw_medications: Optional[str], db: Session) -> list[str]:
    normalized = split_medications(raw_medications)
    return [resolve_alias(db, token) for token in normalized]


def expanded_terms_for_matching(term: str) -> list[str]:
    """Expand class/member names for deterministic matching fallbacks."""
    token = normalize_token(term)
    if not token:
        return []

    expanded: set[str] = {token}
    if token in CLASS_TO_DRUGS:
        expanded.update(CLASS_TO_DRUGS[token])
    for names in SYNONYMS:
        if token in names:
            expanded.update(names)
    for name in tuple(expanded):
        expanded.update(_DRUG_TO_CLASSES.get(name, set()))
    return sorted(expanded)
