"""Metallurgical recovery calculation."""

import warnings


def metal_recovery(feed_assay: float, tail_assay: float, concentrate_assay: float) -> float:
    """Calculate metallurgical recovery using the two-product formula.

    Deprecated: use :func:`metalurgia.balance.two_product_recovery`, the same formula
    as a fraction with its sd and a cited source (decision record 024). This function
    emits a ``DeprecationWarning``.

    Args:
        feed_assay: Feed assay (%).
        tail_assay: Tail assay (%).
        concentrate_assay: Concentrate assay (%).

    Returns:
        Recovery (%).
    """
    warnings.warn(
        "metalurgia.metal_recovery is deprecated; use "
        "metalurgia.balance.two_product_recovery(feed=..., concentrate=..., tail=...), "
        "which returns a fraction (not %) with its sd",
        DeprecationWarning,
        stacklevel=2,
    )
    if feed_assay <= 0:
        raise ValueError(f"feed_assay must be > 0, got {feed_assay}")
    if tail_assay < 0:
        raise ValueError(f"tail_assay must be >= 0, got {tail_assay}")
    if concentrate_assay <= tail_assay:
        raise ValueError(
            f"concentrate_assay ({concentrate_assay}) must be > tail_assay ({tail_assay})"
        )
    if feed_assay <= tail_assay:
        raise ValueError(f"feed_assay ({feed_assay}) must be > tail_assay ({tail_assay})")
    # Two-product recovery formula (derived from mass balance):
    #   R = 100 * c*(f - t) / (f*(c - t))
    # where f=feed, c=concentrate, t=tail assays.
    # Represents the fraction of the valuable metal that reports
    # to the concentrate stream.
    return (
        100
        * (concentrate_assay * (feed_assay - tail_assay))
        / (feed_assay * (concentrate_assay - tail_assay))
    )
