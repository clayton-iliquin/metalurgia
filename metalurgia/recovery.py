"""Metallurgical recovery calculation."""


def metal_recovery(
    feed_assay: float, tail_assay: float, concentrate_assay: float
) -> float:
    """Calculate metallurgical recovery using the two-product formula.

    Args:
        feed_assay: Feed assay (%).
        tail_assay: Tail assay (%).
        concentrate_assay: Concentrate assay (%).

    Returns:
        Recovery (%).
    """
    if feed_assay <= 0:
        raise ValueError(f"feed_assay must be > 0, got {feed_assay}")
    if tail_assay < 0:
        raise ValueError(f"tail_assay must be >= 0, got {tail_assay}")
    if concentrate_assay <= tail_assay:
        raise ValueError(
            f"concentrate_assay ({concentrate_assay}) must be > tail_assay ({tail_assay})"
        )
    if feed_assay <= tail_assay:
        raise ValueError(
            f"feed_assay ({feed_assay}) must be > tail_assay ({tail_assay})"
        )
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
