"""Plitt hydrocyclone model (``classification.hydrocyclone.plitt``).

Plitt (1976) as modified by Flintoff, Plitt and Turak (1987), in the form of NAPIER1996
Eqs 12.36–12.39, with the products of KING2001 Eqs 4.162–4.167 and the Rosin-Rammler
partition curve of :mod:`metalurgia.units.classification.partition`. Model card:
``docs/models/classification.hydrocyclone.plitt.md``.

References:
    NAPIER1996 Eqs 12.36–12.39 (p. 315); ZHAO2023 Eqs 1–4 (p. 3) and Table 1 (p. 6,
    validity range); KING2001 Eqs 4.161–4.169
    (pp. 121–123); WILLS2006 Eq. 9.17 (p. 216); WILLS2016 Eq. 9.22 (p. 211, printed
    with exp(0.06 Cv) instead of 0.063); PLITT1976; FLINTOFF1987.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any

import numpy as np

from metalurgia.core._validation import in_closed_range, positive
from metalurgia.core.stream import Stream
from metalurgia.units.base import (
    AccuracyStatement,
    ModelInfo,
    Unit,
    UnitParams,
    UnitResult,
    ValidityIssue,
    ValidityRange,
    check_ranges,
)
from metalurgia.units.classification.partition import (
    _classify,
    class_sizes_um,
    rosin_rammler_corrected_partition,
)

__all__ = ["PlittHydrocyclone", "PlittHydrocycloneParams", "water_recovery_from_flow_split"]


def water_recovery_from_flow_split(
    *, flow_split: float, feed_solids_vol_frac: float, corrected_recovery_frac: float
) -> float:
    """Water recovery to underflow (= bypass) from the volumetric flow split.

    KING2001 Eqs 4.162–4.167 (pp. 121–122): ``Rv = S / (1 + S)`` and, with the bypass
    equal to the water recovery ``Rf``, ``Rf = (Rv − φ E) / (1 − φ E)``, where ``φ`` is
    the solids volume fraction of the feed and ``E = Σ c(dᵢ) pᵢ`` the solids recovery
    of the corrected curve. Not clipped: a negative value means the flow split cannot
    carry the classified solids.

    Args:
        flow_split: ``S``, underflow over overflow volumetric pulp flow (>= 0).
        feed_solids_vol_frac: ``φ``, in [0, 1).
        corrected_recovery_frac: ``E``, in [0, 1].

    Examples:
        >>> round(water_recovery_from_flow_split(flow_split=1.0, feed_solids_vol_frac=0.2,
        ...                                      corrected_recovery_frac=0.6), 4)
        0.4318
    """
    s = flow_split
    if not isinstance(s, (int, float)) or isinstance(s, bool) or not s >= 0:
        raise ValueError(f"flow_split must be a number >= 0, got {flow_split!r}")
    phi = in_closed_range(feed_solids_vol_frac, "feed_solids_vol_frac", 0.0, 1.0)
    if phi >= 1.0:
        raise ValueError("feed_solids_vol_frac must be < 1 (the feed must carry water)")
    e = in_closed_range(corrected_recovery_frac, "corrected_recovery_frac", 0.0, 1.0)
    rv = s / (1.0 + s) if math.isfinite(s) else 1.0
    return (rv - phi * e) / (1.0 - phi * e)


@dataclass(frozen=True, kw_only=True)
class PlittHydrocycloneParams(UnitParams):
    """Geometry and calibration of :class:`PlittHydrocyclone` (lengths in m).

    Args:
        diameter_m: Cyclone diameter ``Dc``.
        inlet_diameter_m: Inlet diameter ``Di`` (circle of the same area as the inlet).
        vortex_finder_diameter_m: Vortex finder diameter ``Do``.
        apex_diameter_m: Apex (spigot) diameter ``Du``.
        free_vortex_height_m: ``h``, from the end of the vortex finder to the apex.
        n_cyclones: Identical cyclones in parallel sharing the feed (>= 1).
        f1: Calibration factor of the cut size (Eq. 12.36), default 1.
        f2: Calibration factor of the sharpness (Eq. 12.37), default 1.
        f3: Calibration factor of the pressure drop (Eq. 12.38), default 1.
        f4: Calibration factor of the flow split (Eq. 12.39), default 1.
        hydrodynamic_exponent: ``k`` of Eq. 12.36 (0.5 for laminar flow).
        liquid_viscosity_cp: Liquid viscosity ``η`` (cP), default 1 (water).
    """

    diameter_m: float
    inlet_diameter_m: float
    vortex_finder_diameter_m: float
    apex_diameter_m: float
    free_vortex_height_m: float
    n_cyclones: int = 1
    f1: float = 1.0
    f2: float = 1.0
    f3: float = 1.0
    f4: float = 1.0
    hydrodynamic_exponent: float = 0.5
    liquid_viscosity_cp: float = 1.0

    def __post_init__(self) -> None:
        for name in (
            "diameter_m",
            "inlet_diameter_m",
            "vortex_finder_diameter_m",
            "apex_diameter_m",
            "free_vortex_height_m",
            "f1",
            "f2",
            "f3",
            "f4",
            "hydrodynamic_exponent",
            "liquid_viscosity_cp",
        ):
            positive(getattr(self, name), name)
        n: Any = self.n_cyclones
        if isinstance(n, float) and n.is_integer():  # 2.0 from JSON or a calculation
            n = int(n)
            object.__setattr__(self, "n_cyclones", n)
        if isinstance(n, bool) or not isinstance(n, int) or n < 1:
            raise ValueError(f"n_cyclones must be an integer >= 1, got {n!r}")
        if self.vortex_finder_diameter_m >= self.diameter_m:
            raise ValueError("vortex_finder_diameter_m must be smaller than diameter_m")
        if self.apex_diameter_m >= self.diameter_m:
            raise ValueError("apex_diameter_m must be smaller than diameter_m")


class PlittHydrocyclone(Unit):
    """Hydrocyclone battery predicted from geometry and feed with Plitt's model.

    The feed pulp flow is shared equally by ``n_cyclones``. Products ``overflow`` and
    ``underflow`` (totals of the battery). Quantities: ``pressure_kpa``, ``d50c_um``,
    ``m``, ``flow_split``, ``volume_to_underflow_frac`` (``Rv``),
    ``water_to_underflow_frac`` (``Rf``, also the bypass), ``feed_m3h_per_cyclone`` and
    ``solids_to_underflow_frac``.

    Raises:
        ValueError: From ``run`` if the feed carries no solids or water, or its solids
            are not denser than water.

    References:
        NAPIER1996 Eqs 12.36–12.39 (p. 315); KING2001 Eqs 4.162–4.169 (pp. 121–123).

    Examples:
        >>> from metalurgia.core import SizeSeries
        >>> feed = Stream.from_passing(size_series=SizeSeries.sqrt2(top_um=850, n_sieves=10),
        ...     passing_pct=[97, 90, 80, 68, 56, 46, 37, 30, 24, 19], solids_tph=150,
        ...     solids_pct=55, solids_density_tm3=2.7)
        >>> cyclone = PlittHydrocyclone(params=PlittHydrocycloneParams(diameter_m=0.381,
        ...     inlet_diameter_m=0.1, vortex_finder_diameter_m=0.13, apex_diameter_m=0.07,
        ...     free_vortex_height_m=1.2, n_cyclones=2))
        >>> q = cyclone.run(feed).quantities
        >>> round(q["pressure_kpa"], 1), round(q["d50c_um"], 1), round(q["m"], 2)
        (82.5, 197.6, 1.45)
    """

    info = ModelInfo(
        model_id="classification.hydrocyclone.plitt",
        name="Plitt hydrocyclone model (Flintoff et al. 1987 form)",
        family="classification",
        maturity="N0",
        sources=("PLITT1976", "FLINTOFF1987", "NAPIER1996", "KING2001", "WILLS2016", "ZHAO2023"),
        products=("overflow", "underflow"),
        api=tuple(
            "metalurgia.units.classification." + name
            for name in (
                "PlittHydrocyclone",
                "PlittHydrocycloneParams",
                "water_recovery_from_flow_split",
            )
        ),
        expected_accuracy=tuple(
            AccuracyStatement(
                kind="literature",
                metric=metric,
                value=value,
                conditions=(
                    "ZHAO2023 laboratory hydrocyclone tests with quartz feed sample F1; "
                    "Flintoff calibration factors fitted on one base run (No. 1). With "
                    "other feed size distributions and the same factors the errors are "
                    "larger (not quantified)"
                ),
                source="ZHAO2023",
                locator="p. 8, Section 4 and Fig. 7",
            )
            for metric, value in (
                (
                    "Relative error of the predicted pressure drop, corrected cut size "
                    "d50c and sharpness m against the measured ones",
                    "under 15 %",
                ),
                (
                    "Relative error of the predicted flow split S against the measured one",
                    "mainly within ±30 %",
                ),
            )
        ),
        ranges=tuple(
            ValidityRange(variable=name, low=low, high=high, unit=unit, source="ZHAO2023")
            for name, low, high, unit in (
                # Ranges of Plitt's database, ZHAO2023 Table 1 (p. 6).
                ("diameter_m", 0.031, 0.508, "m"),
                ("inlet_to_diameter_ratio", 0.14, 0.30, "-"),
                ("vortex_finder_to_diameter_ratio", 0.12, 0.53, "-"),
                ("apex_to_diameter_ratio", 0.06, 0.40, "-"),
                ("free_vortex_height_to_diameter_ratio", 0.95, 5.52, "-"),
                ("feed_solids_vol_frac", 0.0, 0.47, "-"),
                ("pressure_kpa", 17.0, 200.0, "kPa"),
            )
        ),
    )
    params_type = PlittHydrocycloneParams

    def _simulate(self, feed: Stream) -> UnitResult:
        p: PlittHydrocycloneParams = self.params
        if feed.total_solids_tph <= 0 or feed.water_m3h <= 0:
            raise ValueError("feed must carry solids and water for the Plitt model")
        rho_s = feed.solids_density_tm3
        if rho_s <= 1.0:
            raise ValueError("feed solids_density_tm3 must exceed 1 (water) for the Plitt model")
        # Plitt's units: cm, L/min per cyclone, kPa, g/cm³, Cv in %.
        dc, di = 100 * p.diameter_m, 100 * p.inlet_diameter_m
        do, du = 100 * p.vortex_finder_diameter_m, 100 * p.apex_diameter_m
        h = 100 * p.free_vortex_height_m
        q_m3h = feed.pulp_m3h / p.n_cyclones
        q = q_m3h * 1000.0 / 60.0
        cv = feed.solids_vol_pct
        rho_p = feed.pulp_density_tm3
        pressure = (
            p.f3
            * 1.88
            * q**1.8
            * math.exp(0.0055 * cv)
            / (dc**0.37 * di**0.94 * h**0.28 * (du**2 + do**2) ** 0.87)
        )  # NAPIER1996 Eq. 12.38
        split = (
            p.f4
            * 18.62
            * rho_p**0.24
            * (du / do) ** 3.31
            * h**0.54
            * (du**2 + do**2) ** 0.36
            * math.exp(0.0054 * cv)
            / (dc**1.11 * pressure**0.24)
        )  # NAPIER1996 Eq. 12.39
        d50c = (
            p.f1
            * 39.7
            * dc**0.46
            * di**0.6
            * do**1.21
            * p.liquid_viscosity_cp**0.5
            * math.exp(0.063 * cv)
            / (du**0.71 * h**0.38 * q**0.45 * ((rho_s - 1.0) / 1.6) ** p.hydrodynamic_exponent)
        )  # NAPIER1996 Eq. 12.36
        sharpness = (
            p.f2 * 1.94 * math.exp(-1.58 * split / (1.0 + split)) * (dc**2 * h / q) ** 0.15
        )  # KING2001 Eq. 4.169 (NAPIER1996 Eq. 12.37; see the model card)

        sizes = class_sizes_um(feed.size_series)
        corrected = rosin_rammler_corrected_partition(size_um=sizes, d50c_um=d50c, m=sharpness)
        # A weighted mean of values in [0, 1]; the sum can round one ulp above 1.
        recovery = min(float(np.dot(corrected, feed.retained_frac)), 1.0)
        phi = cv / 100.0
        raw_rf = water_recovery_from_flow_split(
            flow_split=split, feed_solids_vol_frac=phi, corrected_recovery_frac=recovery
        )
        checked = {
            "diameter_m": p.diameter_m,
            "inlet_to_diameter_ratio": p.inlet_diameter_m / p.diameter_m,
            "vortex_finder_to_diameter_ratio": p.vortex_finder_diameter_m / p.diameter_m,
            "apex_to_diameter_ratio": p.apex_diameter_m / p.diameter_m,
            "free_vortex_height_to_diameter_ratio": p.free_vortex_height_m / p.diameter_m,
            "feed_solids_vol_frac": phi,
            "pressure_kpa": pressure,
        }
        issues = check_ranges(self.info.ranges, checked)
        rf = min(max(raw_rf, 0.0), 1.0)
        if rf != raw_rf:
            issues.append(
                ValidityIssue(
                    kind="clipped",
                    variable="water_to_underflow_frac",
                    value=raw_rf,
                    low=0.0,
                    high=1.0,
                    source="KING2001",
                    message=(
                        f"water_to_underflow_frac = {raw_rf:.4g}: the predicted flow split "
                        f"({split:.4g}) cannot carry the classified solids (KING2001 "
                        "Eq. 4.167); it is clipped to [0, 1] and the underflow is likely "
                        "roping"
                    ),
                )
            )
        return _classify(
            unit=self,
            feed=feed,
            corrected=corrected,
            sizes=sizes,
            water_to_underflow=rf,
            fines_bypass=rf,
            coarse_bypass=0.0,
            quantities={
                "pressure_kpa": pressure,
                "d50c_um": d50c,
                "m": sharpness,
                "flow_split": split,
                "volume_to_underflow_frac": split / (1.0 + split),
                "water_to_underflow_frac": rf,
                "feed_m3h_per_cyclone": q_m3h,
            },
            issues=issues,
        )
