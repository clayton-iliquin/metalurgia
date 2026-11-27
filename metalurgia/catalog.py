"""The model catalog: one :class:`~metalurgia.units.ModelInfo` per model (record 019).

Every model of the library has one entry, with its identifier, name, family,
verification level (``maturity``, N0 to N2, ROADMAP 5), sources, expected accuracy
(errors against measured data reported by those sources, or none; record 020), model
card (``docs/models/<model_id>.md``) and the public functions and classes it covers
(``api``). The entries come from where the
models are defined, so there is one source of truth:

- equipment units: the ``info`` of each library :class:`~metalurgia.units.Unit`
  (:func:`metalurgia.units.registered_units`);
- balance models: :data:`metalurgia.balance.MODELS`;
- scalar calculation models: :data:`metalurgia.calc.MODELS`;
- the stream core and the unit conversions: :data:`CORE_MODELS`, below (the core
  cannot import :class:`~metalurgia.units.ModelInfo`, which is built on it).

Each public function or class of the v2 modules (``core``, ``units``, ``balance``,
``calc``, ``conversions``) belongs to exactly one entry, except the shared interfaces listed in
:data:`INFRASTRUCTURE`, the v0.1 functions not yet promoted, listed in
:data:`LEGACY_UNCATALOGUED`, and the v0.1 functions already replaced, listed in
:data:`DEPRECATED`; a test enforces it. Likewise, each public method of
:class:`~metalurgia.core.Stream` is in one entry or in :data:`STREAM_CONTAINER_METHODS`.

Examples:
    >>> from metalurgia import catalog
    >>> info = catalog.get("balance.two_product")
    >>> info.maturity, info.card
    ('N2', 'docs/models/balance.two_product.md')
    >>> "metalurgia.balance.two_product_split" in info.api
    True
"""

from __future__ import annotations

import functools
from collections.abc import Mapping
from types import MappingProxyType
from typing import Any

import metalurgia.units.classification  # noqa: F401  (registers the library units)
from metalurgia.balance import MODELS as BALANCE_MODELS
from metalurgia.calc import MODELS as CALC_MODELS
from metalurgia.units import ModelInfo, registered_units

__all__ = [
    "CORE_MODELS",
    "DEPRECATED",
    "INFRASTRUCTURE",
    "LEGACY_UNCATALOGUED",
    "SCHEMA_VERSION",
    "STREAM_CONTAINER_METHODS",
    "get",
    "models",
    "to_dict",
]

#: Version of the JSON layout of :func:`to_dict` (2: ``expected_accuracy`` in every
#: entry and ``maturity`` limited to N0-N2, record 020). New keys are additive; renamed
#: or removed keys bump it.
SCHEMA_VERSION = 2

_CORE = "metalurgia.core."
_STREAM = "metalurgia.core.Stream."
_CONV = "metalurgia.conversions."

#: Entries of the stream core and the unit conversions (their cards: ``core.*`` and
#: ``conversions.units`` in ``docs/models``).
CORE_MODELS: tuple[ModelInfo, ...] = (
    ModelInfo(
        model_id="core.size_series",
        name="Sieve size series (custom, geometric, sqrt(2), Tyler)",
        family="core",
        maturity="N2",
        sources=("WILLS2016", "NAPIER1996", "MC3"),
        products=(),
        api=(_CORE + "SizeSeries", _CORE + "tyler_opening_um"),
    ),
    ModelInfo(
        model_id="core.pulp",
        name="Pulp (slurry) properties",
        family="core",
        maturity="N2",
        sources=("WILLS2006", "WILLS2016", "NAPIER1996", "NAPIER2014", "MC3"),
        products=(),
        api=tuple(
            _CORE + name
            for name in (
                "pulp_density_tm3",
                "solids_pct_from_pulp_density",
                "solids_vol_pct",
                "solids_pct_from_vol_pct",
                "solids_concentration_gpl",
                "solids_pct_from_concentration_gpl",
                "dilution_ratio",
            )
        ),
    ),
    ModelInfo(
        model_id="core.psd.interpolation",
        name="Passing-size interpolation between sieves (P80, P50, Pxx)",
        family="core",
        maturity="N2",
        sources=("NAPIER1996", "WILLS2006", "MC3"),
        products=(),
        api=(_CORE + "passing_size_um", _STREAM + "passing_size_um"),
    ),
    ModelInfo(
        model_id="core.psd.rosin_rammler",
        name="Rosin-Rammler size distribution and fit",
        family="core",
        maturity="N2",
        sources=("ROSIN1933", "NAPIER1996", "NAPIER2014", "MC3"),
        products=(),
        api=(
            _CORE + "rosin_rammler_passing_pct",
            _CORE + "fit_rosin_rammler",
            _CORE + "RosinRammlerFit",
            _STREAM + "fit_rosin_rammler",
        ),
    ),
    ModelInfo(
        model_id="core.psd.gaudin_schuhmann",
        name="Gates-Gaudin-Schuhmann size distribution and fit",
        family="core",
        maturity="N2",
        sources=("GAUDIN1926", "SCHUHMANN1940", "NAPIER1996", "MC3"),
        products=(),
        api=(
            _CORE + "gaudin_schuhmann_passing_pct",
            _CORE + "fit_gaudin_schuhmann",
            _CORE + "GaudinSchuhmannFit",
            _STREAM + "fit_gaudin_schuhmann",
        ),
    ),
    ModelInfo(
        model_id="core.stream.mix",
        name="Mixing of process streams",
        family="core",
        maturity="N2",
        sources=("WILLS2006", "MC3"),
        products=(),
        api=(_CORE + "mix",),
    ),
    ModelInfo(
        model_id="core.stream.split",
        name="Splitting of a stream by fraction or partition curve",
        family="core",
        maturity="N2",
        sources=("WILLS2016", "MC3"),
        products=("first", "second"),
        api=(
            _CORE + "StreamSplit",
            _STREAM + "split_by_fraction",
            _STREAM + "split_by_partition",
        ),
    ),
    ModelInfo(
        model_id="core.stream.water",
        name="Water addition and removal (dilution to a target percent solids)",
        family="core",
        maturity="N2",
        sources=("WILLS2006", "MC3"),
        products=(),
        api=(_STREAM + "add_water", _STREAM + "with_water", _STREAM + "with_solids_pct"),
    ),
    ModelInfo(
        model_id="conversions.units",
        name="Explicit unit conversions",
        family="conversions",
        maturity="N2",
        sources=("NIST811", "MC3"),
        products=(),
        api=tuple(
            _CONV + name
            for name in (
                "inches_to_um",
                "um_to_inches",
                "inches_to_m",
                "m_to_inches",
                "feet_to_m",
                "m_to_feet",
                "mm_to_um",
                "um_to_mm",
                "tyler_mesh_to_um",
                "um_to_tyler_mesh",
                "psi_to_kpa",
                "kpa_to_psi",
                "bar_to_kpa",
                "kpa_to_bar",
                "usgpm_to_m3h",
                "m3h_to_usgpm",
                "short_tph_to_tph",
                "tph_to_short_tph",
                "hp_to_kw",
                "kw_to_hp",
                "kwh_per_short_ton_to_kwht",
                "kwht_to_kwh_per_short_ton",
            )
        ),
    ),
)

#: Public classes and functions that are not models: the stream container, the unit
#: interface, the result of the scalar models, the model metadata and the errors. They are
#: not catalogued.
INFRASTRUCTURE: tuple[str, ...] = (
    "metalurgia.ConvergenceError",
    "metalurgia.ModelRangeWarning",
    "metalurgia.calc.CalcResult",
    "metalurgia.core.Assay",
    "metalurgia.core.Stream",
    "metalurgia.units.AccuracyStatement",
    "metalurgia.units.ModelInfo",
    "metalurgia.units.Unit",
    "metalurgia.units.UnitParams",
    "metalurgia.units.UnitResult",
    "metalurgia.units.ValidityIssue",
    "metalurgia.units.ValidityRange",
    "metalurgia.units.ValidityReport",
    "metalurgia.units.check_ranges",
    "metalurgia.units.registered_units",
    "metalurgia.units.unit_from_dict",
)

#: Public methods of :class:`~metalurgia.core.Stream` that belong to the stream container
#: itself (construction, assays, metal flows, scaling, comparison and JSON), not to a
#: model. Every other public method is in the ``api`` of a catalog entry; a test enforces
#: it.
STREAM_CONTAINER_METHODS: tuple[str, ...] = tuple(
    _STREAM + name
    for name in (
        "assay",
        "from_dict",
        "from_passing",
        "from_retained",
        "isclose",
        "metal_tph",
        "metal_tph_by_class",
        "scaled",
        "to_dict",
    )
)

#: The v0.1 public functions and classes not yet promoted to a catalog entry (record
#: 019). They keep working, but have no model card, verification level or provenance audit yet.
#: The list only shrinks: each family promoted to the catalog leaves it.
LEGACY_UNCATALOGUED: tuple[str, ...] = (
    # Hydrocyclone balance.
    "metalurgia.hydrocyclone_balance",
    # Grinding circuit balances.
    "metalurgia.direct_circuit_balance",
    "metalurgia.reverse_circuit_balance",
    "metalurgia.sag_circuit_balance",
    # Bond rod mill test and mill power.
    "metalurgia.ball_mill_power_per_tonne_balls",
    "metalurgia.bond_rod_mill_work_index",
    "metalurgia.rod_mill_power_per_tonne_rods",
    # Size distributions (replaced by metalurgia.core.psd).
    "metalurgia.GranulometricCurve",
    "metalurgia.fit_gaudin_schumann",
    "metalurgia.fit_rosin_rammler",
    # Slurry and mill charge (the first two wrap metalurgia.core.pulp).
    "metalurgia.density_to_solids",
    "metalurgia.mill_charge_level",
    "metalurgia.solids_to_density",
)

#: The v0.1 functions replaced by a catalog entry (record 023), each with its
#: replacement. They stay in ``import metalurgia`` and emit a ``DeprecationWarning``
#: naming the replacement; when they are removed is not decided.
DEPRECATED: Mapping[str, str] = MappingProxyType(
    {
        "metalurgia.balance_1_concentrate": "metalurgia.balance.n_product_balance",
        "metalurgia.balance_2_concentrates": "metalurgia.balance.n_product_balance",
        "metalurgia.balance_3_concentrates": "metalurgia.balance.n_product_balance",
        "metalurgia.bank_recovery": "metalurgia.calc.bank_recovery_pct",
        "metalurgia.bond_ball_mill_work_index": "metalurgia.calc.bond_ball_mill_work_index",
        "metalurgia.bond_mill_power": "metalurgia.calc.bond_power_kw",
        "metalurgia.bond_specific_energy": "metalurgia.calc.bond_specific_energy",
        "metalurgia.circulating_load": "metalurgia.balance.two_product_circulating_load",
        "metalurgia.fit_garcia_zuniga": "metalurgia.calc.fit_first_order",
        "metalurgia.fit_klimpel": "metalurgia.calc.fit_klimpel",
        "metalurgia.metal_recovery": "metalurgia.balance.two_product_recovery",
        "metalurgia.mill_critical_speed": "metalurgia.calc.critical_speed_rpm",
        "metalurgia.operating_work_index": "metalurgia.calc.operating_work_index",
        "metalurgia.specific_energy_from_power": "metalurgia.calc.specific_energy_kwht",
        "metalurgia.wi_efficiency_ratio": "metalurgia.calc.work_index_efficiency_ratio",
    }
)


@functools.cache
def _entries() -> dict[str, ModelInfo]:
    found: list[ModelInfo] = list(CORE_MODELS)
    found += [
        cls.info for cls in registered_units().values() if cls.__module__.startswith("metalurgia.")
    ]
    found += list(BALANCE_MODELS.values())
    found += list(CALC_MODELS.values())
    entries: dict[str, ModelInfo] = {}
    for info in found:
        if info.model_id in entries:  # pragma: no cover - guarded by the catalog tests
            raise ValueError(f"model_id {info.model_id!r} is declared twice")
        entries[info.model_id] = info
    return dict(sorted(entries.items()))


def models(*, family: str | None = None) -> tuple[ModelInfo, ...]:
    """Every catalog entry, sorted by ``model_id``; only one family if ``family`` is given.

    Raises:
        ValueError: If ``family`` is not a family of the catalog (the message lists them).
    """
    entries = tuple(_entries().values())
    if family is None:
        return entries
    known = sorted({info.family for info in entries})
    if family not in known:
        raise ValueError(f"family must be one of {known}, got {family!r}")
    return tuple(info for info in entries if info.family == family)


def get(model_id: str) -> ModelInfo:
    """The catalog entry of ``model_id``.

    Raises:
        ValueError: If no entry has that identifier (the message lists the known ones).
    """
    try:
        return _entries()[model_id]
    except (KeyError, TypeError):
        raise ValueError(
            f"model_id {model_id!r} is not in the catalog; known: {sorted(_entries())}"
        ) from None


def to_dict() -> dict[str, Any]:
    """The whole catalog as JSON: the entries, the uncatalogued and the deprecated v0.1
    functions (the last with their replacements)."""
    return {
        "schema_version": SCHEMA_VERSION,
        "models": [info.to_dict() for info in models()],
        "legacy_uncatalogued": list(LEGACY_UNCATALOGUED),
        "deprecated": dict(DEPRECATED),
    }
