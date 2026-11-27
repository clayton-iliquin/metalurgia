"""Scalar calculation models: keyword-only functions of numbers, no streams.

Iteration P2a: Bond energy, power and operating work index
(:mod:`metalurgia.calc.comminution`, catalog entry ``comminution.bond``):

- :func:`bond_specific_energy` and :func:`bond_power_kw`: the specific energy and the
  power Bond's equation requires to grind from ``F80`` to ``P80``;
- :func:`specific_energy_kwht`, :func:`operating_work_index` and
  :func:`work_index_efficiency_ratio`: the specific energy, operating work index and
  efficiency ratio of an operating circuit.

Iteration P2b: the laboratory ball mill work index of Bond's grindability test,
:func:`bond_ball_mill_work_index` (catalog entry ``comminution.bond_test``).

Iteration P2c: the critical speed of a tumbling mill, :func:`critical_speed_rpm`
(catalog entry ``comminution.critical_speed``).

Iteration P3a: first-order batch flotation kinetics (:mod:`metalurgia.calc.flotation`,
catalog entry ``flotation.first_order``): the recovery :func:`first_order_recovery_pct`
and the fit of a batch test :func:`fit_first_order`, which returns a
:class:`FlotationKineticsFit`.

Iteration P3b: the recovery of a bank of perfectly mixed flotation cells in series,
:func:`bank_recovery_pct` (catalog entry ``flotation.bank``), and the effective volume
of a bank, :func:`bank_volume_m3` (catalog entry ``flotation.cell_volume``).

Iteration P3c: Klimpel's batch flotation kinetics (catalog entry ``flotation.klimpel``),
the recovery :func:`klimpel_recovery_pct` and the fit :func:`fit_klimpel`, which returns
a :class:`FlotationKineticsFit` with ``model="klimpel"``.

Calculations return a :class:`CalcResult`; fits return their Fit class. The pattern
every calculation of this package follows:

- Keyword-only arguments with unit suffixes (``f80_um``, ``throughput_tph``,
  ``work_index_kwht``, ``time_min``, ``rate_constant_per_min``); an input that is
  physically impossible (a size or a throughput that is not positive, ``P80 >= F80``)
  raises :class:`ValueError` with a message that starts with the argument name.
- Each argument ``x`` that is a measured number takes an optional standard deviation
  ``sd_x`` (default 0).
- The result is a :class:`CalcResult`: the ``value``, its first-order ``sd``, the
  ``derivatives`` and ``variance_terms`` keyed by argument name (every argument that
  accepts an sd, also when its sd is 0), the ``model_id`` of its catalog entry, the
  ``quantity`` it is (named with its unit suffix) and a ``validity`` report. It
  round-trips through JSON (``to_dict``/``from_dict``).
- The validity ranges are declared in the catalog entry (``ModelInfo.ranges``), also on
  derived variables such as a ratio of two arguments; the model card defines each one.
  Outside them the value is still computed, the report lists the issues, and the
  function emits one :class:`~metalurgia.errors.ModelRangeWarning` that gathers them,
  pointing at the caller; with ``warn=False`` nothing is emitted and the report is the
  same (as :meth:`metalurgia.units.Unit.run`, decision record 016). Every calculation
  takes ``warn``, also those whose quantity has no declared range.

A fit takes the measured points as keyword-only sequences and returns a frozen Fit class
(like :class:`~metalurgia.units.classification.PartitionFit`): the fitted parameters,
their standard errors (linearised estimate ``s² (JᵀJ)⁻¹``), the parameters that ended
on a bound of their domain (``at_bound``), and ``to_dict``/``from_dict``.

``MODELS`` holds the metadata (:class:`~metalurgia.units.ModelInfo`) of these models;
each one has a model card in ``docs/models/``.

Examples:
    >>> from metalurgia.calc import bond_power_kw
    >>> p = bond_power_kw(work_index_kwht=10.5, f80_um=600, p80_um=110,
    ...                   throughput_tph=150, sd_work_index_kwht=0.5)
    >>> p.quantity, round(p.value), round(p.sd), p.validity.ok
    ('power_kw', 859, 41, True)
"""

from metalurgia.calc._result import CalcResult
from metalurgia.calc.comminution import (
    BOND_INFO,
    BOND_TEST_INFO,
    CRITICAL_SPEED_INFO,
    bond_ball_mill_work_index,
    bond_power_kw,
    bond_specific_energy,
    critical_speed_rpm,
    operating_work_index,
    specific_energy_kwht,
    work_index_efficiency_ratio,
)
from metalurgia.calc.flotation import (
    BANK_INFO,
    CELL_VOLUME_INFO,
    FIRST_ORDER_INFO,
    KLIMPEL_INFO,
    FlotationKineticsFit,
    bank_recovery_pct,
    bank_volume_m3,
    first_order_recovery_pct,
    fit_first_order,
    fit_klimpel,
    klimpel_recovery_pct,
)

#: Metadata of the scalar calculation models, by ``model_id`` (each has a card in
#: docs/models).
MODELS = {
    info.model_id: info
    for info in (
        BOND_INFO,
        BOND_TEST_INFO,
        CRITICAL_SPEED_INFO,
        FIRST_ORDER_INFO,
        KLIMPEL_INFO,
        BANK_INFO,
        CELL_VOLUME_INFO,
    )
}

__all__ = [
    "BANK_INFO",
    "BOND_INFO",
    "BOND_TEST_INFO",
    "CELL_VOLUME_INFO",
    "CRITICAL_SPEED_INFO",
    "FIRST_ORDER_INFO",
    "KLIMPEL_INFO",
    "MODELS",
    "CalcResult",
    "FlotationKineticsFit",
    "bank_recovery_pct",
    "bank_volume_m3",
    "bond_ball_mill_work_index",
    "bond_power_kw",
    "bond_specific_energy",
    "critical_speed_rpm",
    "first_order_recovery_pct",
    "fit_first_order",
    "fit_klimpel",
    "klimpel_recovery_pct",
    "operating_work_index",
    "specific_energy_kwht",
    "work_index_efficiency_ratio",
]
