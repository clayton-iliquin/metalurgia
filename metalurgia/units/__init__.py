"""Equipment (unit) models built on the common ``Unit`` interface.

Every unit takes a ``Stream`` and returns a ``UnitResult`` with the product streams,
equipment quantities, the per-class partition and a validity report; parameters are
immutable objects kept separate from the unit (ROADMAP section 3.3, decision record 012).
Models are grouped by family in subpackages: :mod:`metalurgia.units.classification`
from milestone H2; mills in H3, the remaining families in H5 and dynamic models in H7.
"""

from metalurgia.units.base import (
    ACCURACY_KINDS,
    ISSUE_KINDS,
    MATURITY_LEVELS,
    AccuracyStatement,
    ModelInfo,
    Unit,
    UnitParams,
    UnitResult,
    ValidityIssue,
    ValidityRange,
    ValidityReport,
    check_ranges,
    registered_units,
    unit_from_dict,
)

__all__ = [
    "ACCURACY_KINDS",
    "ISSUE_KINDS",
    "MATURITY_LEVELS",
    "AccuracyStatement",
    "ModelInfo",
    "Unit",
    "UnitParams",
    "UnitResult",
    "ValidityIssue",
    "ValidityRange",
    "ValidityReport",
    "check_ranges",
    "registered_units",
    "unit_from_dict",
]
