"""Compatibility module. The rule layer now lives in ``ml.safety``:

- ``vital_validation``: measurement ranges, unit conversion, blood-pressure pairing (``clean``)
- ``red_flags``: phrase patterns, normalisation and negation (``PATTERNS``, ``present``)
- ``escalation_rules``: hard-coded escalation that overrides the model (``rules``)
- ``abstention``: "cannot assess, send to nurse now" criteria (``review_reason``)
"""

from .safety.abstention import EMPTY, review_reason
from .safety.escalation_rules import rules
from .safety.red_flags import (
    CHEST_NOT_CARDIAC,
    FEVER,
    NEG,
    NEG_AFTER,
    PATTERNS,
    SWEAT,
    SWEAT_COMPANION,
    normal,
    present,
)
from .safety.vital_validation import RANGES, clean

__all__ = [
    "CHEST_NOT_CARDIAC", "EMPTY", "FEVER", "NEG", "NEG_AFTER", "PATTERNS", "RANGES", "SWEAT",
    "SWEAT_COMPANION", "clean", "normal", "present", "review_reason", "rules",
]
