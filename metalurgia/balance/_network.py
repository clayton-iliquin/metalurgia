"""Variables and constraints of a survey balance (private; decision 015, section 2).

Every quantity of the balance is one entry of a vector ``z``:

- per stream, in survey order: solids ``S`` (t/h), water ``W`` (m³/h), % solids ``P``
  (only if measured), % retained ``r_k`` per size class, global assay ``a_e`` per
  element;
- each entry is *measured* (adjusted, with ``y`` and ``σ``), *unmeasured* (estimated)
  or *fixed* (a constant: a fixed measurement, the basis, or a bound of the active set).

Every constraint is a sum of bilinear terms ``Σ c * z_i * z_j + Σ c * z_i + c₀``:

========================= ==================================== ===========================
Family                    Equation                             When
========================= ==================================== ===========================
``solids@<node>``         ``Σ_in S − Σ_out S``                 conserves solids, not sizes
``water@<node>``          ``Σ_in W − Σ_out W``                 conserves water
``size@<node>[k]``        ``Σ_in S r_k − Σ_out S r_k``         conserves sizes
``<element>@<node>``      ``Σ_in S a − Σ_out S a``             conserves the element
``closure@<stream>``      ``Σ_k r_k − 100``                    stream has ``r``
``solids_pct@<stream>``   ``P (S + W) − 100 S``                % solids measured
========================= ==================================== ===========================

Water streams have ``S = 0`` and no composition. With sizes and closure conserved the
solids balance is implied, so it is not written (it would only add a dependent row).
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np
from numpy.typing import NDArray

from metalurgia.balance.survey import MeasuredValue, Survey, measurement_key
from metalurgia.core.stream import ASSAY_UNITS

FloatArray = NDArray[np.float64]
IntArray = NDArray[np.int64]

#: Kinds of variable: flows enter the balances linearly, compositions multiply them.
FLOW_QUANTITIES = ("solids_tph", "water_m3h")


@dataclass(frozen=True)
class Variable:
    """One quantity of the balance."""

    key: str
    stream: str
    quantity: str
    index: int | None
    element: str | None
    lower: float
    upper: float

    @property
    def is_flow(self) -> bool:
        return self.quantity in FLOW_QUANTITIES

    @property
    def family(self) -> str:
        """Variables compared with each other for scaling (same quantity and element)."""
        return self.quantity if self.element is None else f"{self.quantity}.{self.element}"


@dataclass(frozen=True)
class Constraint:
    """``Σ c * z_i * z_j`` (bilinear) ``+ Σ c * z_i`` (linear) ``+ constant``."""

    name: str
    bilinear: tuple[tuple[float, int, int], ...]
    linear: tuple[tuple[float, int], ...]
    constant: float = 0.0


class Network:
    """Variables, constraints and their evaluation for one survey."""

    def __init__(self, survey: Survey) -> None:
        self.survey = survey
        self.variables: list[Variable] = []
        self.index: dict[str, int] = {}
        self._build_variables()
        self.n = len(self.variables)
        self.constraints: list[Constraint] = []
        self._build_constraints()
        self._compile()
        # Measurements and constants.
        self.measured: dict[int, MeasuredValue] = {}
        self.fixed_value: dict[int, float] = {}
        for m in survey.measured_values():
            i = self.index[m.key]
            if m.fixed:
                self.fixed_value[i] = m.value
            else:
                self.measured[i] = m
        if survey.basis is not None:
            self.fixed_value[self.index[f"{survey.basis.stream}.solids_tph"]] = (
                survey.basis.solids_tph
            )

    # ------------------------------------------------------------------ building
    def _add(self, stream: str, quantity: str, index: int | None, element: str | None) -> None:
        key = measurement_key(stream, quantity, index, element)
        upper = np.inf
        if quantity in ("solids_pct", "retained_pct"):
            upper = 100.0
        elif quantity == "assays":
            upper = 1.0 / ASSAY_UNITS[self.survey.elements[element or ""]]
        self.index[key] = len(self.variables)
        self.variables.append(
            Variable(
                key=key,
                stream=stream,
                quantity=quantity,
                index=index,
                element=element,
                lower=0.0,
                upper=upper,
            )
        )

    def _build_variables(self) -> None:
        survey = self.survey
        has_water = any(
            s.kind == "water" or s.water_m3h is not None or s.solids_pct is not None
            for s in survey.streams
        )
        size_streams: set[str] = set()
        element_streams: dict[str, set[str]] = {e: set() for e in survey.elements}
        measured_elements = {
            s.id: set(s.assays) for s in survey.streams
        }  # elements measured per stream
        for node in survey.nodes:
            members = [*node.inputs, *node.outputs]
            if node.conserve.sizes and survey.n_classes:
                size_streams.update(members)
            for element in survey.node_elements(node):
                if any(element in measured_elements[sid] for sid in members):
                    element_streams[element].update(members)
        self.has_water = has_water
        for s in survey.streams:
            slurry = s.kind == "slurry"
            if slurry:
                self._add(s.id, "solids_tph", None, None)
            if has_water:
                self._add(s.id, "water_m3h", None, None)
            if not slurry:
                continue
            if s.solids_pct is not None:
                self._add(s.id, "solids_pct", None, None)
            if survey.n_classes and (s.retained_pct is not None or s.id in size_streams):
                for k in range(survey.n_classes):
                    self._add(s.id, "retained_pct", k, None)
            for element in survey.elements:
                if element in s.assays or s.id in element_streams[element]:
                    self._add(s.id, "assays", None, element)

    def var(
        self, stream: str, quantity: str, index: int | None = None, element: str | None = None
    ) -> int | None:
        """Index of a variable, or ``None`` if it does not exist."""
        return self.index.get(measurement_key(stream, quantity, index, element))

    def _build_constraints(self) -> None:
        survey = self.survey
        slurry = {s.id for s in survey.streams if s.kind == "slurry"}
        n = survey.n_classes
        for node in survey.nodes:
            sides = [(1.0, sid) for sid in node.inputs] + [(-1.0, sid) for sid in node.outputs]
            solid_sides = [(c, sid) for c, sid in sides if sid in slurry]
            sizes = node.conserve.sizes and n > 0
            if node.conserve.solids and not sizes and solid_sides:
                self.constraints.append(
                    Constraint(
                        name=f"solids@{node.id}",
                        bilinear=(),
                        linear=tuple((c, self._v(sid, "solids_tph")) for c, sid in solid_sides),
                    )
                )
            if node.conserve.water and self.has_water:
                self.constraints.append(
                    Constraint(
                        name=f"water@{node.id}",
                        bilinear=(),
                        linear=tuple((c, self._v(sid, "water_m3h")) for c, sid in sides),
                    )
                )
            if sizes and solid_sides:
                for k in range(n):
                    self.constraints.append(
                        Constraint(
                            name=f"size@{node.id}[{k}]",
                            bilinear=tuple(
                                (c, self._v(sid, "solids_tph"), self._v(sid, "retained_pct", k))
                                for c, sid in solid_sides
                            ),
                            linear=(),
                        )
                    )
            for element in survey.node_elements(node):
                ids = [self.var(sid, "assays", None, element) for _, sid in solid_sides]
                if not solid_sides or any(i is None for i in ids):
                    continue
                self.constraints.append(
                    Constraint(
                        name=f"{element}@{node.id}",
                        bilinear=tuple(
                            (c, self._v(sid, "solids_tph"), self._v(sid, "assays", None, element))
                            for c, sid in solid_sides
                        ),
                        linear=(),
                    )
                )
        for s in survey.streams:
            if self.var(s.id, "retained_pct", 0) is not None:
                self.constraints.append(
                    Constraint(
                        name=f"closure@{s.id}",
                        bilinear=(),
                        linear=tuple((1.0, self._v(s.id, "retained_pct", k)) for k in range(n)),
                        constant=-100.0,
                    )
                )
            p = self.var(s.id, "solids_pct")
            if p is not None:
                sv, wv = self._v(s.id, "solids_tph"), self._v(s.id, "water_m3h")
                self.constraints.append(
                    Constraint(
                        name=f"solids_pct@{s.id}",
                        bilinear=((1.0, p, sv), (1.0, p, wv)),
                        linear=((-100.0, sv),),
                    )
                )

    def _v(
        self, stream: str, quantity: str, index: int | None = None, element: str | None = None
    ) -> int:
        i = self.var(stream, quantity, index, element)
        assert i is not None, (stream, quantity, index, element)
        return i

    def _compile(self) -> None:
        rows_b, ci, cj, cb = [], [], [], []
        rows_l, li, cl = [], [], []
        const = np.zeros(len(self.constraints))
        for r, con in enumerate(self.constraints):
            for c, i, j in con.bilinear:
                rows_b.append(r)
                ci.append(i)
                cj.append(j)
                cb.append(c)
            for c, i in con.linear:
                rows_l.append(r)
                li.append(i)
                cl.append(c)
            const[r] = con.constant
        self._rb = np.array(rows_b, dtype=np.int64)
        self._bi = np.array(ci, dtype=np.int64)
        self._bj = np.array(cj, dtype=np.int64)
        self._bc = np.array(cb, dtype=float)
        self._rl = np.array(rows_l, dtype=np.int64)
        self._li = np.array(li, dtype=np.int64)
        self._lc = np.array(cl, dtype=float)
        self._const = const

    @property
    def m(self) -> int:
        """Number of constraints."""
        return len(self.constraints)

    # ------------------------------------------------------------------ evaluation
    def evaluate(self, z: FloatArray) -> tuple[FloatArray, FloatArray, FloatArray]:
        """Residuals ``f``, Jacobian ``J`` (m × n) and the magnitude of each constraint.

        The magnitude is ``Σ |term| + |constant|``: ``|f| / magnitude`` is the relative
        misclosure of the constraint.
        """
        m = self.m
        f = self._const.copy()
        mag = np.abs(self._const).copy()
        jac = np.zeros((m, self.n))
        if self._rb.size:
            terms = self._bc * z[self._bi] * z[self._bj]
            np.add.at(f, self._rb, terms)
            np.add.at(mag, self._rb, np.abs(terms))
            np.add.at(jac, (self._rb, self._bi), self._bc * z[self._bj])
            np.add.at(jac, (self._rb, self._bj), self._bc * z[self._bi])
        if self._rl.size:
            terms = self._lc * z[self._li]
            np.add.at(f, self._rl, terms)
            np.add.at(mag, self._rl, np.abs(terms))
            np.add.at(jac, (self._rl, self._li), self._lc)
        return f, jac, mag

    def families(self) -> dict[str, list[int]]:
        """Variable indices grouped by family (same quantity and element)."""
        out: dict[str, list[int]] = {}
        for i, v in enumerate(self.variables):
            out.setdefault(v.family, []).append(i)
        return out

    def flows(self) -> list[int]:
        return [i for i, v in enumerate(self.variables) if v.is_flow]

    def compositions(self) -> list[int]:
        return [i for i, v in enumerate(self.variables) if not v.is_flow]

    def constraint_names(self) -> Sequence[str]:
        return [c.name for c in self.constraints]
