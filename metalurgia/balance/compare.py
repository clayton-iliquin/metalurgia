"""Compare equipment models with a reconciled survey (``balance.compare``, decision 015).

- :func:`node_partition`: the size partition of a balanced classifier node as a
  :class:`~metalurgia.units.classification.SplitSummary`, with the sd of every class from
  the reconciliation (``partition_sd``).
- :func:`fit_node_partition`: a Plitt or Whiten curve fitted to that partition; its
  ``to_params()`` gives unit parameters with the **reconciled** water recovery.
- :func:`compare_unit`: run a unit on the balanced feed of a node and compare its products
  and partition with the balanced streams, class by class, in units of the balance sd.

The functions reuse the stream helpers of decision record 016; units run with
``warn=False`` and their own validity report is returned with the comparison.
Model card: ``docs/models/balance.compare.md``.
"""

from __future__ import annotations

import math
from collections.abc import Mapping
from dataclasses import dataclass
from types import MappingProxyType
from typing import Any

import numpy as np
from scipy.stats import norm

from metalurgia.balance.result import ReconciliationResult, Value
from metalurgia.core._validation import check_keys, finite_float
from metalurgia.core.stream import Stream, mix
from metalurgia.units.base import (
    ModelInfo,
    Unit,
    UnitResult,
    ValidityIssue,
    ValidityReport,
)
from metalurgia.units.classification.partition import (
    SplitSummary,
    StreamPartitionFit,
    fit_plitt,
    fit_whiten,
    split_summary,
)

__all__ = [
    "COMPARE_INFO",
    "Compared",
    "ProductComparison",
    "UnitComparison",
    "compare_unit",
    "fit_node_partition",
    "node_partition",
]

COMPARE_INFO = ModelInfo(
    model_id="balance.compare",
    name="Comparison of an equipment model with a reconciled survey",
    family="balance",
    maturity="N0",
    sources=("NARASIMHAN2000", "NAPIER1996"),
    products=(),
    api=tuple(
        "metalurgia.balance." + name
        for name in (
            "node_partition",
            "fit_node_partition",
            "compare_unit",
            "Compared",
            "ProductComparison",
            "UnitComparison",
        )
    ),
)


def _check_result(result: Any) -> ReconciliationResult:
    if not isinstance(result, ReconciliationResult):
        raise ValueError(f"result must be a ReconciliationResult, got {type(result).__name__}")
    return result


def _node_streams(result: ReconciliationResult, node_id: str) -> tuple[Any, Stream]:
    node = result.survey.node(node_id)
    streams = result.balanced_streams()
    missing = [s for s in (*node.inputs, *node.outputs) if s not in streams]
    if missing:
        raise ValueError(
            f"node {node_id!r}: streams {missing} cannot be built from the balance (no sizes, "
            "unobservable or negative quantities)"
        )
    feed = mix(streams=[streams[s] for s in node.inputs])
    return node, feed


def node_partition(result: ReconciliationResult, *, node: str, product: str) -> SplitSummary:
    """Size partition of a balanced node to one of its outputs, with its sd per class.

    The node inputs are mixed (:func:`~metalurgia.core.mix`) into the feed; ``product``
    is the coarse product (the underflow of a cyclone), as the underflow of
    :func:`~metalurgia.units.classification.split_summary`
    (NAPIER1996 Eq. 12.1). ``partition_sd`` is the first-order sd of each class from the
    reconciliation covariance.

    Raises:
        ValueError: If the node or the product is unknown, ``product`` is not an output of
            the node, or its streams cannot be built from the balance.
    """
    res = _check_result(result)
    n, feed = _node_streams(res, node)
    if product not in n.outputs:
        raise ValueError(
            f"product {product!r} is not an output of node {node!r}: {list(n.outputs)}"
        )
    underflow = res.balanced_stream(product)
    summary = split_summary(feed=feed, underflow=underflow)
    partition = np.array(summary.partition_frac, dtype=float)
    balance = res.nodes[node].size_partition_frac
    sd = None
    if balance is not None and product in balance:
        values = balance[product]
        # Classes with (almost) no feed solids have no partition in the balance.
        undefined = np.array([v.value is None for v in values])
        partition[undefined] = np.nan
        sd = np.array([np.nan if v.sd is None else v.sd for v in values], dtype=float)
        sd[~np.isfinite(partition)] = np.nan
    return SplitSummary(
        size_um=summary.size_um,
        partition_frac=partition,
        solids_to_underflow_frac=summary.solids_to_underflow_frac,
        water_to_underflow_frac=summary.water_to_underflow_frac,
        n_empty_classes=int(np.count_nonzero(~np.isfinite(partition))),
        closure_rel=None,
        partition_sd=sd,
    )


def fit_node_partition(
    result: ReconciliationResult,
    *,
    node: str,
    product: str,
    model: str = "plitt",
    bypass_frac: float | None = None,
    method: str = "nonlinear",
    beta: float = 0.0,
) -> StreamPartitionFit:
    """Fit a Plitt or Whiten partition curve to a balanced classifier node.

    The partition is :func:`node_partition` (unweighted fit, as
    :func:`~metalurgia.units.classification.fit_plitt` and ``fit_whiten``; weighted fits
    are for H4b). ``result.to_params()`` gives unit parameters with the reconciled water
    recovery to ``product``.

    Args:
        result: The reconciliation.
        node: The classifier node.
        product: The output that receives the coarse product (the underflow of a
            cyclone), as in :func:`node_partition`.
        model: ``"plitt"`` or ``"whiten"``.
        bypass_frac: Fixed bypass, or ``None`` to fit it.
        method: ``"nonlinear"`` or ``"linearized"`` (Plitt only).
        beta: Fixed fish-hook of the Whiten curve.

    Raises:
        ValueError: If ``model`` is unknown or the partition cannot be built.
    """
    summary = node_partition(result, node=node, product=product)
    if model == "plitt":
        fit = fit_plitt(
            size_um=summary.size_um,
            partition_frac=summary.partition_frac,
            bypass_frac=bypass_frac,
            method=method,  # type: ignore[arg-type]
        )
    elif model == "whiten":
        fit = fit_whiten(
            size_um=summary.size_um,
            partition_frac=summary.partition_frac,
            bypass_frac=bypass_frac,
            beta=beta,
        )
    else:
        raise ValueError(f"model must be 'plitt' or 'whiten', got {model!r}")
    return StreamPartitionFit(fit=fit, summary=summary)


# ------------------------------------------------------------------------------ comparison
@dataclass(frozen=True, kw_only=True)
class Compared:
    """A model value against the balance: ``residual = model − balanced``, ``z = residual/sd``.

    ``balanced`` is ``None`` where the balance has no value (a class without feed solids);
    ``z`` is ``None`` where the sd is 0 or unknown.
    """

    model: float
    balanced: float | None
    sd: float | None
    residual: float | None
    z: float | None

    def to_dict(self) -> dict[str, Any]:
        return {
            "model": self.model,
            "balanced": self.balanced,
            "sd": self.sd,
            "residual": self.residual,
            "z": self.z,
        }

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> Compared:
        keys = {"model", "balanced", "sd", "residual", "z"}
        check_keys(data, required=keys, optional=set(), name="compared")
        return cls(**{k: data[k] for k in keys})


def _compare(model: float, balanced: Value | None) -> Compared:
    if balanced is None or balanced.value is None or not math.isfinite(balanced.value):
        return Compared(model=model, balanced=None, sd=None, residual=None, z=None)
    residual = model - balanced.value
    sd = balanced.sd
    z = residual / sd if sd is not None and sd > 0 else None
    return Compared(model=model, balanced=balanced.value, sd=sd, residual=residual, z=z)


@dataclass(frozen=True, kw_only=True)
class ProductComparison:
    """One product of the unit against its balanced stream."""

    stream: str
    solids_tph: Compared
    water_m3h: Compared | None
    retained_pct: tuple[Compared, ...]
    partition_frac: tuple[Compared, ...]

    def to_dict(self) -> dict[str, Any]:
        return {
            "stream": self.stream,
            "solids_tph": self.solids_tph.to_dict(),
            "water_m3h": None if self.water_m3h is None else self.water_m3h.to_dict(),
            "retained_pct": [c.to_dict() for c in self.retained_pct],
            "partition_frac": [c.to_dict() for c in self.partition_frac],
        }

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> ProductComparison:
        keys = {"stream", "solids_tph", "water_m3h", "retained_pct", "partition_frac"}
        check_keys(data, required=keys, optional=set(), name="product comparison")
        water = data["water_m3h"]
        return cls(
            stream=str(data["stream"]),
            solids_tph=Compared.from_dict(data["solids_tph"]),
            water_m3h=None if water is None else Compared.from_dict(water),
            retained_pct=tuple(Compared.from_dict(c) for c in data["retained_pct"]),
            partition_frac=tuple(Compared.from_dict(c) for c in data["partition_frac"]),
        )


@dataclass(frozen=True, kw_only=True, eq=False)
class UnitComparison:
    """A unit run on the balanced feed of a node, compared with the balanced products.

    Attributes:
        node: The survey node.
        model_id, maturity: The unit's model and its verification level (ROADMAP 5).
        products: :class:`ProductComparison` by unit product name.
        rms_retained_pct, max_abs_retained_pct: Root-mean-square and largest
            ``|model − balanced|`` of the % retained over every product and class.
        sum_z2: ``Σ z²`` over the compared classes (with an sd).
        n_compared: Number of classes with a ``z``.
        critical: Critical ``|z|`` (Šidák over ``n_compared`` at ``alpha``).
        flagged: Keys ``"<product>.retained_pct[k]"`` with ``|z| > critical``.
        unit_result: The unit's own result (run with ``warn=False``).
        validity: ``"model_mismatch"`` issues for the flagged classes.

    ``z`` uses only the sd of the balance; the uncertainty of the model parameters is
    not included.
    """

    node: str
    model_id: str
    maturity: str
    products: Mapping[str, ProductComparison]
    rms_retained_pct: float
    max_abs_retained_pct: float
    sum_z2: float
    n_compared: int
    alpha: float
    critical: float | None
    flagged: tuple[str, ...]
    unit_result: UnitResult
    validity: ValidityReport

    def __post_init__(self) -> None:
        object.__setattr__(self, "products", MappingProxyType(dict(self.products)))
        object.__setattr__(self, "flagged", tuple(self.flagged))

    @property
    def unit_validity(self) -> ValidityReport:
        """The unit's own validity report (ranges of the model)."""
        return self.unit_result.validity

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, UnitComparison):
            return NotImplemented
        return bool(self.to_dict() == other.to_dict())

    __hash__ = None  # type: ignore[assignment]

    def to_dict(self) -> dict[str, Any]:
        return {
            "node": self.node,
            "model_id": self.model_id,
            "maturity": self.maturity,
            "products": {k: v.to_dict() for k, v in self.products.items()},
            "rms_retained_pct": self.rms_retained_pct,
            "max_abs_retained_pct": self.max_abs_retained_pct,
            "sum_z2": self.sum_z2,
            "n_compared": self.n_compared,
            "alpha": self.alpha,
            "critical": self.critical,
            "flagged": list(self.flagged),
            "unit_result": self.unit_result.to_dict(),
            "validity": self.validity.to_dict(),
        }

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> UnitComparison:
        keys = {"node", "model_id", "maturity", "products", "rms_retained_pct"}
        keys |= {"max_abs_retained_pct", "sum_z2", "n_compared", "alpha", "critical"}
        keys |= {"flagged", "unit_result", "validity"}
        check_keys(data, required=keys, optional=set(), name="unit comparison")
        return cls(
            node=str(data["node"]),
            model_id=str(data["model_id"]),
            maturity=str(data["maturity"]),
            products={k: ProductComparison.from_dict(v) for k, v in data["products"].items()},
            rms_retained_pct=float(data["rms_retained_pct"]),
            max_abs_retained_pct=float(data["max_abs_retained_pct"]),
            sum_z2=float(data["sum_z2"]),
            n_compared=int(data["n_compared"]),
            alpha=float(data["alpha"]),
            critical=None if data["critical"] is None else float(data["critical"]),
            flagged=tuple(data["flagged"]),
            unit_result=UnitResult.from_dict(data["unit_result"]),
            validity=ValidityReport.from_dict(data["validity"]),
        )


def compare_unit(
    result: ReconciliationResult,
    *,
    node: str,
    unit: Unit,
    products: Mapping[str, str],
    alpha: float = 0.05,
) -> UnitComparison:
    """Run ``unit`` on the balanced feed of ``node`` and compare it with the balance.

    Args:
        result: The reconciliation.
        node: The survey node the unit represents.
        unit: An equipment model (any :class:`~metalurgia.units.Unit`).
        products: Unit product name → survey stream id, covering every product of the
            unit, each an output of ``node`` (explicit, no guessing), e.g.
            ``{"underflow": "cu", "overflow": "co"}``.
        alpha: Significance level of the class-by-class check (Šidák over the compared
            classes).

    Raises:
        ValueError: If the node is unknown, ``products`` does not match the unit or the
            node, or the streams cannot be built from the balance.

    Examples:
        See the model card ``docs/models/balance.compare.md``.
    """
    res = _check_result(result)
    if not isinstance(unit, Unit):
        raise ValueError(f"unit must be a Unit, got {type(unit).__name__}")
    a = finite_float(alpha, "alpha")
    if not 0 < a < 1:
        raise ValueError(f"alpha must be in (0, 1), got {alpha!r}")
    n, feed = _node_streams(res, node)
    if not isinstance(products, Mapping):
        raise ValueError("products must map unit product names to stream ids")
    expected = set(unit.info.products)
    if set(products) != expected:
        raise ValueError(
            f"products must map every product of {unit.info.model_id} {sorted(expected)}, "
            f"got {sorted(products)}"
        )
    for name, sid in products.items():
        if sid not in n.outputs:
            raise ValueError(
                f"products[{name!r}]: {sid!r} is not an output of node {node!r} {list(n.outputs)}"
            )
    run = unit.run(feed, warn=False)
    partitions = res.nodes[node].size_partition_frac or {}
    compared: dict[str, ProductComparison] = {}
    residuals: list[float] = []
    zs: list[tuple[str, float]] = []
    for name, sid in products.items():
        model = run.product(name)
        bal = res.streams[sid]
        retained_model = (
            100.0 * model.retained_frac
            if model.total_solids_tph > 0
            else np.zeros(model.size_series.n_classes)
        )
        retained = tuple(
            _compare(float(m), b) for m, b in zip(retained_model, bal.retained_pct or ())
        )
        partition_model = run.partition.get(name, np.full(len(retained), np.nan))
        partition = tuple(
            _compare(float(m), b) for m, b in zip(partition_model, partitions.get(sid, ()))
        )
        compared[name] = ProductComparison(
            stream=sid,
            solids_tph=_compare(model.total_solids_tph, bal.solids_tph),
            water_m3h=None if bal.water_m3h is None else _compare(model.water_m3h, bal.water_m3h),
            retained_pct=retained,
            partition_frac=partition,
        )
        for k, c in enumerate(retained):
            if c.residual is not None:
                residuals.append(c.residual)
            if c.z is not None:
                zs.append((f"{name}.retained_pct[{k}]", c.z))
    critical = None
    if zs:
        beta = 1.0 - (1.0 - a) ** (1.0 / len(zs))
        critical = float(norm.ppf(1.0 - beta / 2.0))
    flagged = [key for key, z in zs if critical is not None and abs(z) > critical]
    issues = [
        ValidityIssue(
            kind="model_mismatch",
            variable=key,
            value=abs(z),
            low=None,
            high=critical,
            source="NARASIMHAN2000",
            message=(
                f"{unit.info.model_id} does not reproduce {key} of node {node!r}: "
                f"|z| = {abs(z):.3g} > {critical:.3g} (balance sd only, alpha {a:g})"
            ),
        )
        for key, z in zs
        if key in flagged
    ]
    r = np.array(residuals) if residuals else np.zeros(0)
    return UnitComparison(
        node=node,
        model_id=unit.info.model_id,
        maturity=unit.info.maturity,
        products=compared,
        rms_retained_pct=float(np.sqrt(np.mean(r**2))) if r.size else 0.0,
        max_abs_retained_pct=float(np.max(np.abs(r))) if r.size else 0.0,
        sum_z2=float(sum(z * z for _, z in zs)),
        n_compared=len(zs),
        alpha=a,
        critical=critical,
        flagged=tuple(flagged),
        unit_result=run,
        validity=ValidityReport(issues=tuple(issues)),
    )
