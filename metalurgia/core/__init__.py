"""Process-stream core: size series, streams and their basic operations (milestone H1).

- :class:`SizeSeries`: sieve apertures in µm, descending; ``n`` sieves define ``n + 1``
  size classes (the last one is the pan).
- :class:`Stream`: primary quantities only (solids per size class in t/h, water in m³/h,
  solids density in t/m³, optional assays per class and element), derived properties
  (percent solids, pulp density, P80, global assays…) and operations (:func:`mix`,
  split by fraction or partition curve, add or remove water).
- :mod:`metalurgia.core.pulp`: pulp density / percent solids relations.
- :mod:`metalurgia.core.psd`: passing-size interpolation, Rosin-Rammler and
  Gates-Gaudin-Schuhmann distributions and fits.

Design: decision records ``docs/decisions/003-especies-minerales.md`` and
``docs/decisions/007-diseno-stream.md``.
"""

from metalurgia.core.psd import (
    FIT_METHODS,
    GaudinSchuhmannFit,
    RosinRammlerFit,
    fit_gaudin_schuhmann,
    fit_rosin_rammler,
    gaudin_schuhmann_passing_pct,
    passing_size_um,
    rosin_rammler_passing_pct,
)
from metalurgia.core.pulp import (
    WATER_DENSITY_TM3,
    dilution_ratio,
    pulp_density_tm3,
    solids_concentration_gpl,
    solids_pct_from_concentration_gpl,
    solids_pct_from_pulp_density,
    solids_pct_from_vol_pct,
    solids_vol_pct,
)
from metalurgia.core.sizes import TYLER_MESHES, SizeSeries, tyler_opening_um
from metalurgia.core.stream import ASSAY_UNITS, Assay, Stream, StreamSplit, mix

__all__ = [
    "ASSAY_UNITS",
    "FIT_METHODS",
    "TYLER_MESHES",
    "WATER_DENSITY_TM3",
    "dilution_ratio",
    "Assay",
    "GaudinSchuhmannFit",
    "RosinRammlerFit",
    "SizeSeries",
    "Stream",
    "StreamSplit",
    "fit_gaudin_schuhmann",
    "fit_rosin_rammler",
    "gaudin_schuhmann_passing_pct",
    "mix",
    "passing_size_um",
    "pulp_density_tm3",
    "rosin_rammler_passing_pct",
    "solids_concentration_gpl",
    "solids_pct_from_concentration_gpl",
    "solids_pct_from_pulp_density",
    "solids_pct_from_vol_pct",
    "solids_vol_pct",
    "tyler_opening_um",
]
