"""Process streams: primary quantities, derived properties and basic operations.

The design is fixed by decision records 003 (assays by element, one solids density) and
007 (data model, immutability, operations, serialization, equality). In short:

- A :class:`Stream` stores only primary quantities: dry solids per size class (t/h),
  water (m³/h), solids density (t/m³) and optional assays per size class and element.
- Everything else (percent solids, pulp density, P80, global assays…) is computed on
  demand, so a stream can never be internally inconsistent (ROADMAP P3).
- Streams are immutable; every operation returns new streams.
"""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from types import MappingProxyType
from typing import Any

import numpy as np
from numpy.typing import NDArray

from metalurgia.core import psd, pulp
from metalurgia.core._validation import (
    check_keys,
    finite_float,
    float_array,
    frozen,
    in_closed_range,
    non_negative,
    positive,
)
from metalurgia.core.sizes import SizeSeries

__all__ = ["ASSAY_UNITS", "Assay", "Stream", "StreamSplit", "mix"]

#: Accepted assay units and the factor that turns each into a mass fraction.
ASSAY_UNITS: Mapping[str, float] = MappingProxyType({"%": 1e-2, "g/t": 1e-6, "ppm": 1e-6})

FloatArray = NDArray[np.float64]
ArrayLike = Sequence[float] | FloatArray


@dataclass(frozen=True, kw_only=True, eq=False)
class Assay:
    """Assays of one element by size class, in a declared unit (decision 003).

    Args:
        unit: ``"%"``, ``"g/t"`` or ``"ppm"``. Never converted by the library.
        values: One assay per size class, >= 0 and at most a mass fraction of 1
            (100 % or 10⁶ g/t).

    Raises:
        ValueError: If the unit is unknown or a value is negative or above a mass
            fraction of 1.

    Examples:
        >>> Assay(unit="%", values=[0.5, 0.7, 1.2]).values.tolist()
        [0.5, 0.7, 1.2]
    """

    unit: str
    values: FloatArray

    def __post_init__(self) -> None:
        if self.unit not in ASSAY_UNITS:
            raise ValueError(f"unit must be one of {sorted(ASSAY_UNITS)}, got {self.unit!r}")
        values = float_array(self.values, "values")
        maximum = 1.0 / ASSAY_UNITS[self.unit]
        if np.any(values < 0) or np.any(values > maximum):
            raise ValueError(
                f"values must be in [0, {maximum:g}] {self.unit} (a mass fraction from 0 to 1)"
            )
        object.__setattr__(self, "values", frozen(values))

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, Assay):
            return NotImplemented
        return self.unit == other.unit and np.array_equal(self.values, other.values)

    __hash__ = None  # type: ignore[assignment]

    def to_dict(self) -> dict[str, Any]:
        """JSON-ready representation: ``{"unit": ..., "values": [...]}``."""
        return {"unit": self.unit, "values": self.values.tolist()}


@dataclass(frozen=True)
class StreamSplit:
    """The two products of a split. ``first`` receives the fraction that was given."""

    first: Stream
    second: Stream


@dataclass(frozen=True, kw_only=True, eq=False)
class Stream:
    """A process stream: solids by size class, water, solids density and assays.

    Args:
        size_series: Sieve series shared by every stream of the circuit.
        solids_tph: Dry solids per size class (t/h), ``size_series.n_classes`` values
            >= 0. Class 0 is retained on the coarsest sieve, the last class is the pan.
        water_m3h: Water flow (m³/h), >= 0. Water density is 1 t/m³.
        solids_density_tm3: Density of the dry solids (t/m³), > 0.
        assays: Optional assays by element (``{"Cu": Assay(unit="%", values=[...])}``),
            each with one value per size class.

    Raises:
        ValueError: If any argument is physically impossible; the message names it.

    Examples:
        >>> series = SizeSeries(sizes_um=[1000, 500, 250])
        >>> feed = Stream(size_series=series, solids_tph=[0, 30, 40, 30], water_m3h=50,
        ...               solids_density_tm3=2.7)
        >>> feed.total_solids_tph, round(feed.solids_pct, 1), round(feed.pulp_density_tm3, 3)
        (100.0, 66.7, 1.723)
        >>> feed.passing_pct.tolist()
        [100.0, 70.0, 30.0]
    """

    size_series: SizeSeries
    solids_tph: FloatArray
    water_m3h: float
    solids_density_tm3: float
    assays: Mapping[str, Assay] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not isinstance(self.size_series, SizeSeries):
            raise ValueError(
                f"size_series must be a SizeSeries, got {type(self.size_series).__name__}"
            )
        n = self.size_series.n_classes
        solids = float_array(self.solids_tph, "solids_tph", length=n)
        if np.any(solids < 0):
            raise ValueError("solids_tph must be >= 0 in every size class")
        object.__setattr__(self, "solids_tph", frozen(solids))
        object.__setattr__(self, "water_m3h", non_negative(self.water_m3h, "water_m3h"))
        object.__setattr__(
            self, "solids_density_tm3", positive(self.solids_density_tm3, "solids_density_tm3")
        )
        if not isinstance(self.assays, Mapping):
            raise ValueError(f"assays must be a mapping, got {type(self.assays).__name__}")
        assays: dict[str, Assay] = {}
        for element, assay in self.assays.items():
            if not isinstance(element, str) or not element:
                raise ValueError(f"assays keys must be non-empty element names, got {element!r}")
            if not isinstance(assay, Assay):
                raise ValueError(f"assays[{element!r}] must be an Assay, got {assay!r}")
            if assay.values.size != n:
                raise ValueError(
                    f"assays[{element!r}] must have {n} values (one per size class), "
                    f"got {assay.values.size}"
                )
            assays[element] = assay
        object.__setattr__(self, "assays", MappingProxyType(assays))

    # ------------------------------------------------------------------ constructors
    @classmethod
    def from_retained(
        cls,
        *,
        size_series: SizeSeries,
        retained: ArrayLike,
        solids_tph: float,
        solids_density_tm3: float,
        water_m3h: float | None = None,
        solids_pct: float | None = None,
        dilution_ratio: float | None = None,
        assays: Mapping[str, Assay] | None = None,
    ) -> Stream:
        """Stream from the mass retained in each size class (any unit, e.g. grams).

        Args:
            size_series: Sieve series.
            retained: Amount retained per class (``n_classes`` values >= 0, not all 0),
                class 0 on the coarsest sieve and the pan last. Normalised to fractions.
            solids_tph: Total dry solids (t/h), >= 0.
            solids_density_tm3: Density of the dry solids (t/m³).
            water_m3h: Water (m³/h). Give exactly one of ``water_m3h``, ``solids_pct``
                and ``dilution_ratio``.
            solids_pct: Percent solids by weight, in (0, 100].
            dilution_ratio: Mass of water per unit mass of dry solids, >= 0
                (WILLS2006, Eq. 3.11): ``water_m3h = dilution_ratio * solids_tph``.
            assays: Optional assays by element.

        Examples:
            >>> s = Stream.from_retained(size_series=SizeSeries(sizes_um=[500, 250]),
            ...     retained=[0, 120, 80], solids_tph=50, solids_pct=50,
            ...     solids_density_tm3=2.7)
            >>> s.solids_tph.tolist(), s.water_m3h
            ([0.0, 30.0, 20.0], 50.0)
            >>> Stream.from_retained(size_series=SizeSeries(sizes_um=[500, 250]),
            ...     retained=[0, 120, 80], solids_tph=50, dilution_ratio=1.5,
            ...     solids_density_tm3=2.7).water_m3h
            75.0
        """
        weights = float_array(retained, "retained", length=size_series.n_classes)
        if np.any(weights < 0) or weights.sum() <= 0:
            raise ValueError("retained must be >= 0 in every class and not all zero")
        total = non_negative(solids_tph, "solids_tph")
        water = _water_from(
            water_m3h=water_m3h,
            solids_pct=solids_pct,
            dilution_ratio=dilution_ratio,
            solids_tph=total,
        )
        return cls(
            size_series=size_series,
            solids_tph=total * weights / weights.sum(),
            water_m3h=water,
            solids_density_tm3=solids_density_tm3,
            assays=assays or {},
        )

    @classmethod
    def from_passing(
        cls,
        *,
        size_series: SizeSeries,
        passing_pct: ArrayLike,
        solids_tph: float,
        solids_density_tm3: float,
        water_m3h: float | None = None,
        solids_pct: float | None = None,
        dilution_ratio: float | None = None,
        assays: Mapping[str, Assay] | None = None,
    ) -> Stream:
        """Stream from the cumulative percent passing at each sieve.

        Args:
            size_series: Sieve series.
            passing_pct: Cumulative % passing at each of the ``n_sieves`` sieves, in
                [0, 100] and non-increasing from the coarsest to the finest sieve.
            solids_tph: Total dry solids (t/h), >= 0.
            solids_density_tm3: Density of the dry solids (t/m³).
            water_m3h: Water (m³/h). Give exactly one of ``water_m3h``, ``solids_pct``
                and ``dilution_ratio``.
            solids_pct: Percent solids by weight, in (0, 100].
            dilution_ratio: Mass of water per unit mass of dry solids, >= 0
                (WILLS2006, Eq. 3.11): ``water_m3h = dilution_ratio * solids_tph``.
            assays: Optional assays by element.

        Examples:
            >>> s = Stream.from_passing(size_series=SizeSeries(sizes_um=[1000, 500, 250]),
            ...     passing_pct=[100, 70, 30], solids_tph=100, water_m3h=50,
            ...     solids_density_tm3=2.7)
            >>> s.solids_tph.tolist()
            [0.0, 30.0, 40.0, 30.0]
        """
        passing = float_array(passing_pct, "passing_pct", length=size_series.n_sieves)
        if np.any((passing < 0) | (passing > 100)):
            raise ValueError("passing_pct must be in [0, 100]")
        if np.any(np.diff(passing) > 0):
            raise ValueError(
                "passing_pct must be non-increasing from the coarsest to the finest sieve"
            )
        bounds = np.concatenate(([100.0], passing, [0.0]))
        fractions = (bounds[:-1] - bounds[1:]) / 100.0
        total = non_negative(solids_tph, "solids_tph")
        water = _water_from(
            water_m3h=water_m3h,
            solids_pct=solids_pct,
            dilution_ratio=dilution_ratio,
            solids_tph=total,
        )
        return cls(
            size_series=size_series,
            solids_tph=total * fractions,
            water_m3h=water,
            solids_density_tm3=solids_density_tm3,
            assays=assays or {},
        )

    # ------------------------------------------------------------ derived: slurry
    @property
    def total_solids_tph(self) -> float:
        """Total dry solids (t/h)."""
        return float(self.solids_tph.sum())

    @property
    def pulp_tph(self) -> float:
        """Pulp mass flow, solids plus water (t/h)."""
        return self.total_solids_tph + self.water_m3h * pulp.WATER_DENSITY_TM3

    @property
    def solids_m3h(self) -> float:
        """Volumetric flow of the dry solids (m³/h)."""
        return self.total_solids_tph / self.solids_density_tm3

    @property
    def pulp_m3h(self) -> float:
        """Volumetric flow of the pulp (m³/h)."""
        return self.solids_m3h + self.water_m3h

    @property
    def solids_pct(self) -> float:
        """Percent solids by weight (0 for a stream with neither solids nor water)."""
        total = self.pulp_tph
        return 100.0 * (self.total_solids_tph / total) if total > 0 else 0.0

    @property
    def solids_vol_pct(self) -> float:
        """Percent solids by volume."""
        volume = self.pulp_m3h
        return 100.0 * (self.solids_m3h / volume) if volume > 0 else 0.0

    @property
    def pulp_density_tm3(self) -> float:
        """Pulp density (t/m³). An empty stream reports the density of water."""
        volume = self.pulp_m3h
        return self.pulp_tph / volume if volume > 0 else pulp.WATER_DENSITY_TM3

    @property
    def solids_concentration_gpl(self) -> float:
        """Dry solids per litre of pulp (g/L, = kg/m³)."""
        volume = self.pulp_m3h
        return 1000.0 * self.total_solids_tph / volume if volume > 0 else 0.0

    @property
    def dilution_ratio(self) -> float:
        """Mass of water per unit mass of dry solids (WILLS2006, Eq. 3.11).

        Raises:
            ValueError: If the stream has no solids.
        """
        total = self._require_solids("dilution ratio")
        return self.water_m3h * pulp.WATER_DENSITY_TM3 / total

    # --------------------------------------------------------------- derived: PSD
    def _require_solids(self, what: str) -> float:
        total = self.total_solids_tph
        if total <= 0:
            raise ValueError(f"the stream has no solids, so its {what} is undefined")
        return total

    @property
    def retained_frac(self) -> FloatArray:
        """Mass fraction of the solids in each size class (sums to 1)."""
        total = self._require_solids("size distribution")
        return frozen(self.solids_tph / total)

    @property
    def passing_pct(self) -> FloatArray:
        """Cumulative percent passing at each sieve, coarsest first."""
        total = self._require_solids("size distribution")
        finer = np.cumsum(self.solids_tph[::-1])[::-1][1:]
        return frozen(np.clip(100.0 * finer / total, 0.0, 100.0))

    def passing_size_um(self, *, percent_passing: float, method: str = "loglog") -> float:
        """Size (µm) at which ``percent_passing`` % of the solids pass.

        Interpolates between the two sieves that bracket the target (see
        :func:`metalurgia.core.psd.passing_size_um` and the model card
        ``core.psd.interpolation``). No extrapolation beyond the sieve series.

        Raises:
            ValueError: If the stream has no solids or the target is not bracketed.
        """
        return psd.passing_size_um(
            sizes_um=self.size_series.sizes_um,
            passing_pct=self.passing_pct,
            percent_passing=percent_passing,
            method=method,
        )

    @property
    def p80_um(self) -> float:
        """Size at 80 % passing (µm), log-log interpolation."""
        return self.passing_size_um(percent_passing=80.0)

    @property
    def p50_um(self) -> float:
        """Size at 50 % passing (µm), log-log interpolation."""
        return self.passing_size_um(percent_passing=50.0)

    def _fit_points(self) -> tuple[FloatArray, FloatArray]:
        passing = self.passing_pct
        keep = (passing > 0) & (passing < 100)
        if np.count_nonzero(keep) < 2:
            raise ValueError(
                "passing_pct of the stream has fewer than two sieves strictly between 0 % "
                "and 100 % passing, so no distribution can be fitted"
            )
        return self.size_series.as_array()[keep], passing[keep]

    def fit_rosin_rammler(self, *, method: psd.FitMethod = "linearized") -> psd.RosinRammlerFit:
        """Rosin-Rammler fit on the sieves with 0 < % passing < 100.

        Sieves at 0 % or 100 % passing carry no information on the slope of the
        linearised distribution and are left out (model card ``core.psd.rosin_rammler``).
        ``method`` is ``"linearized"`` (default) or ``"nonlinear"``
        (:func:`metalurgia.core.psd.fit_rosin_rammler`, decision 008).
        """
        sizes, passing = self._fit_points()
        return psd.fit_rosin_rammler(sizes_um=sizes, passing_pct=passing, method=method)

    def fit_gaudin_schuhmann(
        self, *, method: psd.FitMethod = "linearized"
    ) -> psd.GaudinSchuhmannFit:
        """Gates-Gaudin-Schuhmann fit on the sieves with 0 < % passing < 100.

        A sieve at 100 % passing only says that the size modulus is below it, so it is
        left out (model card ``core.psd.gaudin_schuhmann``). ``method`` is
        ``"linearized"`` (default) or ``"nonlinear"``
        (:func:`metalurgia.core.psd.fit_gaudin_schuhmann`, decision 008).
        """
        sizes, passing = self._fit_points()
        return psd.fit_gaudin_schuhmann(sizes_um=sizes, passing_pct=passing, method=method)

    # ------------------------------------------------------------ derived: assays
    @property
    def elements(self) -> tuple[str, ...]:
        """Names of the assayed elements."""
        return tuple(self.assays)

    def _assay(self, element: str) -> Assay:
        try:
            return self.assays[element]
        except KeyError:
            raise ValueError(
                f"element {element!r} is not assayed in this stream; assayed: {list(self.assays)}"
            ) from None

    def metal_tph_by_class(self, element: str) -> FloatArray:
        """Element mass flow in each size class (t/h)."""
        assay = self._assay(element)
        return frozen(self.solids_tph * assay.values * ASSAY_UNITS[assay.unit])

    def metal_tph(self, element: str) -> float:
        """Element mass flow (t/h): Σ solids × assay × unit factor (% → 10⁻², g/t → 10⁻⁶)."""
        return float(self.metal_tph_by_class(element).sum())

    def assay(self, element: str) -> float:
        """Global assay of ``element`` in its declared unit (mass-weighted over classes).

        Raises:
            ValueError: If the element is not assayed or the stream has no solids.
        """
        assay = self._assay(element)
        total = self._require_solids(f"{element} assay")
        return float(np.dot(self.solids_tph, assay.values) / total)

    # -------------------------------------------------------------- operations
    def _replace(
        self,
        *,
        solids_tph: FloatArray | None = None,
        water_m3h: float | None = None,
        assays: Mapping[str, Assay] | None = None,
    ) -> Stream:
        return Stream(
            size_series=self.size_series,
            solids_tph=self.solids_tph if solids_tph is None else solids_tph,
            water_m3h=self.water_m3h if water_m3h is None else water_m3h,
            solids_density_tm3=self.solids_density_tm3,
            assays=self.assays if assays is None else assays,
        )

    def split_by_fraction(self, *, fraction: float) -> StreamSplit:
        """Split solids (every class) and water in the same proportion.

        Args:
            fraction: Fraction sent to ``first``, in [0, 1].

        Examples:
            >>> s = Stream(size_series=SizeSeries(sizes_um=[100]), solids_tph=[10, 30],
            ...            water_m3h=20, solids_density_tm3=2.7)
            >>> split = s.split_by_fraction(fraction=0.25)
            >>> split.first.total_solids_tph, split.second.water_m3h
            (10.0, 15.0)
        """
        f = in_closed_range(fraction, "fraction", 0.0, 1.0)
        return self.split_by_partition(
            partition_frac=np.full(self.size_series.n_classes, f), water_frac=f
        )

    def split_by_partition(self, *, partition_frac: ArrayLike, water_frac: float) -> StreamSplit:
        """Split by a partition curve: class ``i`` sends ``partition_frac[i]`` to ``first``.

        Assays by class are unchanged in both products: a size split does not change the
        composition of a size class.

        Args:
            partition_frac: Fraction of each size class sent to ``first``
                (``n_classes`` values in [0, 1]).
            water_frac: Fraction of the water sent to ``first``, in [0, 1].
        """
        partition = float_array(partition_frac, "partition_frac", length=self.size_series.n_classes)
        if np.any((partition < 0) | (partition > 1)):
            raise ValueError("partition_frac must be in [0, 1] in every size class")
        w = in_closed_range(water_frac, "water_frac", 0.0, 1.0)
        first = self.solids_tph * partition
        second = self.solids_tph - first
        return StreamSplit(
            first=self._replace(solids_tph=first, water_m3h=self.water_m3h * w),
            second=self._replace(
                solids_tph=np.maximum(second, 0.0), water_m3h=self.water_m3h * (1.0 - w)
            ),
        )

    def add_water(self, *, water_m3h: float) -> Stream:
        """Add water (or remove it, with a negative ``water_m3h``).

        Raises:
            ValueError: If more water is removed than the stream carries.
        """
        delta = finite_float(water_m3h, "water_m3h")
        result = self.water_m3h + delta
        if result < 0:
            raise ValueError(
                f"water_m3h of {delta:g} would remove more water than the stream carries "
                f"({self.water_m3h:g} m³/h)"
            )
        return self._replace(water_m3h=result)

    def with_water(self, *, water_m3h: float) -> Stream:
        """Same solids with a new water flow (m³/h)."""
        return self._replace(water_m3h=non_negative(water_m3h, "water_m3h"))

    def with_solids_pct(self, *, solids_pct: float) -> Stream:
        """Same solids, with the water needed for ``solids_pct`` % solids by weight.

        Raises:
            ValueError: If ``solids_pct`` is outside (0, 100] or the stream has no solids.
        """
        self._require_solids("percent solids")
        return self._replace(
            water_m3h=_water_from(
                water_m3h=None,
                solids_pct=solids_pct,
                dilution_ratio=None,
                solids_tph=self.total_solids_tph,
            )
        )

    def scaled(self, *, factor: float) -> Stream:
        """Solids of every class and water multiplied by ``factor`` (>= 0)."""
        k = non_negative(factor, "factor")
        return self._replace(solids_tph=self.solids_tph * k, water_m3h=self.water_m3h * k)

    # ----------------------------------------------------------- comparison
    def __eq__(self, other: object) -> bool:
        """Exact equality of every primary quantity (decision 007, section 7)."""
        if not isinstance(other, Stream):
            return NotImplemented
        return (
            self.size_series == other.size_series
            and np.array_equal(self.solids_tph, other.solids_tph)
            and self.water_m3h == other.water_m3h
            and self.solids_density_tm3 == other.solids_density_tm3
            and dict(self.assays) == dict(other.assays)
        )

    __hash__ = None  # type: ignore[assignment]

    def isclose(self, other: Stream, *, rel_tol: float = 1e-9, abs_tol: float = 1e-12) -> bool:
        """Equality within a tolerance (``math.isclose`` semantics, element-wise).

        Assays of size classes that carry no solids in both streams are ignored: they
        have no physical meaning.

        Examples:
            >>> s = Stream(size_series=SizeSeries(sizes_um=[100]), solids_tph=[1, 2],
            ...            water_m3h=1, solids_density_tm3=2.7)
            >>> s.isclose(s.scaled(factor=1 + 1e-12))
            True
        """
        if not isinstance(other, Stream):
            raise ValueError(f"other must be a Stream, got {type(other).__name__}")

        def close(a: Any, b: Any) -> bool:
            return bool(np.all(np.isclose(a, b, rtol=rel_tol, atol=abs_tol)))

        if self.size_series != other.size_series or set(self.assays) != set(other.assays):
            return False
        if not (
            close(self.solids_tph, other.solids_tph)
            and close(self.water_m3h, other.water_m3h)
            and close(self.solids_density_tm3, other.solids_density_tm3)
        ):
            return False
        has_mass = (self.solids_tph > 0) | (other.solids_tph > 0)
        for element, assay in self.assays.items():
            theirs = other.assays[element]
            if assay.unit != theirs.unit:
                return False
            if not close(assay.values[has_mass], theirs.values[has_mass]):
                return False
        return True

    # -------------------------------------------------------------- serialization
    def to_dict(self) -> dict[str, Any]:
        """JSON-ready representation (decision 007, section 6)."""
        return {
            "size_series": self.size_series.to_dict(),
            "solids_tph": self.solids_tph.tolist(),
            "water_m3h": self.water_m3h,
            "solids_density_tm3": self.solids_density_tm3,
            "assays": {element: assay.to_dict() for element, assay in self.assays.items()},
        }

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> Stream:
        """Inverse of :meth:`to_dict`; validates keys and physics.

        Raises:
            ValueError: If a key is missing or unknown, or a value is invalid.

        Examples:
            >>> s = Stream(size_series=SizeSeries(sizes_um=[100]), solids_tph=[1, 2],
            ...            water_m3h=1, solids_density_tm3=2.7,
            ...            assays={"Au": Assay(unit="g/t", values=[3.0, 1.5])})
            >>> Stream.from_dict(s.to_dict()) == s
            True
        """
        check_keys(
            data,
            required={"size_series", "solids_tph", "water_m3h", "solids_density_tm3"},
            optional={"assays"},
            name="stream",
        )
        raw_assays = data.get("assays", {})
        if not isinstance(raw_assays, Mapping):
            raise ValueError("assays must be a mapping of element names to assays")
        assays = {}
        for element, raw in raw_assays.items():
            check_keys(
                raw, required={"unit", "values"}, optional=set(), name=f"assays[{element!r}]"
            )
            assays[element] = Assay(unit=raw["unit"], values=raw["values"])
        return cls(
            size_series=SizeSeries.from_dict(data["size_series"]),
            solids_tph=data["solids_tph"],
            water_m3h=data["water_m3h"],
            solids_density_tm3=data["solids_density_tm3"],
            assays=assays,
        )

    def __repr__(self) -> str:
        return (
            f"Stream(solids={self.total_solids_tph:.6g} t/h, water={self.water_m3h:.6g} m³/h, "
            f"solids_density={self.solids_density_tm3:.6g} t/m³, "
            f"classes={self.size_series.n_classes}, elements={list(self.assays)})"
        )


def _water_from(
    *,
    water_m3h: float | None,
    solids_pct: float | None,
    dilution_ratio: float | None,
    solids_tph: float,
) -> float:
    """Water flow from ``water_m3h``, ``solids_pct`` or ``dilution_ratio`` (exactly one).

    The dilution ratio is the mass of water per unit mass of dry solids (WILLS2006,
    Eqs 3.6–3.11), so ``water_m3h = dilution_ratio * solids_tph`` (water at 1 t/m³).
    """
    given = [v is not None for v in (water_m3h, solids_pct, dilution_ratio)]
    if sum(given) != 1:
        raise ValueError(
            f"water_m3h, solids_pct or dilution_ratio: give exactly one of them, got {sum(given)}"
        )
    if water_m3h is not None:
        return non_negative(water_m3h, "water_m3h")
    if dilution_ratio is not None:
        ratio = non_negative(dilution_ratio, "dilution_ratio")
        return ratio * solids_tph / pulp.WATER_DENSITY_TM3
    pct = finite_float(solids_pct, "solids_pct")
    if not 0 < pct <= 100:
        raise ValueError(f"solids_pct must be in (0, 100], got {solids_pct!r}")
    return solids_tph * (100.0 / pct - 1.0) / pulp.WATER_DENSITY_TM3


def mix(*, streams: Sequence[Stream]) -> Stream:
    """Mix streams that share the same size series (decision 007, section 5).

    - Solids are added class by class and water is added.
    - Assays by class are weighted by the solids of that class. Every stream that
      carries solids must declare the same elements with the same units. A stream
      without solids (water) carries no assayed mass: its assays are used only if they
      match that declaration and are ignored otherwise. If no stream carries solids,
      the first stream that declares assays sets the elements. In a class with no
      solids in any stream the assay is the plain mean of the matching declarations.
    - The solids density is the one that conserves solids volume,
      ``Σ m / Σ (m / ρ)`` (decision 003). If no stream carries solids, it is the
      unweighted harmonic mean of the densities.

    Args:
        streams: At least one stream.

    Raises:
        ValueError: If ``streams`` is empty, the size series differ, or the assays are
            not compatible.

    Examples:
        >>> series = SizeSeries(sizes_um=[100])
        >>> a = Stream(size_series=series, solids_tph=[10, 10], water_m3h=5,
        ...            solids_density_tm3=2.7, assays={"Cu": Assay(unit="%", values=[1, 2])})
        >>> b = Stream(size_series=series, solids_tph=[30, 10], water_m3h=15,
        ...            solids_density_tm3=2.7, assays={"Cu": Assay(unit="%", values=[3, 2])})
        >>> m = mix(streams=[a, b])
        >>> m.solids_tph.tolist(), m.water_m3h, m.assays["Cu"].values.tolist()
        ([40.0, 20.0], 20.0, [2.5, 2.0])
    """
    items = list(streams) if isinstance(streams, Sequence) else None
    if not items:
        raise ValueError("streams must be a non-empty sequence of Stream")
    for i, stream in enumerate(items):
        if not isinstance(stream, Stream):
            raise ValueError(f"streams[{i}] must be a Stream, got {type(stream).__name__}")
    series = items[0].size_series
    for i, stream in enumerate(items[1:], start=1):
        if stream.size_series != series:
            raise ValueError(
                f"streams[{i}] has a different size_series; all mixed streams must share "
                "the same sieve series"
            )

    solids = np.sum([s.solids_tph for s in items], axis=0)
    water = math.fsum(s.water_m3h for s in items)
    masses = [s.total_solids_tph for s in items]
    total_mass = math.fsum(masses)
    if total_mass > 0:
        # 1 / Σ (wᵢ / ρᵢ) with mass fractions wᵢ: the same as Σm / Σ(m/ρ), but robust
        # to tiny (even subnormal) masses whose volumes would underflow to zero.
        density = 1.0 / math.fsum(
            (m / total_mass) / s.solids_density_tm3 for m, s in zip(masses, items)
        )
    else:
        density = len(items) / math.fsum(1.0 / s.solids_density_tm3 for s in items)

    # Assay signature (elements and units): every stream with solids must declare the same
    # one. Streams without solids carry no assayed mass: their declaration is used only if
    # it matches the signature, and ignored otherwise, whatever the order of the streams.
    # Only when no stream has solids does the first stream that declares assays set it.
    with_solids = [s for s, m in zip(items, masses) if m > 0]
    if with_solids:
        reference = with_solids[0]
    else:
        reference = next((s for s in items if s.assays), items[0])
    signature = {e: a.unit for e, a in reference.assays.items()}
    declaring = []
    for i, stream in enumerate(items):
        units = {e: a.unit for e, a in stream.assays.items()}
        if units == signature:
            declaring.append(stream)
        elif stream.total_solids_tph > 0:
            raise ValueError(
                f"streams[{i}] declares assays {units} but the mix needs {signature}; every "
                "stream with solids must declare the same elements and units"
            )

    assays: dict[str, Assay] = {}
    for element, unit in signature.items():
        mass = np.sum([s.solids_tph for s in declaring], axis=0)
        safe_mass = np.where(mass > 0, mass, 1.0)
        # Σ (mₖ / M) aₖ: weights normalised first, so that tiny masses keep the precision.
        weighted = np.sum(
            [(s.solids_tph / safe_mass) * s.assays[element].values for s in declaring], axis=0
        )
        mean = np.mean([s.assays[element].values for s in declaring], axis=0)
        values = np.where(mass > 0, weighted, mean)
        maximum = 1.0 / ASSAY_UNITS[unit]
        assays[element] = Assay(unit=unit, values=np.clip(values, 0.0, maximum))

    return Stream(
        size_series=series,
        solids_tph=solids,
        water_m3h=water,
        solids_density_tm3=density,
        assays=assays,
    )
