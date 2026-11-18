"""Survey data model: streams, measurements with their errors, nodes (decision 015).

A :class:`Survey` describes one sampling campaign: the shared sieve series, the assayed
elements and their units, the measured quantities of every stream with a standard
deviation each, and the balance nodes (inputs, outputs and what each one conserves).
It is the input of :func:`metalurgia.balance.reconcile` and round-trips through JSON
(``schema_version`` 1)::

    {"schema_version": 1, "name": "...", "solids_density_tm3": 2.8,
     "sizes_um": [...], "psd_basis": "retained", "elements": {"Cu": "%"},
     "basis": {"stream": "feed", "solids_tph": 100},
     "error_model": {"retained_pct": {"preset": "napier1996_sizing"}},
     "streams": [{"id": "feed", "solids_pct": {"value": 55, "sd": 1}, ...}, ...],
     "nodes": [{"id": "cyclone", "inputs": ["feed"], "outputs": ["uf", "of"]}]}

A measurement is ``null`` (not measured), a bare number (its sd comes from the error
model), ``{"value", "sd"}``, ``{"value", "rel_sd"}`` or ``{"value", "fixed": true}``
(exact). Errors are always explicit: a measurement without an sd and without an entry in
the error model is a ``ValueError`` (decision 015, section 4). The only preset is
``napier1996_sizing`` for % retained (NAPIER1996 Table 5.6, p. 127), used only when
named.

Every invalid input raises ``ValueError`` whose message starts with the path of the
field, e.g. ``streams[2].retained_pct[5].sd must be > 0, got -1``.
"""

from __future__ import annotations

import math
import re
from collections.abc import Iterator, Mapping, Sequence
from dataclasses import dataclass, field
from types import MappingProxyType
from typing import Any

from metalurgia.core._validation import check_keys, finite_float, positive
from metalurgia.core.sizes import SizeSeries
from metalurgia.core.stream import ASSAY_UNITS, Stream
from metalurgia.units.base import ModelInfo

__all__ = [
    "NAPIER1996_SIZING",
    "NAPIER1996_SIZING_INFO",
    "QUANTITIES",
    "SCHEMA_VERSION",
    "Basis",
    "Conservation",
    "ErrorModel",
    "Measurement",
    "MeasuredValue",
    "Survey",
    "SurveyErrorModel",
    "SurveyNode",
    "SurveyStream",
]

SCHEMA_VERSION = 1
#: Measured quantities of a stream, in the order the variables are built.
QUANTITIES = ("solids_tph", "water_m3h", "solids_pct", "retained_pct", "assays")
_ID = re.compile(r"^[A-Za-z0-9_-]{1,64}$")
#: Retained-sum window outside which a PSD is taken as entered in fractions or garbage.
_RETAINED_SUM = (50.0, 150.0)


def _path_id(value: Any, path: str) -> str:
    if not isinstance(value, str) or not _ID.match(value):
        raise ValueError(
            f"{path} must be 1-64 letters, digits, '_' or '-' (no '.' or '['), got {value!r}"
        )
    return value


# --------------------------------------------------------------------------- measurement
@dataclass(frozen=True, kw_only=True)
class Measurement:
    """One measured value.

    Args:
        value: The measured value, in the unit of its quantity.
        sd: Standard deviation (> 0), or ``None`` to take it from the error model.
        fixed: ``True`` for an exact value (sd 0): it is substituted as a constant and
            never adjusted.

    Examples:
        >>> Measurement(value=34.4, sd=1.0).to_dict()
        {'value': 34.4, 'sd': 1.0}
    """

    value: float
    sd: float | None = None
    fixed: bool = False

    def __post_init__(self) -> None:
        object.__setattr__(self, "value", finite_float(self.value, "value"))
        if not isinstance(self.fixed, bool):
            raise ValueError(f"fixed must be true or false, got {self.fixed!r}")
        if self.sd is not None:
            if self.fixed:
                raise ValueError("sd must not be given for a fixed measurement")
            object.__setattr__(self, "sd", positive(self.sd, "sd"))

    def to_dict(self) -> float | dict[str, Any]:
        """``{"value", "sd"}``, ``{"value", "fixed": true}``, or the bare value."""
        if self.fixed:
            return {"value": self.value, "fixed": True}
        if self.sd is not None:
            return {"value": self.value, "sd": self.sd}
        return self.value

    @classmethod
    def parse(cls, raw: Any, path: str) -> Measurement | None:
        """A measurement from its JSON form (``null`` gives ``None``); see the module."""
        if raw is None:
            return None
        if not isinstance(raw, Mapping):
            return cls(value=finite_float(raw, path))
        check_keys(raw, required={"value"}, optional={"sd", "rel_sd", "fixed"}, name=path)
        value = finite_float(raw["value"], f"{path}.value")
        given = [k for k in ("sd", "rel_sd", "fixed") if k in raw]
        if len(given) > 1:
            raise ValueError(f"{path}: give one of sd, rel_sd or fixed, got {given}")
        if "sd" in raw:
            return cls(value=value, sd=positive(raw["sd"], f"{path}.sd"))
        if "rel_sd" in raw:
            rel = positive(raw["rel_sd"], f"{path}.rel_sd")
            if value == 0:
                raise ValueError(f"{path}.rel_sd gives sd 0 for a zero value; give an sd")
            return cls(value=value, sd=rel * abs(value))
        if "fixed" in raw:
            if raw["fixed"] is not True:
                raise ValueError(f"{path}.fixed must be true, got {raw['fixed']!r}")
            return cls(value=value, fixed=True)
        return cls(value=value)


# --------------------------------------------------------------------------- error model
@dataclass(frozen=True, kw_only=True)
class ErrorModel:
    """Standard deviation of a measured value ``x``: ``min(cap, abs + rel*|x|)``.

    Args:
        abs: Absolute part (>= 0), in the unit of the quantity.
        rel: Relative part (>= 0).
        cap: Upper limit of the sd (> 0), or ``None``.
        preset: Name of the published model this one reproduces, or ``None``.

    ``abs + rel`` must be > 0. The sd is evaluated on the measured value and frozen
    during the solve, so the result is deterministic.

    Examples:
        >>> round(NAPIER1996_SIZING.sd(5.0), 6), NAPIER1996_SIZING.sd(20.0)
        (0.6, 1.0)
    """

    abs: float = 0.0
    rel: float = 0.0
    cap: float | None = None
    preset: str | None = None

    def __post_init__(self) -> None:
        a = finite_float(self.abs, "abs")
        r = finite_float(self.rel, "rel")
        if a < 0 or r < 0:
            raise ValueError(f"abs and rel must be >= 0, got abs={a!r}, rel={r!r}")
        if a + r <= 0:
            raise ValueError("abs + rel must be > 0 (an error model must give an sd)")
        object.__setattr__(self, "abs", a)
        object.__setattr__(self, "rel", r)
        if self.cap is not None:
            object.__setattr__(self, "cap", positive(self.cap, "cap"))

    def sd(self, value: float) -> float:
        """Standard deviation for the measured ``value``."""
        sd = self.abs + self.rel * abs(value)
        return sd if self.cap is None else min(self.cap, sd)

    def to_dict(self) -> dict[str, Any]:
        """``{"preset": name}`` for a preset, else ``{"abs", "rel", "cap"}``."""
        if self.preset is not None:
            return {"preset": self.preset}
        return {"abs": self.abs, "rel": self.rel, "cap": self.cap}

    @classmethod
    def from_dict(cls, data: Any, path: str = "error_model") -> ErrorModel:
        """Inverse of :meth:`to_dict`; ``{"preset": "napier1996_sizing"}`` is the preset."""
        if isinstance(data, Mapping) and "preset" in data:
            check_keys(data, required={"preset"}, optional=set(), name=path)
            name = data["preset"]
            if name not in PRESETS:
                raise ValueError(f"{path}.preset must be one of {sorted(PRESETS)}, got {name!r}")
            return PRESETS[name]
        check_keys(data, required=set(), optional={"abs", "rel", "cap"}, name=path)
        try:
            return cls(abs=data.get("abs", 0.0), rel=data.get("rel", 0.0), cap=data.get("cap"))
        except ValueError as error:
            raise ValueError(f"{path}: {error}") from None


#: NAPIER1996 Table 5.6 (p. 127), the "Whiten" sizing errors: sd 1 % (absolute) above 9 %
#: retained in a √2 size fraction, otherwise ``0.1 + x/10``; the same as
#: ``min(1, 0.1 + 0.1*x)``. For % retained only, and only when named.
NAPIER1996_SIZING = ErrorModel(abs=0.1, rel=0.1, cap=1.0, preset="napier1996_sizing")
PRESETS: Mapping[str, ErrorModel] = MappingProxyType({"napier1996_sizing": NAPIER1996_SIZING})

#: Metadata of the sizing error model (``docs/models/balance.error_model.napier1996_sizing.md``).
NAPIER1996_SIZING_INFO = ModelInfo(
    model_id="balance.error_model.napier1996_sizing",
    name="Sizing error model of NAPIER1996 Table 5.6",
    family="balance",
    maturity="N1",
    sources=("NAPIER1996",),
    products=(),
    api=tuple(
        "metalurgia.balance." + name
        for name in (
            "NAPIER1996_SIZING",
            "ErrorModel",
            "SurveyErrorModel",
        )
    ),
)


@dataclass(frozen=True, kw_only=True)
class SurveyErrorModel:
    """Error models by quantity, applied to measurements that carry no explicit sd.

    Every field is optional; an entry is used only for measurements without their own
    sd. ``assays`` maps element names to their error model.
    """

    solids_tph: ErrorModel | None = None
    water_m3h: ErrorModel | None = None
    solids_pct: ErrorModel | None = None
    retained_pct: ErrorModel | None = None
    assays: Mapping[str, ErrorModel] = field(default_factory=dict)

    def __post_init__(self) -> None:
        for name in ("solids_tph", "water_m3h", "solids_pct", "retained_pct"):
            model = getattr(self, name)
            if model is not None and not isinstance(model, ErrorModel):
                raise ValueError(f"error_model.{name} must be an ErrorModel")
            if model is not None and model.preset is not None and name != "retained_pct":
                raise ValueError(f"error_model.{name}: preset {model.preset!r} is for % retained")
        if not isinstance(self.assays, Mapping):
            raise ValueError("error_model.assays must be a mapping of elements to models")
        for element, model in self.assays.items():
            if not isinstance(model, ErrorModel) or model.preset is not None:
                raise ValueError(f"error_model.assays.{element} must be an ErrorModel (no preset)")
        object.__setattr__(self, "assays", MappingProxyType(dict(self.assays)))

    def get(self, quantity: str, element: str | None = None) -> ErrorModel | None:
        """The model of ``quantity`` (and ``element`` for assays), or ``None``."""
        if quantity == "assays":
            return self.assays.get(element or "")
        return getattr(self, quantity)  # type: ignore[no-any-return]

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, SurveyErrorModel):
            return NotImplemented
        return self.to_dict() == other.to_dict()

    __hash__ = None  # type: ignore[assignment]

    def to_dict(self) -> dict[str, Any]:
        """JSON-ready representation; only the entries that are set."""
        out: dict[str, Any] = {}
        for name in ("solids_tph", "water_m3h", "solids_pct", "retained_pct"):
            model = getattr(self, name)
            if model is not None:
                out[name] = model.to_dict()
        if self.assays:
            out["assays"] = {e: m.to_dict() for e, m in self.assays.items()}
        return out

    @classmethod
    def from_dict(cls, data: Any) -> SurveyErrorModel:
        """Inverse of :meth:`to_dict`."""
        names = {"solids_tph", "water_m3h", "solids_pct", "retained_pct", "assays"}
        check_keys(data, required=set(), optional=names, name="error_model")
        kwargs: dict[str, Any] = {}
        for name in ("solids_tph", "water_m3h", "solids_pct", "retained_pct"):
            if data.get(name) is not None:
                kwargs[name] = ErrorModel.from_dict(data[name], f"error_model.{name}")
        assays = data.get("assays") or {}
        if not isinstance(assays, Mapping):
            raise ValueError("error_model.assays must be a mapping of elements to models")
        kwargs["assays"] = {
            str(e): ErrorModel.from_dict(m, f"error_model.assays.{e}") for e, m in assays.items()
        }
        return cls(**kwargs)


# --------------------------------------------------------------------------- streams/nodes
@dataclass(frozen=True, kw_only=True)
class SurveyStream:
    """A sampled (or unsampled) stream of a survey.

    Args:
        id: Identifier, 1-64 letters, digits, ``_`` or ``-``.
        name: Optional description.
        kind: ``"slurry"`` (default) or ``"water"`` (a water addition: no solids).
        solids_density_tm3: Override of the survey solids density, or ``None``.
        solids_tph, water_m3h, solids_pct: Measurements or ``None``.
        retained_pct: One measurement (or ``None``) per size class, % retained, pan last;
            ``None`` if no size distribution was measured.
        assays: Global assay per element, in the survey unit of the element.
    """

    id: str
    name: str = ""
    kind: str = "slurry"
    solids_density_tm3: float | None = None
    solids_tph: Measurement | None = None
    water_m3h: Measurement | None = None
    solids_pct: Measurement | None = None
    retained_pct: tuple[Measurement | None, ...] | None = None
    assays: Mapping[str, Measurement] = field(default_factory=dict)

    def __post_init__(self) -> None:
        _path_id(self.id, "id")
        if self.kind not in ("slurry", "water"):
            raise ValueError(f"kind must be 'slurry' or 'water', got {self.kind!r}")
        if self.solids_density_tm3 is not None:
            object.__setattr__(
                self, "solids_density_tm3", positive(self.solids_density_tm3, "solids_density_tm3")
            )
        if self.retained_pct is not None:
            object.__setattr__(self, "retained_pct", tuple(self.retained_pct))
        object.__setattr__(self, "assays", MappingProxyType(dict(self.assays)))
        if self.kind == "water":
            for name in ("solids_tph", "solids_pct"):
                if getattr(self, name) is not None:
                    raise ValueError(f"{name} must not be measured on a water stream")
            if self.retained_pct is not None or self.assays:
                raise ValueError("retained_pct and assays must not be measured on a water stream")

    def measured(self) -> Iterator[tuple[str, int | None, str | None, Measurement]]:
        """``(quantity, class index, element, measurement)`` of every measured value."""
        for name in ("solids_tph", "water_m3h", "solids_pct"):
            m = getattr(self, name)
            if m is not None:
                yield name, None, None, m
        for k, m in enumerate(self.retained_pct or ()):
            if m is not None:
                yield "retained_pct", k, None, m
        for element, m in self.assays.items():
            yield "assays", None, element, m

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, SurveyStream):
            return NotImplemented
        return self.to_dict() == other.to_dict()

    __hash__ = None  # type: ignore[assignment]

    def to_dict(self) -> dict[str, Any]:
        """JSON-ready representation (only the keys that are set)."""
        out: dict[str, Any] = {"id": self.id}
        if self.name:
            out["name"] = self.name
        if self.kind != "slurry":
            out["kind"] = self.kind
        if self.solids_density_tm3 is not None:
            out["solids_density_tm3"] = self.solids_density_tm3
        for name in ("solids_tph", "water_m3h", "solids_pct"):
            m = getattr(self, name)
            if m is not None:
                out[name] = m.to_dict()
        if self.retained_pct is not None:
            out["retained_pct"] = [None if m is None else m.to_dict() for m in self.retained_pct]
        if self.assays:
            out["assays"] = {e: m.to_dict() for e, m in self.assays.items()}
        return out


@dataclass(frozen=True, kw_only=True)
class Conservation:
    """What a node conserves.

    Args:
        solids: Dry solids (default ``True``).
        water: Water (default ``True``).
        sizes: Solids of each size class (default ``True``); ``False`` for a grinding
            device, where size is not conserved (WILLS2016 Ex. 3.13). Requires
            ``solids``.
        elements: ``"all"`` (default) or the names of the conserved elements.
    """

    solids: bool = True
    water: bool = True
    sizes: bool = True
    elements: str | tuple[str, ...] = "all"

    def __post_init__(self) -> None:
        for name in ("solids", "water", "sizes"):
            if not isinstance(getattr(self, name), bool):
                raise ValueError(f"{name} must be true or false, got {getattr(self, name)!r}")
        if self.sizes and not self.solids:
            raise ValueError("sizes requires solids: a node that conserves sizes conserves solids")
        if self.elements != "all":
            if isinstance(self.elements, str) or not isinstance(self.elements, Sequence):
                raise ValueError(f"elements must be 'all' or a list, got {self.elements!r}")
            object.__setattr__(self, "elements", tuple(str(e) for e in self.elements))

    def to_dict(self) -> dict[str, Any]:
        """JSON-ready representation."""
        elements = self.elements if self.elements == "all" else list(self.elements)
        return {
            "solids": self.solids,
            "water": self.water,
            "sizes": self.sizes,
            "elements": elements,
        }


@dataclass(frozen=True, kw_only=True)
class SurveyNode:
    """A balance envelope: input streams, output streams and what it conserves."""

    id: str
    inputs: tuple[str, ...]
    outputs: tuple[str, ...]
    conserve: Conservation = field(default_factory=Conservation)

    def __post_init__(self) -> None:
        _path_id(self.id, "id")
        for name in ("inputs", "outputs"):
            ids = getattr(self, name)
            if isinstance(ids, str) or not isinstance(ids, Sequence) or not ids:
                raise ValueError(f"{name} must be a non-empty list of stream ids")
            object.__setattr__(self, name, tuple(ids))
        if not isinstance(self.conserve, Conservation):
            raise ValueError("conserve must be a Conservation")

    def to_dict(self) -> dict[str, Any]:
        """JSON-ready representation."""
        return {
            "id": self.id,
            "inputs": list(self.inputs),
            "outputs": list(self.outputs),
            "conserve": self.conserve.to_dict(),
        }


@dataclass(frozen=True, kw_only=True)
class Basis:
    """Absolute flow scale: ``stream`` carries ``solids_tph`` (exact)."""

    stream: str
    solids_tph: float

    def __post_init__(self) -> None:
        _path_id(self.stream, "basis.stream")
        object.__setattr__(self, "solids_tph", positive(self.solids_tph, "basis.solids_tph"))

    def to_dict(self) -> dict[str, Any]:
        """JSON-ready representation."""
        return {"stream": self.stream, "solids_tph": self.solids_tph}


@dataclass(frozen=True, kw_only=True)
class MeasuredValue:
    """One measured value of a survey with its resolved standard deviation.

    ``key`` is the stable measurement key (``"cf.solids_pct"``, ``"cf.retained_pct[3]"``,
    ``"cf.assays.Cu"``); ``sd`` is 0 for a fixed value; ``sd_source`` is ``"given"``,
    ``"fixed"`` or ``"error_model"``.
    """

    key: str
    stream: str
    quantity: str
    index: int | None
    element: str | None
    value: float
    sd: float
    fixed: bool
    sd_source: str


def measurement_key(stream: str, quantity: str, index: int | None, element: str | None) -> str:
    """The stable key of a quantity of a stream (decision 015, section 1)."""
    if quantity == "retained_pct":
        return f"{stream}.retained_pct[{index}]"
    if quantity == "assays":
        return f"{stream}.assays.{element}"
    return f"{stream}.{quantity}"


# --------------------------------------------------------------------------------- survey
@dataclass(frozen=True, kw_only=True, eq=False)
class Survey:
    """One sampling campaign: streams with measurements and balance nodes.

    Args:
        name: Name of the campaign.
        solids_density_tm3: Default solids density of every stream (t/m³).
        streams: At least two streams.
        nodes: At least one node.
        sizes_um: Sieve apertures (µm), strictly descending; required if a size
            distribution is measured.
        elements: Assayed elements and their unit (``"%"``, ``"g/t"``, ``"ppm"``).
        basis: Absolute scale when no solids or water flow is measured.
        error_model: Error models for measurements without their own sd.

    Raises:
        ValueError: If anything is inconsistent; the message starts with the path of the
            offending field.

    Examples:
        >>> survey = Survey.from_dict({
        ...     "schema_version": 1, "name": "cyclone", "solids_density_tm3": 2.8,
        ...     "basis": {"stream": "f", "solids_tph": 100},
        ...     "streams": [{"id": "f", "solids_pct": {"value": 55, "sd": 1}},
        ...                 {"id": "u", "solids_pct": {"value": 70, "sd": 1}},
        ...                 {"id": "o", "solids_pct": {"value": 41, "sd": 1}}],
        ...     "nodes": [{"id": "cyc", "inputs": ["f"], "outputs": ["u", "o"]}]})
        >>> [m.key for m in survey.measured_values()]
        ['f.solids_pct', 'u.solids_pct', 'o.solids_pct']
    """

    name: str
    solids_density_tm3: float
    streams: tuple[SurveyStream, ...]
    nodes: tuple[SurveyNode, ...]
    sizes_um: tuple[float, ...] | None = None
    elements: Mapping[str, str] = field(default_factory=dict)
    basis: Basis | None = None
    error_model: SurveyErrorModel = field(default_factory=SurveyErrorModel)

    def __post_init__(self) -> None:
        if not isinstance(self.name, str):
            raise ValueError(f"name must be a string, got {self.name!r}")
        object.__setattr__(
            self, "solids_density_tm3", positive(self.solids_density_tm3, "solids_density_tm3")
        )
        if self.sizes_um is not None:
            try:
                series = SizeSeries(sizes_um=self.sizes_um)
            except ValueError as error:
                raise ValueError(f"sizes_um: {error}") from None
            object.__setattr__(self, "sizes_um", series.sizes_um)
        if not isinstance(self.elements, Mapping):
            raise ValueError("elements must be a mapping of element names to units")
        for element, unit in self.elements.items():
            if not isinstance(element, str) or not element or "." in element:
                raise ValueError(f"elements: names must be non-empty without '.', got {element!r}")
            if unit not in ASSAY_UNITS:
                raise ValueError(
                    f"elements.{element} must be one of {sorted(ASSAY_UNITS)}, got {unit!r}"
                )
        object.__setattr__(self, "elements", MappingProxyType(dict(self.elements)))
        if not isinstance(self.error_model, SurveyErrorModel):
            raise ValueError("error_model must be a SurveyErrorModel")
        object.__setattr__(self, "streams", tuple(self.streams))
        object.__setattr__(self, "nodes", tuple(self.nodes))
        self._check_streams()
        self._check_nodes()
        self._check_basis()
        for _ in self.measured_values():  # every measurement must resolve an sd
            pass

    # ------------------------------------------------------------------ validation
    def _check_streams(self) -> None:
        if len(self.streams) < 2:
            raise ValueError("streams must hold at least 2 streams")
        seen: set[str] = set()
        n_classes = None if self.sizes_um is None else len(self.sizes_um) + 1
        for i, s in enumerate(self.streams):
            path = f"streams[{i}]"
            if not isinstance(s, SurveyStream):
                raise ValueError(f"{path} must be a SurveyStream")
            if s.id in seen:
                raise ValueError(f"{path}.id {s.id!r} is repeated; stream ids must be unique")
            seen.add(s.id)
            for name in ("solids_tph", "water_m3h"):
                m = getattr(s, name)
                if m is not None and m.value < 0:
                    raise ValueError(f"{path}.{name} must be >= 0, got {m.value!r}")
            if s.solids_pct is not None and not 0 <= s.solids_pct.value <= 100:
                raise ValueError(
                    f"{path}.solids_pct must be in [0, 100], got {s.solids_pct.value!r}"
                )
            if s.retained_pct is not None:
                if n_classes is None:
                    raise ValueError(f"{path}.retained_pct needs sizes_um in the survey")
                if len(s.retained_pct) != n_classes:
                    raise ValueError(
                        f"{path}.retained_pct must have {n_classes} values (one per size "
                        f"class, pan last), got {len(s.retained_pct)}"
                    )
                for k, m in enumerate(s.retained_pct):
                    if m is not None and not 0 <= m.value <= 100:
                        raise ValueError(
                            f"{path}.retained_pct[{k}] must be in [0, 100], got {m.value!r}"
                        )
                if all(m is not None for m in s.retained_pct):
                    total = math.fsum(m.value for m in s.retained_pct if m is not None)
                    if not _RETAINED_SUM[0] <= total <= _RETAINED_SUM[1]:
                        raise ValueError(
                            f"{path}.retained_pct adds up to {total:g}, not about 100 "
                            "(fractions instead of %?)"
                        )
            for element, m in s.assays.items():
                if element not in self.elements:
                    raise ValueError(
                        f"{path}.assays.{element}: element not declared in elements "
                        f"{sorted(self.elements)}"
                    )
                maximum = 1.0 / ASSAY_UNITS[self.elements[element]]
                if not 0 <= m.value <= maximum:
                    raise ValueError(
                        f"{path}.assays.{element} must be in [0, {maximum:g}] "
                        f"{self.elements[element]}, got {m.value!r}"
                    )

    def _check_nodes(self) -> None:
        if not self.nodes:
            raise ValueError("nodes must hold at least 1 node")
        ids = {s.id for s in self.streams}
        node_ids: set[str] = set()
        source: dict[str, str] = {}
        sink: dict[str, str] = {}
        for i, node in enumerate(self.nodes):
            path = f"nodes[{i}]"
            if not isinstance(node, SurveyNode):
                raise ValueError(f"{path} must be a SurveyNode")
            if node.id in node_ids:
                raise ValueError(f"{path}.id {node.id!r} is repeated; node ids must be unique")
            node_ids.add(node.id)
            for name, owner in (("inputs", sink), ("outputs", source)):
                for j, sid in enumerate(getattr(node, name)):
                    if sid not in ids:
                        raise ValueError(f"{path}.{name}[{j}] {sid!r} is not a stream id")
                    if sid in owner:
                        role = "input" if name == "inputs" else "output"
                        raise ValueError(
                            f"{path}.{name}[{j}] {sid!r} is already an {role} of node "
                            f"{owner[sid]!r}; a stream is an {role} of at most one node"
                        )
                    owner[sid] = node.id
            both = set(node.inputs) & set(node.outputs)
            if both:
                raise ValueError(f"{path}: {sorted(both)} both an input and an output")
            if node.conserve.elements != "all":
                for element in node.conserve.elements:
                    if element not in self.elements:
                        raise ValueError(
                            f"{path}.conserve.elements: {element!r} is not declared in elements"
                        )
        loose = sorted(ids - set(source) - set(sink))
        if loose:
            raise ValueError(f"streams {loose} are not attached to any node")

    def _check_basis(self) -> None:
        flows = [
            s
            for s in self.streams
            if (s.solids_tph is not None and s.solids_tph.value > 0)
            or (s.water_m3h is not None and s.water_m3h.value > 0)
        ]
        if self.basis is None:
            if not flows:
                raise ValueError(
                    "basis is required: no solids or water flow is measured, so flows are only "
                    'relative; give {"stream": ..., "solids_tph": ...}'
                )
            return
        stream = self.stream(self.basis.stream, path="basis.stream")
        if stream.kind == "water":
            raise ValueError(f"basis.stream {stream.id!r} is a water stream; it carries no solids")
        if stream.solids_tph is not None:
            raise ValueError(
                f"basis.stream {stream.id!r} has a measured solids_tph; give it fixed instead"
            )

    # ------------------------------------------------------------------ access
    @property
    def size_series(self) -> SizeSeries | None:
        """The sieve series, or ``None`` if the survey has no sizes."""
        return None if self.sizes_um is None else SizeSeries(sizes_um=self.sizes_um)

    @property
    def n_classes(self) -> int:
        """Number of size classes (0 without sizes)."""
        return 0 if self.sizes_um is None else len(self.sizes_um) + 1

    def stream(self, stream_id: str, *, path: str = "stream") -> SurveyStream:
        """The stream called ``stream_id``.

        Raises:
            ValueError: If there is no such stream (the message lists them).
        """
        for s in self.streams:
            if s.id == stream_id:
                return s
        raise ValueError(
            f"{path} {stream_id!r} is not a stream of the survey; "
            f"streams: {[s.id for s in self.streams]}"
        )

    def node(self, node_id: str) -> SurveyNode:
        """The node called ``node_id``.

        Raises:
            ValueError: If there is no such node (the message lists them).
        """
        for n in self.nodes:
            if n.id == node_id:
                return n
        raise ValueError(
            f"node {node_id!r} is not a node of the survey; nodes: {[n.id for n in self.nodes]}"
        )

    def density(self, stream_id: str) -> float:
        """Solids density of a stream (its override or the survey default)."""
        own = self.stream(stream_id).solids_density_tm3
        return self.solids_density_tm3 if own is None else own

    def node_elements(self, node: SurveyNode) -> tuple[str, ...]:
        """Elements conserved at ``node``, in declaration order."""
        if node.conserve.elements == "all":
            return tuple(self.elements)
        return tuple(e for e in self.elements if e in node.conserve.elements)

    def measured_values(self) -> Iterator[MeasuredValue]:
        """Every measured value with its resolved sd, in survey order.

        Raises:
            ValueError: If a measurement has no sd and the error model has no entry for
                it, or the error model gives sd 0.
        """
        for i, s in enumerate(self.streams):
            for quantity, index, element, m in s.measured():
                key = measurement_key(s.id, quantity, index, element)
                if m.fixed:
                    sd, source = 0.0, "fixed"
                elif m.sd is not None:
                    sd, source = m.sd, "given"
                else:
                    model = self.error_model.get(quantity, element)
                    em_key = quantity if element is None else f"assays.{element}"
                    path = f"streams[{i}]." + key.split(".", 1)[1]
                    if model is None:
                        raise ValueError(
                            f"{path} has no sd and error_model has no entry {em_key!r}; give "
                            f"an sd (or rel_sd, or fixed) or add error_model.{em_key}"
                        )
                    sd, source = model.sd(m.value), "error_model"
                    if sd <= 0:
                        raise ValueError(
                            f"{path}: error_model.{em_key} gives sd 0 for the value "
                            f"{m.value:g}; add an abs floor to error_model.{em_key}"
                        )
                yield MeasuredValue(
                    key=key,
                    stream=s.id,
                    quantity=quantity,
                    index=index,
                    element=element,
                    value=m.value,
                    sd=sd,
                    fixed=m.fixed,
                    sd_source=source,
                )

    # ------------------------------------------------------------------ JSON
    def __eq__(self, other: object) -> bool:
        if not isinstance(other, Survey):
            return NotImplemented
        return self.to_dict() == other.to_dict()

    __hash__ = None  # type: ignore[assignment]

    def to_dict(self) -> dict[str, Any]:
        """JSON-ready representation (``schema_version`` 1, % retained basis)."""
        out: dict[str, Any] = {
            "schema_version": SCHEMA_VERSION,
            "name": self.name,
            "solids_density_tm3": self.solids_density_tm3,
        }
        if self.sizes_um is not None:
            out["sizes_um"] = list(self.sizes_um)
            out["psd_basis"] = "retained"
        if self.elements:
            out["elements"] = dict(self.elements)
        if self.basis is not None:
            out["basis"] = self.basis.to_dict()
        error_model = self.error_model.to_dict()
        if error_model:
            out["error_model"] = error_model
        out["streams"] = [s.to_dict() for s in self.streams]
        out["nodes"] = [n.to_dict() for n in self.nodes]
        return out

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> Survey:
        """Build a survey from its JSON form (see the module docstring).

        ``psd_basis = "passing"`` takes ``passing_pct`` (one bare number per sieve,
        cumulative % passing; the whole list or nothing) and turns it into % retained.

        Raises:
            ValueError: If the data are invalid; the message starts with the field path.
        """
        required = {"schema_version", "name", "solids_density_tm3", "streams", "nodes"}
        optional = {"sizes_um", "psd_basis", "elements", "basis", "error_model"}
        check_keys(data, required=required, optional=optional, name="survey")
        if data["schema_version"] != SCHEMA_VERSION:
            raise ValueError(
                f"schema_version must be {SCHEMA_VERSION}, got {data['schema_version']!r}"
            )
        basis_kind = data.get("psd_basis", "retained")
        if basis_kind not in ("retained", "passing"):
            raise ValueError(f"psd_basis must be 'retained' or 'passing', got {basis_kind!r}")
        sizes = data.get("sizes_um")
        if sizes is not None and (isinstance(sizes, str) or not isinstance(sizes, Sequence)):
            raise ValueError("sizes_um must be a list of sieve apertures (µm)")
        raw_streams = data["streams"]
        if isinstance(raw_streams, (str, Mapping)) or not isinstance(raw_streams, Sequence):
            raise ValueError("streams must be a list")
        raw_nodes = data["nodes"]
        if isinstance(raw_nodes, (str, Mapping)) or not isinstance(raw_nodes, Sequence):
            raise ValueError("nodes must be a list")
        basis = data.get("basis")
        if basis is not None:
            check_keys(basis, required={"stream", "solids_tph"}, optional=set(), name="basis")
            basis = Basis(stream=basis["stream"], solids_tph=basis["solids_tph"])
        elements = data.get("elements", {})
        if not isinstance(elements, Mapping):
            raise ValueError("elements must be a mapping of element names to units")
        streams = tuple(
            _stream_from_dict(raw, f"streams[{i}]", basis_kind, sizes)
            for i, raw in enumerate(raw_streams)
        )
        nodes = tuple(_node_from_dict(raw, f"nodes[{i}]") for i, raw in enumerate(raw_nodes))
        error_model = SurveyErrorModel.from_dict(data.get("error_model") or {})
        try:
            return cls(
                name=data["name"],
                solids_density_tm3=data["solids_density_tm3"],
                sizes_um=None if sizes is None else tuple(sizes),
                elements=elements,
                basis=basis,
                error_model=error_model,
                streams=streams,
                nodes=nodes,
            )
        except TypeError as error:  # pragma: no cover - defensive
            raise ValueError(f"survey: {error}") from None

    # ------------------------------------------------------------------ synthetic
    @classmethod
    def from_streams(
        cls,
        *,
        streams: Mapping[str, Stream],
        nodes: Sequence[SurveyNode],
        error_model: SurveyErrorModel,
        measure: Sequence[str] = QUANTITIES,
        fixed: Sequence[str] = (),
        basis: Basis | None = None,
        name: str = "synthetic",
    ) -> Survey:
        """A noise-free survey measured on simulated streams (no random numbers).

        Each stream gives its total solids, water, % solids, ``100*retained_frac`` and
        global assays (``stream.assay(e)``), for the quantities listed in ``measure``. A
        stream without solids becomes a ``"water"`` stream. Measurement keys listed in
        ``fixed`` (e.g. ``"feed.solids_tph"``) are exact. Every other measurement takes
        its sd from ``error_model``, so it must cover them. Adding noise is the caller's
        job.

        Raises:
            ValueError: If the streams do not share a size series or assay units, or the
                resulting survey is invalid.
        """
        if not streams:
            raise ValueError("streams must be a non-empty mapping of ids to Stream")
        unknown = set(measure) - set(QUANTITIES)
        if unknown:
            raise ValueError(f"measure has unknown quantities {sorted(unknown)}")
        items = list(streams.items())
        series = items[0][1].size_series
        density = next(
            (s.solids_density_tm3 for _, s in items if s.total_solids_tph > 0),
            items[0][1].solids_density_tm3,
        )
        elements: dict[str, str] = {}
        for sid, s in items:
            if s.size_series != series:
                raise ValueError(f"streams[{sid!r}] has a different size_series")
            for element, assay in s.assays.items():
                if elements.setdefault(element, assay.unit) != assay.unit:
                    raise ValueError(f"streams[{sid!r}].assays.{element} has another unit")
        fixed_keys = set(fixed)

        def m(key: str, value: float) -> Measurement:
            return Measurement(value=value, fixed=key in fixed_keys)

        built = []
        for sid, s in items:
            water = s.total_solids_tph <= 0
            kwargs: dict[str, Any] = {"id": sid, "kind": "water" if water else "slurry"}
            if s.solids_density_tm3 != density and not water:
                kwargs["solids_density_tm3"] = s.solids_density_tm3
            if "water_m3h" in measure:
                kwargs["water_m3h"] = m(f"{sid}.water_m3h", s.water_m3h)
            if not water:
                if "solids_tph" in measure:
                    kwargs["solids_tph"] = m(f"{sid}.solids_tph", s.total_solids_tph)
                if "solids_pct" in measure:
                    kwargs["solids_pct"] = m(f"{sid}.solids_pct", s.solids_pct)
                if "retained_pct" in measure:
                    kwargs["retained_pct"] = tuple(
                        m(f"{sid}.retained_pct[{k}]", 100.0 * float(f))
                        for k, f in enumerate(s.retained_frac)
                    )
                if "assays" in measure:
                    kwargs["assays"] = {e: m(f"{sid}.assays.{e}", s.assay(e)) for e in s.assays}
            built.append(SurveyStream(**kwargs))
        return cls(
            name=name,
            solids_density_tm3=density,
            sizes_um=series.sizes_um if "retained_pct" in measure else None,
            elements=elements if "assays" in measure else {},
            basis=basis,
            error_model=error_model,
            streams=tuple(built),
            nodes=tuple(nodes),
        )


def _stream_from_dict(raw: Any, path: str, psd_basis: str, sizes: Any) -> SurveyStream:
    names = {"id", "name", "kind", "solids_density_tm3", "solids_tph", "water_m3h"}
    names |= {"solids_pct", "retained_pct", "passing_pct", "assays"}
    check_keys(raw, required={"id"}, optional=names, name=path)
    kwargs: dict[str, Any] = {"id": _path_id(raw["id"], f"{path}.id")}
    if "name" in raw:
        if not isinstance(raw["name"], str):
            raise ValueError(f"{path}.name must be a string")
        kwargs["name"] = raw["name"]
    if "kind" in raw:
        kwargs["kind"] = raw["kind"]
    if raw.get("solids_density_tm3") is not None:
        kwargs["solids_density_tm3"] = positive(
            raw["solids_density_tm3"], f"{path}.solids_density_tm3"
        )
    for name in ("solids_tph", "water_m3h", "solids_pct"):
        kwargs[name] = Measurement.parse(raw.get(name), f"{path}.{name}")
    if psd_basis == "retained" and raw.get("passing_pct") is not None:
        raise ValueError(f"{path}.passing_pct needs psd_basis 'passing'")
    if psd_basis == "passing" and raw.get("retained_pct") is not None:
        raise ValueError(f"{path}.retained_pct needs psd_basis 'retained'")
    if raw.get("retained_pct") is not None:
        values = raw["retained_pct"]
        if isinstance(values, (str, Mapping)) or not isinstance(values, Sequence):
            raise ValueError(f"{path}.retained_pct must be a list")
        kwargs["retained_pct"] = tuple(
            Measurement.parse(v, f"{path}.retained_pct[{k}]") for k, v in enumerate(values)
        )
    if raw.get("passing_pct") is not None:
        kwargs["retained_pct"] = _retained_from_passing(raw["passing_pct"], f"{path}.passing_pct")
    assays = raw.get("assays") or {}
    if not isinstance(assays, Mapping):
        raise ValueError(f"{path}.assays must be a mapping of elements to measurements")
    parsed = {str(e): Measurement.parse(v, f"{path}.assays.{e}") for e, v in assays.items()}
    kwargs["assays"] = {e: v for e, v in parsed.items() if v is not None}
    try:
        return SurveyStream(**kwargs)
    except ValueError as error:
        raise ValueError(f"{path}.{error}") from None


def _retained_from_passing(values: Any, path: str) -> tuple[Measurement, ...]:
    if isinstance(values, (str, Mapping)) or not isinstance(values, Sequence):
        raise ValueError(f"{path} must be a list of numbers")
    passing = [finite_float(v, f"{path}[{k}]") for k, v in enumerate(values)]
    for k, p in enumerate(passing):
        if not 0 <= p <= 100:
            raise ValueError(f"{path}[{k}] must be in [0, 100], got {p!r}")
        if k and p > passing[k - 1]:
            raise ValueError(f"{path}[{k}] must not exceed the previous sieve (cumulative)")
    bounds = [100.0, *passing, 0.0]
    return tuple(
        Measurement(value=max(bounds[k] - bounds[k + 1], 0.0)) for k in range(len(bounds) - 1)
    )


def _node_from_dict(raw: Any, path: str) -> SurveyNode:
    check_keys(raw, required={"id", "inputs", "outputs"}, optional={"conserve"}, name=path)
    conserve = raw.get("conserve") or {}
    check_keys(
        conserve,
        required=set(),
        optional={"solids", "water", "sizes", "elements"},
        name=f"{path}.conserve",
    )
    elements = conserve.get("elements", "all")
    if elements is None:
        elements = ()
    try:
        cons = Conservation(
            solids=conserve.get("solids", True),
            water=conserve.get("water", True),
            sizes=conserve.get("sizes", True),
            elements=elements,
        )
    except ValueError as error:
        raise ValueError(f"{path}.conserve.{error}") from None
    for name in ("inputs", "outputs"):
        ids = raw[name]
        if isinstance(ids, str) or not isinstance(ids, Sequence) or not ids:
            raise ValueError(f"{path}.{name} must be a non-empty list of stream ids")
    try:
        return SurveyNode(
            id=_path_id(raw["id"], f"{path}.id"),
            inputs=tuple(raw["inputs"]),
            outputs=tuple(raw["outputs"]),
            conserve=cons,
        )
    except ValueError as error:  # pragma: no cover - checked above
        raise ValueError(f"{path}.{error}") from None
