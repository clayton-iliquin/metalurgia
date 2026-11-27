"""Results of a survey reconciliation and of a survey analysis (decision 015, section 6).

Every class is immutable and round-trips exactly through JSON (``to_dict`` /
``from_dict``; ``==`` compares the JSON forms). ``None`` (JSON ``null``) marks a value
the data do not determine (unobservable).
"""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from types import MappingProxyType
from typing import Any

import numpy as np
from numpy.typing import NDArray

from metalurgia.balance.survey import Survey
from metalurgia.core._validation import check_keys
from metalurgia.core.sizes import SizeSeries
from metalurgia.core.stream import Assay, Stream
from metalurgia.units.base import ModelInfo, ValidityReport

__all__ = [
    "Covariance",
    "Estimate",
    "GlobalTest",
    "MeasurementAdjustment",
    "NodeBalance",
    "ReconciliationResult",
    "SolverInfo",
    "StreamBalance",
    "SurveyAnalysis",
    "Value",
]

FloatArray = NDArray[np.float64]


def _num(value: Any) -> float | None:
    return None if value is None else float(value)


class _JsonEq:
    """Equality by JSON form (exact floats), for result classes."""

    def to_dict(self) -> dict[str, Any]:  # pragma: no cover - overridden
        raise NotImplementedError

    def __eq__(self, other: object) -> bool:
        if type(other) is not type(self):
            return NotImplemented
        return bool(self.to_dict() == other.to_dict())  # type: ignore[attr-defined]

    __hash__ = None  # type: ignore[assignment]


@dataclass(frozen=True)
class Value(_JsonEq):
    """A value and its standard deviation (``None`` when not determined)."""

    value: float | None
    sd: float | None

    def to_dict(self) -> dict[str, Any]:
        return {"value": self.value, "sd": self.sd}

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> Value:
        check_keys(data, required={"value", "sd"}, optional=set(), name="value")
        return cls(value=_num(data["value"]), sd=_num(data["sd"]))


def _values_to_dict(values: Sequence[Value] | None) -> dict[str, Any] | None:
    if values is None:
        return None
    return {"values": [v.value for v in values], "sd": [v.sd for v in values]}


def _values_from_dict(data: Any) -> tuple[Value, ...] | None:
    if data is None:
        return None
    check_keys(data, required={"values", "sd"}, optional=set(), name="values")
    return tuple(Value(value=_num(v), sd=_num(s)) for v, s in zip(data["values"], data["sd"]))


@dataclass(frozen=True, kw_only=True, eq=False)
class MeasurementAdjustment(_JsonEq):
    """One measured value before and after reconciliation.

    ``adjustment = measured − reconciled`` and ``adjustment_pct = 100*adjustment/measured``
    (WILLS2016's "adjustment distribution"); ``normalized_adjustment = adjustment/sd``;
    ``test_statistic = |adjustment| / sd(adjustment)`` for redundant measurements (else
    ``None``); ``objective_share`` is this term over the objective (NAPIER2014's "% of
    SST"). A fixed or clipped value is not adjusted by the projection.
    """

    key: str
    stream: str
    quantity: str
    index: int | None
    element: str | None
    measured: float
    sd: float
    fixed: bool
    reconciled: float
    reconciled_sd: float
    adjustment: float
    normalized_adjustment: float | None
    adjustment_pct: float | None
    test_statistic: float | None
    redundant: bool
    flagged: bool
    objective_share: float | None
    clipped: bool = False

    def to_dict(self) -> dict[str, Any]:
        return {name: getattr(self, name) for name in _MEASUREMENT_FIELDS}

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> MeasurementAdjustment:
        check_keys(data, required=set(_MEASUREMENT_FIELDS), optional=set(), name="measurement")
        return cls(**{k: data[k] for k in _MEASUREMENT_FIELDS})


_MEASUREMENT_FIELDS = (
    "key",
    "stream",
    "quantity",
    "index",
    "element",
    "measured",
    "sd",
    "fixed",
    "reconciled",
    "reconciled_sd",
    "adjustment",
    "normalized_adjustment",
    "adjustment_pct",
    "test_statistic",
    "redundant",
    "flagged",
    "objective_share",
    "clipped",
)


@dataclass(frozen=True, kw_only=True, eq=False)
class Estimate(_JsonEq):
    """An unmeasured quantity: value and sd, ``None`` if not observable.

    ``fixed`` is ``True`` for the basis and for estimates held at a bound.
    """

    key: str
    value: float | None
    sd: float | None
    observable: bool
    fixed: bool = False

    def to_dict(self) -> dict[str, Any]:
        return {
            "key": self.key,
            "value": self.value,
            "sd": self.sd,
            "observable": self.observable,
            "fixed": self.fixed,
        }

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> Estimate:
        keys = {"key", "value", "sd", "observable", "fixed"}
        check_keys(data, required=keys, optional=set(), name="estimate")
        return cls(
            key=str(data["key"]),
            value=_num(data["value"]),
            sd=_num(data["sd"]),
            observable=bool(data["observable"]),
            fixed=bool(data["fixed"]),
        )


@dataclass(frozen=True, kw_only=True, eq=False)
class GlobalTest(_JsonEq):
    """Global chi-square test of the balance (``applicable`` only when ``dof > 0``)."""

    applicable: bool
    statistic: float | None
    dof: int
    alpha: float
    critical: float | None
    p_value: float | None
    passed: bool | None

    def to_dict(self) -> dict[str, Any]:
        return {
            "applicable": self.applicable,
            "statistic": self.statistic,
            "dof": self.dof,
            "alpha": self.alpha,
            "critical": self.critical,
            "p_value": self.p_value,
            "passed": self.passed,
        }

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> GlobalTest:
        keys = {"applicable", "statistic", "dof", "alpha", "critical", "p_value", "passed"}
        check_keys(data, required=keys, optional=set(), name="global_test")
        return cls(**{k: data[k] for k in keys})


@dataclass(frozen=True, kw_only=True, eq=False)
class StreamBalance(_JsonEq):
    """Reconciled quantities of one stream, each with its sd.

    ``solids_pct`` is the measured variable when measured, else ``100 S/(S + W)``.
    ``retained_pct`` is ``None`` when the stream has no size classes in the balance.
    ``assays`` holds global assays in the survey unit of each element (assays by size
    are not balanced in this version: ``assays_by_size`` is ``False``).
    ``complete`` is ``True`` when every quantity of the stream is observable.
    """

    solids_tph: Value
    water_m3h: Value | None
    solids_pct: Value | None
    pulp_tph: Value | None
    retained_pct: tuple[Value, ...] | None
    assays: Mapping[str, Value]
    complete: bool

    def __post_init__(self) -> None:
        object.__setattr__(self, "assays", MappingProxyType(dict(self.assays)))

    def to_dict(self) -> dict[str, Any]:
        def opt(v: Value | None) -> Any:
            return None if v is None else v.to_dict()

        return {
            "solids_tph": self.solids_tph.to_dict(),
            "water_m3h": opt(self.water_m3h),
            "solids_pct": opt(self.solids_pct),
            "pulp_tph": opt(self.pulp_tph),
            "retained_pct": _values_to_dict(self.retained_pct),
            "assays": {e: v.to_dict() for e, v in self.assays.items()},
            "assays_by_size": False,
            "complete": self.complete,
        }

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> StreamBalance:
        keys = {"solids_tph", "water_m3h", "solids_pct", "pulp_tph", "retained_pct"}
        keys |= {"assays", "assays_by_size", "complete"}
        check_keys(data, required=keys, optional=set(), name="stream balance")

        def opt(v: Any) -> Value | None:
            return None if v is None else Value.from_dict(v)

        return cls(
            solids_tph=Value.from_dict(data["solids_tph"]),
            water_m3h=opt(data["water_m3h"]),
            solids_pct=opt(data["solids_pct"]),
            pulp_tph=opt(data["pulp_tph"]),
            retained_pct=_values_from_dict(data["retained_pct"]),
            assays={e: Value.from_dict(v) for e, v in data["assays"].items()},
            complete=bool(data["complete"]),
        )


@dataclass(frozen=True, kw_only=True, eq=False)
class NodeBalance(_JsonEq):
    """Splits, recoveries and size partitions of one node, by output stream.

    - ``solids_split_frac[o] = S_o / Σ_in S`` and ``water_split_frac[o] = W_o / Σ_in W``;
    - ``recovery_frac[e][o] = S_o a_oe / Σ_in S a_e``;
    - ``size_partition_frac[o][k] = S_o r_ok / Σ_in S r_k`` (``None`` without sizes).
    """

    solids_split_frac: Mapping[str, Value]
    water_split_frac: Mapping[str, Value]
    recovery_frac: Mapping[str, Mapping[str, Value]]
    size_partition_frac: Mapping[str, tuple[Value, ...]] | None

    def to_dict(self) -> dict[str, Any]:
        return {
            "solids_split_frac": {k: v.to_dict() for k, v in self.solids_split_frac.items()},
            "water_split_frac": {k: v.to_dict() for k, v in self.water_split_frac.items()},
            "recovery_frac": {
                e: {k: v.to_dict() for k, v in by.items()} for e, by in self.recovery_frac.items()
            },
            "size_partition_frac": None
            if self.size_partition_frac is None
            else {k: _values_to_dict(v) for k, v in self.size_partition_frac.items()},
        }

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> NodeBalance:
        keys = {"solids_split_frac", "water_split_frac", "recovery_frac", "size_partition_frac"}
        check_keys(data, required=keys, optional=set(), name="node balance")
        sizes = data["size_partition_frac"]
        return cls(
            solids_split_frac={k: Value.from_dict(v) for k, v in data["solids_split_frac"].items()},
            water_split_frac={k: Value.from_dict(v) for k, v in data["water_split_frac"].items()},
            recovery_frac={
                e: {k: Value.from_dict(v) for k, v in by.items()}
                for e, by in data["recovery_frac"].items()
            },
            size_partition_frac=None
            if sizes is None
            else {k: _values_from_dict(v) for k, v in sizes.items()},  # type: ignore[misc]
        )


@dataclass(frozen=True, kw_only=True, eq=False)
class SolverInfo(_JsonEq):
    """How the solution was reached.

    ``active_bounds`` lists the variables held at a bound (``key``, unbounded ``value``,
    ``bound``); ``dependent_constraints`` notes reduced constraints dropped as dependent.
    ``max_constraint_residual`` covers only the constraints free of unobservable
    variables: the constraints that involve an unobservable quantity are left open, and
    those quantities are returned as None.
    """

    iterations: int
    max_constraint_residual: float
    objective_history: tuple[float, ...]
    active_bounds: tuple[Mapping[str, Any], ...]
    dependent_constraints: tuple[str, ...]
    rank_tolerance: float

    def to_dict(self) -> dict[str, Any]:
        return {
            "iterations": self.iterations,
            "max_constraint_residual": self.max_constraint_residual,
            "objective_history": list(self.objective_history),
            "active_bounds": [dict(b) for b in self.active_bounds],
            "dependent_constraints": list(self.dependent_constraints),
            "rank_tolerance": self.rank_tolerance,
        }

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> SolverInfo:
        keys = {"iterations", "max_constraint_residual", "objective_history", "active_bounds"}
        keys |= {"dependent_constraints", "rank_tolerance"}
        check_keys(data, required=keys, optional=set(), name="solver")
        return cls(
            iterations=int(data["iterations"]),
            max_constraint_residual=float(data["max_constraint_residual"]),
            objective_history=tuple(float(v) for v in data["objective_history"]),
            active_bounds=tuple(dict(b) for b in data["active_bounds"]),
            dependent_constraints=tuple(data["dependent_constraints"]),
            rank_tolerance=float(data["rank_tolerance"]),
        )


@dataclass(frozen=True, kw_only=True, eq=False)
class Covariance(_JsonEq):
    """Covariance of the balance variables (observable ones), keys in variable order."""

    keys: tuple[str, ...]
    matrix: FloatArray

    def __post_init__(self) -> None:
        matrix = np.array(self.matrix, dtype=float).reshape(len(self.keys), len(self.keys))
        matrix.flags.writeable = False
        object.__setattr__(self, "keys", tuple(self.keys))
        object.__setattr__(self, "matrix", matrix)

    def to_dict(self) -> dict[str, Any]:
        return {"keys": list(self.keys), "matrix": self.matrix.tolist()}

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> Covariance:
        check_keys(data, required={"keys", "matrix"}, optional=set(), name="covariance")
        return cls(keys=tuple(data["keys"]), matrix=np.array(data["matrix"], dtype=float))


#: Metadata of ``balance.reconcile.wls`` (model card ``docs/models/balance.reconcile.wls.md``).
RECONCILE_INFO = ModelInfo(
    model_id="balance.reconcile.wls",
    name="Weighted least-squares survey reconciliation (flows, % solids, sizes, assays)",
    family="balance",
    maturity="N2",
    sources=("WILLS2016", "NAPIER2014", "NAPIER1996", "NARASIMHAN2000", "CROWE1983", "CROWE1986"),
    products=(),
    api=tuple(
        "metalurgia.balance." + name
        for name in (
            "reconcile",
            "analyze_survey",
            "circulating_load",
            "ReconciliationResult",
            "SurveyAnalysis",
            "Value",
            "Estimate",
            "MeasurementAdjustment",
            "GlobalTest",
            "StreamBalance",
            "NodeBalance",
            "SolverInfo",
            "Covariance",
            "Survey",
            "SurveyStream",
            "SurveyNode",
            "Conservation",
            "Basis",
            "Measurement",
            "MeasuredValue",
            "read_survey_csv",
            "read_survey_xlsx",
        )
    ),
)


@dataclass(frozen=True, kw_only=True, eq=False)
class ReconciliationResult(_JsonEq):
    """Result of :func:`metalurgia.balance.reconcile` (decision 015, section 6).

    Attributes:
        method: Metadata of the method (id, maturity, sources).
        survey: The survey reconciled, with the error model used (self-contained).
        converged, iterations, objective, dof: Solver outcome; ``objective`` is
            ``Σ ((reconciled − measured)/sd)²`` over the adjusted measurements.
        global_test: Chi-square test (:class:`GlobalTest`).
        measurements: One :class:`MeasurementAdjustment` per measured value.
        estimates: One :class:`Estimate` per unmeasured (or basis) quantity.
        streams, nodes: Reconciled streams and node splits, with sd.
        unobservable: Keys of the quantities the data do not determine.
        solver: :class:`SolverInfo`.
        validity: Issues of kinds ``"inconsistent"``, ``"gross_error"``,
            ``"unobservable"`` and ``"clipped"`` (decision 015, section 5).
        covariance: Covariance of every observable variable (for the sd of quantities
            derived later, e.g. :func:`metalurgia.balance.circulating_load`).
    """

    method: ModelInfo
    survey: Survey
    converged: bool
    iterations: int
    objective: float
    dof: int
    global_test: GlobalTest
    measurements: tuple[MeasurementAdjustment, ...]
    estimates: tuple[Estimate, ...]
    streams: Mapping[str, StreamBalance]
    nodes: Mapping[str, NodeBalance]
    unobservable: tuple[str, ...]
    solver: SolverInfo
    validity: ValidityReport
    covariance: Covariance
    _values: Mapping[str, float | None] = field(default_factory=dict, repr=False)

    def __post_init__(self) -> None:
        object.__setattr__(self, "streams", MappingProxyType(dict(self.streams)))
        object.__setattr__(self, "nodes", MappingProxyType(dict(self.nodes)))
        values: dict[str, float | None] = {m.key: m.reconciled for m in self.measurements}
        values.update({e.key: e.value for e in self.estimates})
        object.__setattr__(self, "_values", MappingProxyType(values))

    # ------------------------------------------------------------------ access
    @property
    def values(self) -> Mapping[str, float | None]:
        """Reconciled value of every balance variable by key (``None`` if unobservable)."""
        return self._values

    def measurement(self, key: str) -> MeasurementAdjustment:
        """The adjustment of the measured value ``key``.

        Raises:
            ValueError: If ``key`` is not a measured value (the message lists them).
        """
        for m in self.measurements:
            if m.key == key:
                return m
        raise ValueError(
            f"key {key!r} is not a measured value; measured: {[m.key for m in self.measurements]}"
        )

    def stream(self, stream_id: str) -> StreamBalance:
        """Reconciled quantities of ``stream_id``."""
        self.survey.stream(stream_id)
        return self.streams[stream_id]

    def node(self, node_id: str) -> NodeBalance:
        """Splits of ``node_id``."""
        self.survey.node(node_id)
        return self.nodes[node_id]

    def balanced_stream(self, stream_id: str) -> Stream:
        """The reconciled stream as a :class:`~metalurgia.core.Stream`.

        Solids per class are ``S * r_k / 100``; global assays are set uniform over the
        classes (assays by size are not balanced in this version), so ``assay(e)``
        returns the reconciled global assay.

        Raises:
            ValueError: If the survey has no sizes, the stream has no size classes in the
                balance, some of its quantities are unobservable (listed), or an estimate
                is negative (possible only with ``reconcile(..., bounds=False)``).
        """
        survey = self.survey
        s = survey.stream(stream_id, path="stream_id")
        if survey.sizes_um is None:
            raise ValueError(
                "stream_id: the survey has no sizes, so no Stream can be built; use "
                "result.streams for the scalar values"
            )
        bal = self.streams[stream_id]
        missing = [k for k in self.unobservable if k.split(".", 1)[0] == stream_id]
        if missing:
            raise ValueError(f"stream_id {stream_id!r} has unobservable quantities: {missing}")
        n = survey.n_classes
        water = 0.0 if bal.water_m3h is None or bal.water_m3h.value is None else bal.water_m3h.value
        if s.kind == "water":
            solids: FloatArray = np.zeros(n)
            assays: dict[str, Assay] = {}
        else:
            if bal.retained_pct is None:
                raise ValueError(
                    f"stream_id {stream_id!r} has no size classes in the balance (no size "
                    "distribution measured and no size-conserving node)"
                )
            total = float(bal.solids_tph.value or 0.0)
            retained = np.array([v.value for v in bal.retained_pct], dtype=float)
            solids = total * retained / 100.0
            if total < 0 or np.any(solids < -1e-12 * max(total, 1.0)):
                raise ValueError(
                    f"stream_id {stream_id!r} has negative estimates (reconciled with "
                    "bounds=False); a Stream cannot hold them, reconcile with bounds=True"
                )
            solids = np.maximum(solids, 0.0)
            assays = {
                e: Assay(unit=survey.elements[e], values=np.full(n, float(v.value or 0.0)))
                for e, v in bal.assays.items()
            }
        return Stream(
            size_series=SizeSeries(sizes_um=survey.sizes_um),
            solids_tph=solids,
            water_m3h=max(water, 0.0),
            solids_density_tm3=survey.density(stream_id),
            assays=assays,
        )

    def balanced_streams(self) -> dict[str, Stream]:
        """Every stream that :meth:`balanced_stream` can build, by id."""
        out = {}
        for s in self.survey.streams:
            try:
                out[s.id] = self.balanced_stream(s.id)
            except ValueError:
                continue
        return out

    def sd_of(self, gradient: Mapping[str, float]) -> float | None:
        """First-order sd of a quantity with the given gradient over variable keys.

        ``None`` if the gradient involves an unobservable variable.
        """
        index = {k: i for i, k in enumerate(self.covariance.keys)}
        g = np.zeros(len(index))
        for key, d in gradient.items():
            if d == 0:
                continue
            if key not in index:
                return None
            g[index[key]] = d
        var = float(g @ self.covariance.matrix @ g)
        return math.sqrt(max(var, 0.0))

    # ------------------------------------------------------------------ JSON
    def to_dict(self, *, covariance: bool = False) -> dict[str, Any]:
        """JSON-ready representation; ``covariance=True`` adds the covariance matrix.

        The matrix is left out by default: it grows with the square of the number of
        variables (about 1.4 MB for 10 streams of 21 classes). Without it, standard
        deviations of quantities derived after ``from_dict`` are ``None``.
        """
        out = {
            "method": self.method.to_dict(),
            "survey": self.survey.to_dict(),
            "converged": self.converged,
            "iterations": self.iterations,
            "objective": self.objective,
            "dof": self.dof,
            "global_test": self.global_test.to_dict(),
            "measurements": [m.to_dict() for m in self.measurements],
            "estimates": [e.to_dict() for e in self.estimates],
            "streams": {k: v.to_dict() for k, v in self.streams.items()},
            "nodes": {k: v.to_dict() for k, v in self.nodes.items()},
            "unobservable": list(self.unobservable),
            "solver": self.solver.to_dict(),
            "validity": self.validity.to_dict(),
        }
        if covariance:
            out["covariance"] = self.covariance.to_dict()
        return out

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> ReconciliationResult:
        """Inverse of :meth:`to_dict`; without the covariance, sd derived later are ``None``."""
        keys = {"method", "survey", "converged", "iterations", "objective", "dof"}
        keys |= {"global_test", "measurements", "estimates", "streams", "nodes"}
        keys |= {"unobservable", "solver", "validity"}
        check_keys(data, required=keys, optional={"covariance"}, name="reconciliation result")
        method = ModelInfo.from_dict(data["method"])
        cov = data.get("covariance") or {"keys": [], "matrix": []}
        return cls(
            method=method,
            survey=Survey.from_dict(data["survey"]),
            converged=bool(data["converged"]),
            iterations=int(data["iterations"]),
            objective=float(data["objective"]),
            dof=int(data["dof"]),
            global_test=GlobalTest.from_dict(data["global_test"]),
            measurements=tuple(MeasurementAdjustment.from_dict(x) for x in data["measurements"]),
            estimates=tuple(Estimate.from_dict(x) for x in data["estimates"]),
            streams={k: StreamBalance.from_dict(v) for k, v in data["streams"].items()},
            nodes={k: NodeBalance.from_dict(v) for k, v in data["nodes"].items()},
            unobservable=tuple(data["unobservable"]),
            solver=SolverInfo.from_dict(data["solver"]),
            validity=ValidityReport.from_dict(data["validity"]),
            covariance=Covariance.from_dict(cov),
        )


@dataclass(frozen=True, kw_only=True, eq=False)
class SurveyAnalysis(_JsonEq):
    """What a survey can determine, before reconciling (:func:`analyze_survey`).

    Attributes:
        dof: Degrees of freedom (redundancy) of the balance.
        constraints: Number of constraints by family (``solids``, ``water``, ``size``,
            ``closure``, ``solids_pct`` and one per element).
        redundant: Measured keys that the balance can adjust.
        non_redundant: Measured keys the balance cannot check (zero adjustment).
        observable: Unmeasured keys the data determine.
        unobservable: Unmeasured keys the data do not determine.
        rank_tolerance: Threshold of the rank decisions.

    Observability and redundancy are evaluated at the deterministic starting point; for
    bilinear balances they are local properties.
    """

    dof: int
    constraints: Mapping[str, int]
    redundant: tuple[str, ...]
    non_redundant: tuple[str, ...]
    observable: tuple[str, ...]
    unobservable: tuple[str, ...]
    rank_tolerance: float

    def to_dict(self) -> dict[str, Any]:
        return {
            "dof": self.dof,
            "constraints": dict(self.constraints),
            "redundant": list(self.redundant),
            "non_redundant": list(self.non_redundant),
            "observable": list(self.observable),
            "unobservable": list(self.unobservable),
            "rank_tolerance": self.rank_tolerance,
        }

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> SurveyAnalysis:
        keys = {"dof", "constraints", "redundant", "non_redundant", "observable"}
        keys |= {"unobservable", "rank_tolerance"}
        check_keys(data, required=keys, optional=set(), name="survey analysis")
        return cls(
            dof=int(data["dof"]),
            constraints=dict(data["constraints"]),
            redundant=tuple(data["redundant"]),
            non_redundant=tuple(data["non_redundant"]),
            observable=tuple(data["observable"]),
            unobservable=tuple(data["unobservable"]),
            rank_tolerance=float(data["rank_tolerance"]),
        )
