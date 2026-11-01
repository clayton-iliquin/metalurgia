"""Size classification: partition curves and hydrocyclones (milestone H2).

- Partition curves with bypass, as functions and as units:
  :class:`WhitenClassifier` (``classification.partition.whiten``, JK 210/211) and
  :class:`PlittClassifier` (``classification.partition.plitt``).
- Measured partition of a reconciled survey (:func:`partition_from_streams`,
  :func:`split_summary`) and minimal fits of both curves (:func:`fit_whiten`,
  :func:`fit_plitt`, and from streams :func:`fit_whiten_from_streams`,
  :func:`fit_plitt_from_streams`), whose results give unit parameters (``to_params``).
- :class:`PlittHydrocyclone` (``classification.hydrocyclone.plitt``).

Partition convention: fraction of each size class of the feed that reports to the
underflow. Model cards in ``docs/models/classification.*.md``.
"""

from metalurgia.units.classification.hydrocyclone import (
    PlittHydrocyclone,
    PlittHydrocycloneParams,
    water_recovery_from_flow_split,
)
from metalurgia.units.classification.partition import (
    PartitionFit,
    PlittClassifier,
    PlittCurveParams,
    SplitSummary,
    StreamPartitionFit,
    WhitenClassifier,
    WhitenParams,
    actual_partition,
    class_sizes_um,
    corrected_partition,
    d50c_for_solids_density,
    fit_plitt,
    fit_plitt_from_streams,
    fit_whiten,
    fit_whiten_from_streams,
    logistic_corrected_partition,
    partition_from_streams,
    rosin_rammler_corrected_partition,
    split_summary,
    whiten_beta_star,
    whiten_corrected_partition,
)

__all__ = [
    "PartitionFit",
    "PlittClassifier",
    "PlittCurveParams",
    "PlittHydrocyclone",
    "PlittHydrocycloneParams",
    "SplitSummary",
    "StreamPartitionFit",
    "WhitenClassifier",
    "WhitenParams",
    "actual_partition",
    "class_sizes_um",
    "corrected_partition",
    "d50c_for_solids_density",
    "fit_plitt",
    "fit_plitt_from_streams",
    "fit_whiten",
    "fit_whiten_from_streams",
    "logistic_corrected_partition",
    "partition_from_streams",
    "rosin_rammler_corrected_partition",
    "split_summary",
    "whiten_beta_star",
    "water_recovery_from_flow_split",
    "whiten_corrected_partition",
]
