"""Survey reconciliation: :func:`reconcile`, :func:`analyze_survey`, :func:`circulating_load`.

Weighted least squares with the balance constraints of every node (decision 015,
model card ``docs/models/balance.reconcile.wls.md``): minimise ``Σ ((x − y)/σ)²`` over
the measured values ``y`` with standard deviations ``σ``, subject to the solids, water,
size and element balances, the closure of each size distribution and the % solids
relation. Unmeasured quantities are estimated where the data determine them.

The single-node form with Lagrange multipliers and unit or relative weights is in
WILLS2016 §3.6.4 (Ex. 3.12) and NAPIER2014 §13.2.3 (Eqs 13.14–13.17, Ex. 13.1–13.2);
the first-order propagation of errors in NAPIER2014 §3.7–3.9 and WILLS2016 Eq. 3.33.
The general matrix method follows NARASIMHAN2000: closed form Eqs 3-4 and 3-8,
projection of the unmeasured variables Eqs 3-11 to 3-29, observability and redundancy
Eqs 3-30 and 3-31, successive linearization Eq. 5-16, global test Eqs 7-2 to 7-4,
measurement test Eqs 7-11 to 7-14 with the Šidák correction of Eq. 7-7 over the number
of measurement tests (p. 184); also CROWE1983 (Eqs 7-37) and CROWE1986 (Eqs 8-56).

No warning is emitted: data that do not close the balance, suspect measurements,
undetermined quantities and estimates held at a bound are reported in
``result.validity`` (kinds ``"inconsistent"``, ``"gross_error"``, ``"unobservable"`` and
``"clipped"``).
"""

from __future__ import annotations

import math
from collections.abc import Mapping
from dataclasses import dataclass, field

import numpy as np
from scipy.stats import chi2, norm

from metalurgia.balance._network import Network
from metalurgia.balance._wls import RANK_TOLERANCE, Solution, Solver
from metalurgia.balance.result import (
    RECONCILE_INFO,
    Covariance,
    Estimate,
    GlobalTest,
    MeasurementAdjustment,
    NodeBalance,
    ReconciliationResult,
    SolverInfo,
    StreamBalance,
    SurveyAnalysis,
    Value,
)
from metalurgia.balance.survey import Survey
from metalurgia.core._validation import finite_float
from metalurgia.units.base import ValidityIssue, ValidityReport

__all__ = ["analyze_survey", "circulating_load", "reconcile"]

#: Row norm of the redundancy basis below which a measurement is not redundant.
REDUNDANCY_TOLERANCE = 1e-8
#: A ratio (split, recovery, size partition) whose denominator is below this fraction of
#: its scale (the node's feed solids, metal or class total) is undefined (null).
RATIO_TOLERANCE = 1e-9
#: An estimate or a derived split or recovery whose sd exceeds this multiple of its value
#: (or is not finite) is reported as ``"poorly_determined"``.
POORLY_DETERMINED_RATIO = 1.0
_SOURCE = "NARASIMHAN2000"


def _alpha(alpha: float) -> float:
    a = finite_float(alpha, "alpha")
    if not 0 < a < 1:
        raise ValueError(f"alpha must be in (0, 1), got {alpha!r}")
    return a


def reconcile(
    survey: Survey, *, alpha: float = 0.05, max_iterations: int = 100, bounds: bool = True
) -> ReconciliationResult:
    """Reconcile a survey by weighted least squares with the balance constraints.

    Args:
        survey: The survey (every measurement with its sd or an error model).
        alpha: Significance level of the global chi-square test and of the measurement
            test (Šidák-corrected), in (0, 1).
        max_iterations: Successive linearizations allowed before giving up.
        bounds: Keep every estimate in its physical domain (``S, W >= 0``,
            ``0 <= P, r <= 100``, ``0 <= assay <= unit maximum``) by an active set: a
            variable that leaves it is held at the bound and reported as ``"clipped"``.
            ``False`` returns the unbounded weighted least-squares solution, as the
            published examples print it (e.g. a negative unmeasured assay).

    Returns:
        A :class:`ReconciliationResult`, fully JSON-serializable.

    Raises:
        ValueError: If ``survey`` is not a :class:`Survey` or ``alpha`` is not in (0, 1).
        ConvergenceError: If the successive linearization does not converge.

    References:
        WILLS2016 §3.6.4, Ex. 3.12; NAPIER2014 §3.7–3.9, §13.2.3; NARASIMHAN2000
        Eqs 3-4, 3-8, 3-11 to 3-31, 5-16, 7-2 to 7-14; CROWE1983 Eqs 7-37;
        CROWE1986 Eqs 8-56.

    Examples:
        >>> from metalurgia.balance import Survey
        >>> survey = Survey.from_dict({"schema_version": 1, "name": "meters",
        ...     "solids_density_tm3": 2.7,
        ...     "streams": [{"id": "f1", "solids_tph": {"value": 10, "sd": 1}},
        ...                 {"id": "f2", "solids_tph": {"value": 20, "sd": 1}},
        ...                 {"id": "q", "solids_tph": {"value": 33, "sd": 1}}],
        ...     "nodes": [{"id": "join", "inputs": ["f1", "f2"], "outputs": ["q"]}]})
        >>> result = reconcile(survey)
        >>> [round(result.values[k], 6) for k in ("f1.solids_tph", "f2.solids_tph", "q.solids_tph")]
        [11.0, 21.0, 32.0]
        >>> result.dof, round(result.objective, 6), result.global_test.passed
        (1, 3.0, True)
    """
    if not isinstance(survey, Survey):
        raise ValueError(f"survey must be a Survey, got {type(survey).__name__}")
    a = _alpha(alpha)
    if isinstance(max_iterations, bool) or not isinstance(max_iterations, int):
        raise ValueError(f"max_iterations must be an integer, got {max_iterations!r}")
    if max_iterations < 1:
        raise ValueError(f"max_iterations must be >= 1, got {max_iterations!r}")
    if not isinstance(bounds, bool):
        raise ValueError(f"bounds must be True or False, got {bounds!r}")
    net = Network(survey)
    solver = Solver(net, max_iterations=max_iterations, bounds=bounds)
    solution = solver.solve()
    return _build_result(survey, net, solver, solution, a)


def analyze_survey(survey: Survey) -> SurveyAnalysis:
    """What a survey can determine: degrees of freedom, redundancy and observability.

    Runs the deterministic initialization and one linearization, without adjusting
    anything: useful to design a survey ("what can I estimate before I sample?"). For
    bilinear balances the result is local (at the starting point).

    References:
        WILLS2016 §3.6.8, Ex. 3.14; NARASIMHAN2000 Eqs 3-30, 3-31 (pp. 70–71).

    Examples:
        >>> from metalurgia.balance import Survey
        >>> survey = Survey.from_dict({"schema_version": 1, "name": "x",
        ...     "solids_density_tm3": 2.7,
        ...     "streams": [{"id": "f", "solids_tph": {"value": 10, "sd": 1}},
        ...                 {"id": "a"}, {"id": "b"}],
        ...     "nodes": [{"id": "n", "inputs": ["f"], "outputs": ["a", "b"]}]})
        >>> analysis = analyze_survey(survey)
        >>> analysis.dof, analysis.unobservable
        (0, ('a.solids_tph', 'b.solids_tph'))
    """
    if not isinstance(survey, Survey):
        raise ValueError(f"survey must be a Survey, got {type(survey).__name__}")
    net = Network(survey)
    solver = Solver(net)
    fixed = dict(net.fixed_value)
    z = solver.initialize(fixed)
    lin, _ = solver.linearize(z, fixed)
    keys = [v.key for v in net.variables]
    redundant: list[str] = []
    non_redundant: list[str] = []
    for k, i in enumerate(lin.mi):
        norm_k = float(np.linalg.norm(lin.v_nu[k])) if lin.dof else 0.0
        (redundant if norm_k > REDUNDANCY_TOLERANCE else non_redundant).append(keys[i])
    observable = [keys[i] for i, ok in zip(lin.ui, lin.observable) if ok]
    unobservable = [keys[i] for i, ok in zip(lin.ui, lin.observable) if not ok]
    families: dict[str, int] = {}
    for name in net.constraint_names():
        family = name.split("@", 1)[0]
        families[family] = families.get(family, 0) + 1
    return SurveyAnalysis(
        dof=lin.dof,
        constraints=families,
        redundant=tuple(redundant),
        non_redundant=tuple(non_redundant),
        observable=tuple(observable),
        unobservable=tuple(unobservable),
        rank_tolerance=RANK_TOLERANCE,
    )


# ------------------------------------------------------------------ derived quantities
@dataclass
class _Q:
    """A quantity linear in the variables to first order: value and gradient."""

    value: float
    grad: dict[int, float] = field(default_factory=dict)
    known: bool = True

    def __add__(self, other: _Q) -> _Q:
        grad = dict(self.grad)
        for k, v in other.grad.items():
            grad[k] = grad.get(k, 0.0) + v
        return _Q(self.value + other.value, grad, self.known and other.known)

    def scale(self, c: float) -> _Q:
        return _Q(c * self.value, {k: c * v for k, v in self.grad.items()}, self.known)

    def __sub__(self, other: _Q) -> _Q:
        return self + other.scale(-1.0)

    def __mul__(self, other: _Q) -> _Q:
        grad = {k: v * other.value for k, v in self.grad.items()}
        for k, v in other.grad.items():
            grad[k] = grad.get(k, 0.0) + v * self.value
        return _Q(self.value * other.value, grad, self.known and other.known)

    def ratio(self, other: _Q, scale: float) -> _Q:
        """``self / other``, undefined when ``|other|`` is negligible against ``scale``."""
        if abs(other.value) <= RATIO_TOLERANCE * abs(scale):
            return _Q(math.nan, {}, False)
        return self / other

    def __truediv__(self, other: _Q) -> _Q:
        if other.value == 0:
            return _Q(math.nan, {}, False)
        inv = 1.0 / other.value
        grad = {k: v * inv for k, v in self.grad.items()}
        for k, v in other.grad.items():
            grad[k] = grad.get(k, 0.0) - v * self.value * inv * inv
        return _Q(self.value * inv, grad, self.known and other.known)


class _Derived:
    """Values and first-order sd of quantities derived from the solution."""

    def __init__(self, net: Network, z: np.ndarray, cov: np.ndarray, unknown: set[int]):
        self.net = net
        self.z = z
        self.cov = cov
        self.unknown = unknown

    def var(
        self, stream: str, quantity: str, index: int | None = None, element: str | None = None
    ) -> _Q | None:
        i = self.net.var(stream, quantity, index, element)
        if i is None:
            return None
        return _Q(float(self.z[i]), {i: 1.0}, i not in self.unknown)

    @staticmethod
    def const(c: float) -> _Q:
        return _Q(c)

    def solids(self, stream: str) -> _Q:
        q = self.var(stream, "solids_tph")
        return self.const(0.0) if q is None else q

    def value(self, q: _Q | None) -> Value | None:
        if q is None:
            return None
        if not q.known or not math.isfinite(q.value):
            return Value(value=None, sd=None)
        idx = list(q.grad)
        g = np.array([q.grad[i] for i in idx])
        var = float(g @ self.cov[np.ix_(idx, idx)] @ g) if idx else 0.0
        sd = math.sqrt(max(var, 0.0))
        return Value(value=q.value, sd=sd if math.isfinite(sd) else None)


def _stream_balances(survey: Survey, net: Network, d: _Derived) -> dict[str, StreamBalance]:
    out = {}
    for s in survey.streams:
        solids = d.solids(s.id)
        water = d.var(s.id, "water_m3h")
        pct = d.var(s.id, "solids_pct")
        if pct is None and water is not None and s.kind == "slurry":
            pulp = solids + water
            pct = (solids.scale(100.0) / pulp) if pulp.value != 0 else None
        pulp_q = None if water is None else solids + water
        retained = None
        if net.var(s.id, "retained_pct", 0) is not None:
            retained = tuple(
                d.value(d.var(s.id, "retained_pct", k)) for k in range(survey.n_classes)
            )
        assays = {
            e: d.value(d.var(s.id, "assays", None, e))
            for e in survey.elements
            if net.var(s.id, "assays", None, e) is not None
        }
        own = [i for i, v in enumerate(net.variables) if v.stream == s.id]
        out[s.id] = StreamBalance(
            solids_tph=d.value(solids),  # type: ignore[arg-type]
            water_m3h=d.value(water),
            solids_pct=d.value(pct),
            pulp_tph=d.value(pulp_q),
            retained_pct=retained,  # type: ignore[arg-type]
            assays=assays,  # type: ignore[arg-type]
            complete=not any(i in d.unknown for i in own),
        )
    return out


def _node_balances(survey: Survey, net: Network, d: _Derived) -> dict[str, NodeBalance]:
    out = {}
    slurry = {s.id for s in survey.streams if s.kind == "slurry"}
    for node in survey.nodes:
        feed_solids = d.const(0.0)
        for sid in node.inputs:
            feed_solids = feed_solids + d.solids(sid)
        scale = max(abs(feed_solids.value), *(abs(d.solids(o).value) for o in node.outputs))
        solids_split = {
            o: d.value(d.solids(o).ratio(feed_solids, scale)) for o in node.outputs if o in slurry
        }
        water_split = {}
        if net.has_water:
            feed_water = d.const(0.0)
            for sid in node.inputs:
                feed_water = feed_water + d.var(sid, "water_m3h")  # type: ignore[operator]
            water_split = {
                o: d.value(d.var(o, "water_m3h") / feed_water)  # type: ignore[operator]
                for o in node.outputs
            }
        recovery: dict[str, dict[str, Value]] = {}
        members = [sid for sid in (*node.inputs, *node.outputs) if sid in slurry]
        for element in survey.elements:
            if any(net.var(sid, "assays", None, element) is None for sid in members):
                continue
            feed_metal = d.const(0.0)
            metal_scale = 0.0
            for sid in members:
                metal = d.solids(sid) * d.var(sid, "assays", None, element)  # type: ignore[operator]
                metal_scale = max(metal_scale, abs(metal.value))
                if sid in node.inputs:
                    feed_metal = feed_metal + metal
            recovery[element] = {
                o: d.value(  # type: ignore[misc]
                    (d.solids(o) * d.var(o, "assays", None, element)).ratio(  # type: ignore[operator]
                        feed_metal, metal_scale
                    )
                )
                for o in node.outputs
                if o in slurry
            }
        partition = None
        if survey.n_classes and all(net.var(sid, "retained_pct", 0) is not None for sid in members):
            partition = {}
            for o in node.outputs:
                if o not in slurry:
                    continue
                values = []
                for k in range(survey.n_classes):
                    feed_k = d.const(0.0)
                    for sid in node.inputs:
                        if sid in slurry:
                            feed_k = feed_k + d.solids(sid) * d.var(sid, "retained_pct", k)  # type: ignore[operator]
                    # A class with (almost) no feed solids has no partition.
                    part = (d.solids(o) * d.var(o, "retained_pct", k)).ratio(  # type: ignore[operator]
                        feed_k, 100.0 * feed_solids.value
                    )
                    values.append(d.value(part))
                partition[o] = tuple(values)
        out[node.id] = NodeBalance(
            solids_split_frac=solids_split,  # type: ignore[arg-type]
            water_split_frac=water_split,  # type: ignore[arg-type]
            recovery_frac=recovery,  # type: ignore[arg-type]
            size_partition_frac=partition,  # type: ignore[arg-type]
        )
    return out


# ------------------------------------------------------------------ assembly
def _build_result(
    survey: Survey, net: Network, solver: Solver, sol: Solution, alpha: float
) -> ReconciliationResult:
    lin, z = sol.lin, sol.z
    keys = [v.key for v in net.variables]
    lx, lu = solver.factor(lin)
    factor = np.zeros((net.n, lin.mi.size))
    factor[lin.mi] = lx
    if lin.ui.size:
        factor[lin.ui] = lu
    unknown = {int(i) for i, ok in zip(lin.ui, lin.observable) if not ok}
    unknown |= {i for i in sol.drifting if i not in net.measured}
    cov = factor @ factor.T
    derived = _Derived(net, z, cov, unknown)

    # ---- tests
    sigma_m = solver.sigma[lin.mi]
    w = solver.y[lin.mi] / sigma_m
    nu = lin.dof
    if nu:
        rho = lin.v_nu.T @ w - lin.d_nu / lin.s_nu
        gamma = float(rho @ rho)
        critical = float(chi2.ppf(1.0 - alpha, nu))
        p_value = float(chi2.sf(gamma, nu))
        test = GlobalTest(
            applicable=True,
            statistic=gamma,
            dof=nu,
            alpha=alpha,
            critical=critical,
            p_value=p_value,
            passed=gamma <= critical,
        )
    else:
        test = GlobalTest(
            applicable=False,
            statistic=None,
            dof=0,
            alpha=alpha,
            critical=None,
            p_value=None,
            passed=None,
        )
    position = {int(i): k for k, i in enumerate(lin.mi)}
    row_norm = {
        int(i): (float(np.linalg.norm(lin.v_nu[k])) if nu else 0.0) for i, k in position.items()
    }
    n_redundant = sum(1 for r in row_norm.values() if r > REDUNDANCY_TOLERANCE)
    z_critical = None
    if n_redundant:
        beta = 1.0 - (1.0 - alpha) ** (1.0 / n_redundant)
        z_critical = float(norm.ppf(1.0 - beta / 2.0))
    objective = solver.objective(z, sol.fixed)
    clipped = {i: (value, bound) for i, value, bound in sol.active_bounds}

    # ---- measurements
    measurements = []
    issues: list[ValidityIssue] = []
    for mv in survey.measured_values():
        i = net.index[mv.key]
        reconciled = mv.value if mv.fixed else float(z[i])
        adjustment = mv.value - reconciled
        redundant = row_norm.get(i, 0.0) > REDUNDANCY_TOLERANCE and i not in clipped
        stat = None
        flagged = False
        if redundant and not mv.fixed:
            stat = abs(adjustment) / (mv.sd * row_norm[i])
            flagged = z_critical is not None and stat > z_critical
        sd_rec = 0.0 if (mv.fixed or i in clipped) else float(math.sqrt(max(cov[i, i], 0.0)))
        term = (adjustment / mv.sd) ** 2 if not mv.fixed else 0.0
        measurements.append(
            MeasurementAdjustment(
                key=mv.key,
                stream=mv.stream,
                quantity=mv.quantity,
                index=mv.index,
                element=mv.element,
                measured=mv.value,
                sd=mv.sd,
                fixed=mv.fixed,
                reconciled=reconciled,
                reconciled_sd=sd_rec,
                adjustment=adjustment,
                normalized_adjustment=None if mv.fixed else adjustment / mv.sd,
                adjustment_pct=None if mv.value == 0 else 100.0 * adjustment / mv.value,
                test_statistic=stat,
                redundant=redundant,
                flagged=flagged,
                objective_share=term / objective if objective > 0 and not mv.fixed else None,
                clipped=i in clipped,
            )
        )
        if flagged:
            issues.append(
                ValidityIssue(
                    kind="gross_error",
                    variable=mv.key,
                    value=stat,  # type: ignore[arg-type]
                    low=None,
                    high=z_critical,
                    source=_SOURCE,
                    message=(
                        f"{mv.key} is suspect: its adjustment ({adjustment:.4g}) is "
                        f"{stat:.3g} times its standard deviation, above the critical "
                        f"{z_critical:.3g} (alpha {alpha:g}, Šidák over {n_redundant} "
                        "redundant measurements); a gross error can also spread to the "
                        "measurements next to the faulty one"
                    ),
                )
            )
    if test.applicable and not test.passed:
        issues.insert(
            0,
            ValidityIssue(
                kind="inconsistent",
                variable="chi2",
                value=test.statistic,  # type: ignore[arg-type]
                low=None,
                high=test.critical,
                source=_SOURCE,
                message=(
                    f"the data do not close the balance within their errors: chi-square "
                    f"{test.statistic:.4g} > {test.critical:.4g} ({nu} degrees of freedom, "
                    f"alpha {alpha:g}); check the suspect measurements and the sd"
                ),
            ),
        )

    nodes = _node_balances(survey, net, derived)

    # ---- estimates
    estimates = []
    measured_keys = {mv.key for mv in survey.measured_values()}
    for i, v in enumerate(net.variables):
        if i in net.measured or v.key in measured_keys:  # fixed measurements included
            continue
        observable = i not in unknown
        fixed = i in sol.fixed
        estimates.append(
            Estimate(
                key=v.key,
                value=float(z[i]) if observable else None,
                sd=(0.0 if fixed else float(math.sqrt(max(cov[i, i], 0.0))))
                if observable
                else None,
                observable=observable,
                fixed=fixed,
            )
        )
    unobservable = tuple(keys[i] for i in sorted(unknown))
    if unobservable:
        issues.append(
            ValidityIssue(
                kind="unobservable",
                variable="unobservable_count",
                value=float(len(unobservable)),
                low=None,
                high=None,
                source=_SOURCE,
                message=(
                    f"{len(unobservable)} unmeasured quantities are not determined by the "
                    f"data and are reported as null: {list(unobservable)}; measure more "
                    "streams or quantities around them"
                ),
            )
        )
    issues.extend(_poorly_determined(estimates, nodes))
    active = []
    for i, value, bound in sol.active_bounds:
        v = net.variables[i]
        active.append({"key": v.key, "value": value, "bound": bound})
        issues.append(
            ValidityIssue(
                kind="clipped",
                variable=v.key,
                value=value,
                low=v.lower,
                high=None if math.isinf(v.upper) else v.upper,
                source=_SOURCE,
                message=(
                    f"{v.key} = {value:.4g} left its physical domain and is held at "
                    f"{bound:g}; the balance was solved again with it fixed"
                ),
            )
        )

    observable_idx = [i for i in range(net.n) if i not in unknown]
    covariance = Covariance(
        keys=tuple(keys[i] for i in observable_idx),
        matrix=cov[np.ix_(observable_idx, observable_idx)],
    )
    return ReconciliationResult(
        method=RECONCILE_INFO,
        survey=survey,
        converged=True,
        iterations=sol.iterations,
        objective=objective,
        dof=nu,
        global_test=test,
        measurements=tuple(measurements),
        estimates=tuple(estimates),
        streams=_stream_balances(survey, net, derived),
        nodes=nodes,
        unobservable=unobservable,
        solver=SolverInfo(
            iterations=sol.iterations,
            max_constraint_residual=sol.max_residual,
            objective_history=tuple(sol.history),
            active_bounds=tuple(active),
            dependent_constraints=tuple(lin.dependent),
            rank_tolerance=RANK_TOLERANCE,
        ),
        validity=ValidityReport(issues=tuple(issues)),
        covariance=covariance,
    )


def _poorly_determined(
    estimates: list[Estimate], nodes: Mapping[str, NodeBalance]
) -> list[ValidityIssue]:
    """Issues for estimates, splits and recoveries whose sd exceeds their value."""
    checked: list[tuple[str, Value]] = [
        (e.key, Value(value=e.value, sd=e.sd))
        for e in estimates
        if e.observable and not e.fixed and ".retained_pct[" not in e.key
    ]
    for node_id, node in nodes.items():
        for o, v in node.solids_split_frac.items():
            checked.append((f"{node_id}.solids_split_frac.{o}", v))
        for o, v in node.water_split_frac.items():
            checked.append((f"{node_id}.water_split_frac.{o}", v))
        for element, by in node.recovery_frac.items():
            for o, v in by.items():
                checked.append((f"{node_id}.recovery_frac.{element}.{o}", v))
    issues = []
    for key, v in checked:
        if v.value is None:
            continue
        if v.sd is None:
            ratio, detail = math.inf, "its standard deviation is not finite"
        elif v.sd > POORLY_DETERMINED_RATIO * abs(v.value):
            ratio = v.sd / abs(v.value) if v.value != 0 else math.inf
            detail = f"its standard deviation ({v.sd:.3g}) exceeds its value ({v.value:.3g})"
        else:
            continue
        issues.append(
            ValidityIssue(
                kind="poorly_determined",
                variable=key,
                value=ratio if math.isfinite(ratio) else 1e300,
                low=None,
                high=POORLY_DETERMINED_RATIO,
                source=_SOURCE,
                message=(
                    f"{key} is poorly determined: {detail}; the data barely fix it (e.g. "
                    "streams of nearly equal composition); measure it or a quantity that "
                    "separates the streams"
                ),
            )
        )
    return issues


def circulating_load(result: ReconciliationResult, *, recycle: str, product: str) -> Value:
    """Circulating load ``S_recycle / S_product`` of the reconciled solids, with its sd.

    For a closed grinding circuit, ``recycle`` is the classifier underflow returned to
    the mill and ``product`` the circuit product (the classifier overflow).

    Raises:
        ValueError: If a stream id is unknown or is a water stream.

    Examples:
        >>> from metalurgia.balance import Survey
        >>> survey = Survey.from_dict({"schema_version": 1, "name": "x",
        ...     "solids_density_tm3": 2.7,
        ...     "streams": [{"id": "f", "solids_tph": {"value": 300, "sd": 3}},
        ...                 {"id": "u", "solids_tph": {"value": 200, "sd": 4}},
        ...                 {"id": "o", "solids_tph": {"value": 100, "sd": 2}}],
        ...     "nodes": [{"id": "n", "inputs": ["f"], "outputs": ["u", "o"]}]})
        >>> round(circulating_load(reconcile(survey), recycle="u", product="o").value, 4)
        2.0
    """
    if not isinstance(result, ReconciliationResult):
        raise ValueError(f"result must be a ReconciliationResult, got {type(result).__name__}")
    keys = {}
    for name, sid in (("recycle", recycle), ("product", product)):
        stream = result.survey.stream(sid, path=name)
        if stream.kind == "water":
            raise ValueError(f"{name} {sid!r} is a water stream; it carries no solids")
        keys[name] = f"{sid}.solids_tph"
    r, p = result.values.get(keys["recycle"]), result.values.get(keys["product"])
    if r is None or p is None or p == 0:
        return Value(value=None, sd=None)
    value = r / p
    gradient: Mapping[str, float] = {keys["recycle"]: 1.0 / p, keys["product"]: -r / (p * p)}
    return Value(value=value, sd=result.sd_of(gradient))
