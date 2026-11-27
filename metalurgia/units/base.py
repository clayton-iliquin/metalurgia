"""Common interface of every equipment model: ``Unit``, ``UnitParams``, ``UnitResult``.

Design: decision record ``docs/decisions/012-interfaz-equipos.md``. In short:

- A :class:`Unit` subclass declares its metadata (:class:`ModelInfo`) and its parameter
  class (a frozen :class:`UnitParams` dataclass), and implements ``_simulate``.
- ``unit.run(feed)`` checks the feed, simulates, and emits one
  :class:`~metalurgia.errors.ModelRangeWarning` when the validity report has issues
  (``run(feed, warn=False)`` keeps the report and emits nothing, decision 016).
- :class:`UnitResult` holds the named product streams, scalar quantities, the actual
  per-class partition to each product, other per-class curves and the
  :class:`ValidityReport`. Everything round-trips through JSON.
"""

from __future__ import annotations

import dataclasses
import inspect
import math
import os
import warnings
from abc import ABC, abstractmethod
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from types import MappingProxyType
from typing import Any, ClassVar

import numpy as np
from numpy.typing import NDArray

from metalurgia.core._validation import check_keys, finite_float, float_array, frozen
from metalurgia.core.stream import Stream
from metalurgia.errors import ModelRangeWarning

__all__ = [
    "ACCURACY_KINDS",
    "ISSUE_KINDS",
    "MATURITY_LEVELS",
    "AccuracyStatement",
    "ModelInfo",
    "Unit",
    "UnitParams",
    "UnitResult",
    "ValidityIssue",
    "ValidityRange",
    "ValidityReport",
    "check_ranges",
    "registered_units",
    "unit_from_dict",
]

#: Verification levels of ROADMAP section 5 (field ``maturity``; decision record 020):
#: ``"N0"`` implemented (invariant and validity tests), ``"N1"`` reproduces a published
#: worked example, ``"N2"`` also matches reference software. They say how faithfully the
#: code reproduces its source, not how close the model is to a real plant: that is
#: :attr:`ModelInfo.expected_accuracy`.
MATURITY_LEVELS = ("N0", "N1", "N2")

#: Kinds of :class:`AccuracyStatement` (decision record 020): ``"literature"``, an error
#: of the model against measured data reported in a published source; ``"plant"``, an
#: error measured against a plant dataset.
ACCURACY_KINDS = ("literature", "plant")

#: Kinds of validity issue (decision 012, section 5; decision 015, section 5):
#: ``"range"``: an input or computed quantity is outside the range where the model was
#: established (the result is an extrapolation, not changed by the library);
#: ``"clipped"``: a model output or an estimate left its physical domain and the library
#: clipped it (the result was changed to stay physical);
#: ``"inconsistent"``: survey data fail the global chi-square test of a balance;
#: ``"gross_error"``: one measurement fails the measurement test (suspect);
#: ``"unobservable"``: unmeasured quantities the data do not determine;
#: ``"model_mismatch"``: a model does not reproduce a balanced survey within its errors;
#: ``"poorly_determined"``: an estimate whose standard deviation exceeds its value.
ISSUE_KINDS = (
    "range",
    "clipped",
    "inconsistent",
    "gross_error",
    "unobservable",
    "model_mismatch",
    "poorly_determined",
)

FloatArray = NDArray[np.float64]


def _optional_float(value: Any, name: str) -> float | None:
    return None if value is None else finite_float(value, name)


# ------------------------------------------------------------------------------ validity
@dataclass(frozen=True, kw_only=True)
class ValidityRange:
    """Declared validity range of one model variable (ROADMAP 3.4, P4).

    Args:
        variable: Name with its unit suffix, as in the parameters or the quantities, or
            a derived variable (such as a ratio of two arguments) that the model card
            defines.
        low: Lower bound (inclusive), or ``None`` if unbounded below.
        high: Upper bound (inclusive), or ``None`` if unbounded above.
        unit: Unit label for messages (``"µm"``, ``"-"``…).
        source: Key in ``docs/references.md`` the range comes from.
    """

    variable: str
    low: float | None
    high: float | None
    unit: str
    source: str

    def to_dict(self) -> dict[str, Any]:
        """JSON-ready representation."""
        return dataclasses.asdict(self)

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> ValidityRange:
        """Inverse of :meth:`to_dict`."""
        check_keys(
            data,
            required={"variable", "low", "high", "unit", "source"},
            optional=set(),
            name="validity range",
        )
        bounds = {
            k: None if data[k] is None else finite_float(data[k], name=k) for k in ("low", "high")
        }
        return cls(
            variable=str(data["variable"]),
            unit=str(data["unit"]),
            source=str(data["source"]),
            **bounds,
        )


@dataclass(frozen=True, kw_only=True)
class ValidityIssue:
    """One reason why a result is outside the validity range of its model.

    Args:
        kind: ``"range"`` (outside the declared range: an extrapolation),
            ``"clipped"`` (an output was clipped to its physical domain), or one of the
            balance kinds of decision 015; see :data:`ISSUE_KINDS`.
        variable: The variable concerned (unit-suffixed name).
        value: Its value in this evaluation.
        low: Lower bound of the range, ``None`` if none applies.
        high: Upper bound of the range, ``None`` if none applies.
        source: Reference key of the range or rule.
        message: What happened and what it implies, in English.

    Raises:
        ValueError: If ``kind`` is not one of :data:`ISSUE_KINDS`.
    """

    kind: str
    variable: str
    value: float
    low: float | None
    high: float | None
    source: str
    message: str

    def __post_init__(self) -> None:
        if self.kind not in ISSUE_KINDS:
            raise ValueError(f"kind must be one of {ISSUE_KINDS}, got {self.kind!r}")

    def to_dict(self) -> dict[str, Any]:
        """JSON-ready representation."""
        return dataclasses.asdict(self)

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> ValidityIssue:
        """Inverse of :meth:`to_dict`."""
        keys = {"kind", "variable", "value", "low", "high", "source", "message"}
        check_keys(data, required=keys, optional=set(), name="validity issue")
        return cls(
            kind=str(data["kind"]),
            variable=str(data["variable"]),
            value=finite_float(data["value"], "value"),
            low=_optional_float(data["low"], "low"),
            high=_optional_float(data["high"], "high"),
            source=str(data["source"]),
            message=str(data["message"]),
        )


@dataclass(frozen=True)
class ValidityReport:
    """Validity report of one evaluation: ``ok`` is ``True`` when there are no issues.

    Examples:
        >>> ValidityReport().ok
        True
    """

    issues: tuple[ValidityIssue, ...] = ()

    def __post_init__(self) -> None:
        object.__setattr__(self, "issues", tuple(self.issues))
        for issue in self.issues:
            if not isinstance(issue, ValidityIssue):
                raise ValueError(f"issues must hold ValidityIssue objects, got {issue!r}")

    @property
    def ok(self) -> bool:
        """``True`` if the evaluation is inside the declared validity range."""
        return not self.issues

    def to_dict(self) -> dict[str, Any]:
        """JSON-ready representation: ``{"ok": ..., "issues": [...]}``."""
        return {"ok": self.ok, "issues": [issue.to_dict() for issue in self.issues]}

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> ValidityReport:
        """Inverse of :meth:`to_dict`; ``ok`` must agree with the issues."""
        check_keys(data, required={"ok", "issues"}, optional=set(), name="validity")
        issues = data["issues"]
        if not isinstance(issues, Sequence) or isinstance(issues, str):
            raise ValueError("validity issues must be a list")
        report = cls(issues=tuple(ValidityIssue.from_dict(item) for item in issues))
        if data["ok"] is not report.ok:
            raise ValueError("validity ok must be true exactly when there are no issues")
        return report


def check_ranges(
    ranges: Sequence[ValidityRange], values: Mapping[str, float]
) -> list[ValidityIssue]:
    """Issues (kind ``"range"``) for the ``values`` outside their declared ``ranges``.

    Variables without a value in ``values`` are not checked.

    Examples:
        >>> r = ValidityRange(variable="alpha", low=0.25, high=10, unit="-", source="X")
        >>> [i.variable for i in check_ranges([r], {"alpha": 12.0})]
        ['alpha']
    """
    issues = []
    for declared in ranges:
        if declared.variable not in values:
            continue
        value = float(values[declared.variable])
        below = declared.low is not None and value < declared.low
        above = declared.high is not None and value > declared.high
        if below or above:
            low = "-inf" if declared.low is None else f"{declared.low:g}"
            high = "inf" if declared.high is None else f"{declared.high:g}"
            issues.append(
                ValidityIssue(
                    kind="range",
                    variable=declared.variable,
                    value=value,
                    low=declared.low,
                    high=declared.high,
                    source=declared.source,
                    message=(
                        f"{declared.variable} = {value:g} {declared.unit} is outside the "
                        f"validity range [{low}, {high}] of the model ({declared.source}); "
                        "the result is an extrapolation"
                    ),
                )
            )
    return issues


# ------------------------------------------------------------------------------ metadata
@dataclass(frozen=True, kw_only=True)
class AccuracyStatement:
    """One reported error of a model against measured data (decision record 020).

    The statement is copied from its source, never estimated by the library: ``value``
    keeps the wording of the source (a bound such as ``"< 15 %"`` or a range), and
    ``conditions`` says on what data and with what calibration it holds.

    Args:
        kind: ``"literature"`` (a published comparison) or ``"plant"`` (a plant
            dataset); see :data:`ACCURACY_KINDS`.
        metric: What was compared and how (for example the relative error of the
            predicted cut size against the measured one).
        value: The reported value, as reported (``"< 15 %"``).
        conditions: The dataset, equipment, feed and calibration it applies to.
        source: Key in ``docs/references.md`` (or the identifier of the plant dataset).
        locator: Where in the source: page, table or figure (``"p. 8, Fig. 7"``).

    Raises:
        ValueError: If ``kind`` is unknown or a text field is empty.
    """

    kind: str
    metric: str
    value: str
    conditions: str
    source: str
    locator: str

    def __post_init__(self) -> None:
        if self.kind not in ACCURACY_KINDS:
            raise ValueError(f"kind must be one of {ACCURACY_KINDS}, got {self.kind!r}")
        for name in ("metric", "value", "conditions", "source", "locator"):
            text = getattr(self, name)
            if not isinstance(text, str) or not text.strip():
                raise ValueError(f"{name} must be a non-empty string, got {text!r}")

    def to_dict(self) -> dict[str, Any]:
        """JSON-ready representation."""
        return dataclasses.asdict(self)

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> AccuracyStatement:
        """Inverse of :meth:`to_dict`."""
        keys = {"kind", "metric", "value", "conditions", "source", "locator"}
        check_keys(data, required=keys, optional=set(), name="accuracy statement")
        return cls(**{key: data[key] for key in keys})


@dataclass(frozen=True, kw_only=True)
class ModelInfo:
    """Metadata of a model: one entry of the model catalog (decision records 012 and 019).

    Units carry it as their class attribute ``info``; models that are functions declare
    it next to their code. :mod:`metalurgia.catalog` gathers every entry.

    Args:
        model_id: Identifier, the same as the model card ``docs/models/<model_id>.md``.
        name: Human-readable name.
        family: Model family (``"classification"``…).
        maturity: Verification level, ``"N0"`` to ``"N2"`` (ROADMAP 5, decision record
            020), as in the model card: how faithfully the code reproduces its source.
        sources: Reference keys (``docs/references.md``).
        products: Names of the product streams, in order (empty for a function).
        ranges: Declared validity ranges.
        api: Public import paths of the functions and classes the entry covers (for
            example ``"metalurgia.balance.reconcile"``); a method may be named as
            ``"metalurgia.core.Stream.add_water"``. Each public callable belongs to one
            entry only (decision record 019).
        expected_accuracy: Errors of the model against measured data reported by its
            sources (:class:`AccuracyStatement`), as in the model card; empty when no
            source reports one (decision record 020). Never estimated.
    """

    model_id: str
    name: str
    family: str
    maturity: str
    sources: tuple[str, ...]
    products: tuple[str, ...]
    ranges: tuple[ValidityRange, ...] = ()
    api: tuple[str, ...] = ()
    expected_accuracy: tuple[AccuracyStatement, ...] = ()

    def __post_init__(self) -> None:
        if self.maturity not in MATURITY_LEVELS:
            raise ValueError(f"maturity must be one of {MATURITY_LEVELS}, got {self.maturity!r}")
        object.__setattr__(self, "sources", tuple(self.sources))
        object.__setattr__(self, "products", tuple(self.products))
        object.__setattr__(self, "ranges", tuple(self.ranges))
        object.__setattr__(self, "api", tuple(self.api))
        object.__setattr__(self, "expected_accuracy", tuple(self.expected_accuracy))
        for i, statement in enumerate(self.expected_accuracy):
            if not isinstance(statement, AccuracyStatement):
                raise ValueError(f"expected_accuracy[{i}] must be an AccuracyStatement")
        for key in ("sources", "products"):
            for i, value in enumerate(getattr(self, key)):
                if not isinstance(value, str) or not value:
                    raise ValueError(f"{key}[{i}] must be a non-empty string, got {value!r}")
        for i, statement in enumerate(self.expected_accuracy):
            if statement.kind == "literature" and statement.source not in self.sources:
                raise ValueError(
                    f"expected_accuracy[{i}].source {statement.source!r} must be one of "
                    f"the sources {list(self.sources)} (decision record 020)"
                )
        for i, path in enumerate(self.api):
            if not isinstance(path, str) or not path.startswith("metalurgia."):
                raise ValueError(
                    f"api[{i}] must be an import path starting with 'metalurgia.', got {path!r}"
                )
        if len(set(self.api)) != len(self.api):
            raise ValueError(f"api of {self.model_id!r} lists a path twice")

    @property
    def card(self) -> str:
        """Path of the model card, relative to the repository root."""
        return f"docs/models/{self.model_id}.md"

    def to_dict(self) -> dict[str, Any]:
        """JSON-ready representation (one entry of :func:`metalurgia.catalog.to_dict`)."""
        return {
            "model_id": self.model_id,
            "name": self.name,
            "family": self.family,
            "maturity": self.maturity,
            "sources": list(self.sources),
            "products": list(self.products),
            "ranges": [r.to_dict() for r in self.ranges],
            "api": list(self.api),
            "expected_accuracy": [s.to_dict() for s in self.expected_accuracy],
            "card": self.card,
        }

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> ModelInfo:
        """Inverse of :meth:`to_dict`; ``api``, ``expected_accuracy`` and ``card`` are
        optional (``card`` is derived from ``model_id`` and must agree with it)."""
        check_keys(
            data,
            required={"model_id", "name", "family", "maturity", "sources", "products"},
            optional={"ranges", "api", "expected_accuracy", "card"},
            name="model info",
        )
        for key in ("sources", "products", "ranges", "api", "expected_accuracy"):
            if key in data and not isinstance(data[key], (list, tuple)):
                raise ValueError(f"{key} must be a list, got {type(data[key]).__name__}")
        info = cls(
            model_id=str(data["model_id"]),
            name=str(data["name"]),
            family=str(data["family"]),
            maturity=str(data["maturity"]),
            sources=tuple(data["sources"]),
            products=tuple(data["products"]),
            ranges=tuple(ValidityRange.from_dict(r) for r in data.get("ranges", ())),
            api=tuple(data.get("api", ())),
            expected_accuracy=tuple(
                AccuracyStatement.from_dict(s) for s in data.get("expected_accuracy", ())
            ),
        )
        if "card" in data and data["card"] != info.card:
            raise ValueError(f"card must be {info.card!r}, got {data['card']!r}")
        return info


# ---------------------------------------------------------------------------- parameters
def _to_json(value: Any) -> Any:
    if isinstance(value, tuple):
        return [_to_json(v) for v in value]
    return value


def _is_int_field(field_type: Any) -> bool:
    # Annotations are strings under ``from __future__ import annotations``.
    return field_type is int or field_type == "int"


def _from_json(value: Any, field_type: Any) -> Any:
    if isinstance(value, list):
        return tuple(value)
    # JSON writers and other languages may give 2.0 for an integer: accept an integral
    # float for an ``int`` field and store it as ``int``.
    if _is_int_field(field_type) and isinstance(value, float) and value.is_integer():
        return int(value)
    return value


@dataclass(frozen=True, kw_only=True)
class UnitParams:
    """Base class of the immutable parameter objects of the units (decision 012, §2).

    Subclasses are ``@dataclass(frozen=True, kw_only=True)`` with JSON-typed fields and
    validate them in ``__post_init__``.
    """

    def to_dict(self) -> dict[str, Any]:
        """JSON-ready representation: one key per field."""
        return {f.name: _to_json(getattr(self, f.name)) for f in dataclasses.fields(self)}

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> Any:
        """Inverse of :meth:`to_dict`: validates the keys, then the values (constructor).

        Lists become tuples, and an integral float (``2.0``) given for an ``int`` field
        becomes ``int``.

        Raises:
            ValueError: If a required field is missing, a key is unknown or a value is
                invalid.
        """
        fields = dataclasses.fields(cls)
        required = {
            f.name
            for f in fields
            if f.default is dataclasses.MISSING and f.default_factory is dataclasses.MISSING
        }
        optional = {f.name for f in fields} - required
        check_keys(data, required=required, optional=optional, name=f"{cls.__name__}")
        types = {f.name: f.type for f in fields}
        values = {k: _from_json(v, types[k]) for k, v in data.items()}
        return cls(**values)


# -------------------------------------------------------------------------------- result
def _frozen_vectors(vectors: Mapping[str, Any], name: str) -> Mapping[str, FloatArray]:
    if not isinstance(vectors, Mapping):
        raise ValueError(f"{name} must be a mapping of names to sequences of numbers")
    return MappingProxyType(
        {str(k): frozen(float_array(v, f"{name}[{k!r}]")) for k, v in vectors.items()}
    )


@dataclass(frozen=True, kw_only=True, eq=False)
class UnitResult:
    """Result of ``unit.run(feed)`` (decision 012, section 4).

    Args:
        model_id: Model that produced the result.
        params: Parameters used, as ``params.to_dict()``.
        products: Product streams by name.
        quantities: Scalar equipment quantities, unit-suffixed names.
        partition: For each product, the fraction of each feed size class that reports to
            it (actual curve, bypass included).
        curves: Other per-size-class outputs of the model (corrected curve…).
        validity: Validity report.
    """

    model_id: str
    params: Mapping[str, Any]
    products: Mapping[str, Stream]
    quantities: Mapping[str, float] = field(default_factory=dict)
    partition: Mapping[str, FloatArray] = field(default_factory=dict)
    curves: Mapping[str, FloatArray] = field(default_factory=dict)
    validity: ValidityReport = field(default_factory=ValidityReport)

    def __post_init__(self) -> None:
        if not isinstance(self.products, Mapping) or not self.products:
            raise ValueError("products must be a non-empty mapping of names to Stream")
        for name, stream in self.products.items():
            if not isinstance(stream, Stream):
                raise ValueError(f"products[{name!r}] must be a Stream, got {stream!r}")
        if not isinstance(self.validity, ValidityReport):
            raise ValueError("validity must be a ValidityReport")
        if not isinstance(self.params, Mapping) or not isinstance(self.quantities, Mapping):
            raise ValueError("params and quantities must be mappings")
        object.__setattr__(self, "params", MappingProxyType(dict(self.params)))
        object.__setattr__(self, "products", MappingProxyType(dict(self.products)))
        object.__setattr__(
            self,
            "quantities",
            MappingProxyType(
                {str(k): finite_float(v, f"quantities[{k!r}]") for k, v in self.quantities.items()}
            ),
        )
        object.__setattr__(self, "partition", _frozen_vectors(self.partition, "partition"))
        object.__setattr__(self, "curves", _frozen_vectors(self.curves, "curves"))

    def product(self, name: str) -> Stream:
        """The product stream called ``name``.

        Raises:
            ValueError: If there is no such product; the message lists the valid names.
        """
        try:
            return self.products[name]
        except KeyError:
            raise ValueError(
                f"name {name!r} is not a product of {self.model_id}; "
                f"products: {list(self.products)}"
            ) from None

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, UnitResult):
            return NotImplemented

        def same(a: Mapping[str, FloatArray], b: Mapping[str, FloatArray]) -> bool:
            return a.keys() == b.keys() and all(np.array_equal(a[k], b[k]) for k in a)

        return (
            self.model_id == other.model_id
            and dict(self.params) == dict(other.params)
            and dict(self.products) == dict(other.products)
            and dict(self.quantities) == dict(other.quantities)
            and same(self.partition, other.partition)
            and same(self.curves, other.curves)
            and self.validity == other.validity
        )

    __hash__ = None  # type: ignore[assignment]

    def to_dict(self) -> dict[str, Any]:
        """JSON-ready representation (decision 012, section 6)."""
        return {
            "model_id": self.model_id,
            "params": dict(self.params),
            "products": {k: s.to_dict() for k, s in self.products.items()},
            "quantities": dict(self.quantities),
            "partition": {k: v.tolist() for k, v in self.partition.items()},
            "curves": {k: v.tolist() for k, v in self.curves.items()},
            "validity": self.validity.to_dict(),
        }

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> UnitResult:
        """Inverse of :meth:`to_dict`; validates keys and values."""
        keys = {"model_id", "params", "products", "quantities", "partition", "curves", "validity"}
        check_keys(data, required=keys, optional=set(), name="unit result")
        products = data["products"]
        if not isinstance(products, Mapping):
            raise ValueError("products must be a mapping of names to streams")
        return cls(
            model_id=str(data["model_id"]),
            params=data["params"],
            products={k: Stream.from_dict(v) for k, v in products.items()},
            quantities=data["quantities"],
            partition=data["partition"],
            curves=data["curves"],
            validity=ValidityReport.from_dict(data["validity"]),
        )


# ---------------------------------------------------------------------------------- unit
_REGISTRY: dict[str, type[Unit]] = {}


class Unit(ABC):
    """Base class of every equipment model (decision 012).

    Subclasses set the class attributes ``info`` (:class:`ModelInfo`) and
    ``params_type`` (their :class:`UnitParams` subclass) and implement ``_simulate``.
    """

    info: ClassVar[ModelInfo]
    params_type: ClassVar[type[UnitParams]]

    def __init_subclass__(cls, **kwargs: Any) -> None:
        super().__init_subclass__(**kwargs)
        info = cls.__dict__.get("info")
        if info is None:
            return
        known = _REGISTRY.get(info.model_id)
        if known is not None:
            if _same_definition(known, cls):
                return  # the same class, imported twice: keep the first registration
            raise ValueError(
                f"model_id {info.model_id!r} is already registered by "
                f"{known.__module__}.{known.__qualname__}"
            )
        _REGISTRY[info.model_id] = cls

    def __init__(self, *, params: UnitParams) -> None:
        if not isinstance(params, self.params_type):
            raise ValueError(
                f"params must be a {self.params_type.__name__}, got {type(params).__name__}"
            )
        self._params = params

    @property
    def params(self) -> Any:
        """The immutable parameters of this unit."""
        return self._params

    def with_params(self, **changes: Any) -> Unit:
        """A new unit of the same model with some parameters changed (no side effects)."""
        return type(self)(params=dataclasses.replace(self._params, **changes))

    def run(self, feed: Stream, *, warn: bool = True) -> UnitResult:
        """Simulate the unit for ``feed`` (steady state).

        Emits one :class:`~metalurgia.errors.ModelRangeWarning` if the result is outside
        the validity range of the model; the result is returned anyway, with the detail
        in ``result.validity``. With ``warn=False`` no warning is emitted: the result,
        its validity report and the conservation check are the same (decision 016).

        Every result is checked for conservation before it is returned: the products
        add up to the feed, class by class and in water, and the partitions of each class
        add up to 1 (relative 1e-9, ROADMAP 6.4).

        Raises:
            ValueError: If ``feed`` is not a :class:`~metalurgia.core.Stream`, or the model
                cannot treat it (the message says why).
            RuntimeError: If the model's result does not conserve mass, water or partition
                (an internal error of the model, never a user error).
        """
        if not isinstance(feed, Stream):
            raise ValueError(f"feed must be a Stream, got {type(feed).__name__}")
        if not isinstance(warn, bool):
            raise ValueError(f"warn must be True or False, got {warn!r}")
        result = self._simulate(feed)
        _check_conservation(self.info.model_id, feed, result)
        if warn and not result.validity.ok:
            detail = "; ".join(issue.message for issue in result.validity.issues)
            warnings.warn(f"{self.info.model_id}: {detail}", ModelRangeWarning, stacklevel=2)
        return result

    @abstractmethod
    def _simulate(self, feed: Stream) -> UnitResult:
        """Model calculation; returns the full result including its validity report."""

    def to_dict(self) -> dict[str, Any]:
        """``{"model_id": ..., "params": {...}}`` (rebuild with :func:`unit_from_dict`)."""
        return {"model_id": self.info.model_id, "params": self._params.to_dict()}

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, Unit):
            return NotImplemented
        return type(self) is type(other) and self._params == other._params

    def __hash__(self) -> int:
        return hash((type(self), self._params))

    def __repr__(self) -> str:
        return f"{type(self).__name__}(params={self._params!r})"


CONSERVATION_RTOL = 1e-9


def _check_conservation(model_id: str, feed: Stream, result: UnitResult) -> None:
    """Raise ``RuntimeError`` if ``result`` does not conserve the ``feed`` (decision 012)."""

    def fail(what: str) -> None:
        raise RuntimeError(f"internal error in {model_id}: {what} (decision record 012)")

    n = feed.size_series.n_classes
    for name, stream in result.products.items():
        if stream.size_series != feed.size_series:
            fail(f"product {name!r} does not share the size series of the feed")
    scale = max(feed.total_solids_tph, feed.water_m3h, 1.0)
    atol = CONSERVATION_RTOL * scale
    solids = np.sum([s.solids_tph for s in result.products.values()], axis=0)
    if not np.allclose(solids, feed.solids_tph, rtol=CONSERVATION_RTOL, atol=atol):
        fail("the products do not add up to the feed solids in every size class")
    water = math.fsum(s.water_m3h for s in result.products.values())
    if not math.isclose(water, feed.water_m3h, rel_tol=CONSERVATION_RTOL, abs_tol=atol):
        fail("the products do not add up to the feed water")
    if result.partition:
        if set(result.partition) != set(result.products):
            fail("partition must have one vector per product")
        vectors = list(result.partition.values())
        if any(v.size != n for v in vectors):
            fail(f"each partition vector must have {n} values (one per size class)")
        if not np.allclose(np.sum(vectors, axis=0), 1.0, rtol=0.0, atol=CONSERVATION_RTOL):
            fail("the partitions of the products do not add up to 1 in every size class")


def _source_file(cls: type) -> str | None:
    try:
        path = inspect.getsourcefile(cls)
    except TypeError:  # module not importable by name (e.g. built on the fly)
        return None
    return None if path is None else os.path.normcase(os.path.realpath(path))


def _same_definition(known: type, new: type) -> bool:
    """Whether ``new`` is ``known`` defined again by a second import of its module.

    Pytest's importlib mode imports a module a second time, under another name, to
    collect its doctests; the class is then defined again from the same source file.
    Anything else with the same ``model_id`` (another class, another module or package)
    is a real duplicate.
    """
    if known.__qualname__ != new.__qualname__:
        return False
    if known.__module__ == new.__module__:
        return True
    source = _source_file(new)
    return source is not None and source == _source_file(known)


def registered_units() -> Mapping[str, type[Unit]]:
    """Unit classes by ``model_id`` (read-only view)."""
    return MappingProxyType(_REGISTRY)


def unit_from_dict(data: Mapping[str, Any]) -> Unit:
    """Rebuild a unit from :meth:`Unit.to_dict`.

    Raises:
        ValueError: If the keys are wrong, the ``model_id`` is unknown (the message lists
            the known ones) or the parameters are invalid.
    """
    check_keys(data, required={"model_id", "params"}, optional=set(), name="unit")
    model_id = data["model_id"]
    try:
        cls = _REGISTRY[model_id]
    except (KeyError, TypeError):
        raise ValueError(
            f"model_id {model_id!r} is not a registered unit; known: {sorted(_REGISTRY)}"
        ) from None
    return cls(params=cls.params_type.from_dict(data["params"]))
