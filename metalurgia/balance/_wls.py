"""Weighted least-squares reconciliation by successive linearization (private).

Decision 015, section 2. At an iterate ``z`` the constraints are linearized,
``A x + B u = c`` (``x`` measured, ``u`` unmeasured). The unmeasured variables are
eliminated with the left null space of ``B`` (``Q₂ᵀ B = 0``), which leaves the reduced
constraints ``G x = d`` with ``G = Q₂ᵀ A``; their rank is the number of degrees of
freedom ``ν``. In units of the standard deviations (``w = y/σ``) the reconciled
measurements are the projection of ``w`` on ``{H x = d}``, and the unmeasured variables
follow from the observable part of ``B``. In the linear case this is one step; in the
bilinear case the linearization is repeated at the new point until it no longer moves.

Rank decisions use singular value decompositions with one relative threshold
(:data:`RANK_TOLERANCE`) instead of the pivoted QR of the sources; the projection is the
same. References: NARASIMHAN2000 Eqs 3-11 to 3-29 (projection, unmeasured estimates),
3-30 and 3-31 (observability and redundancy), 5-16 and 5-32 (successive linearization);
CROWE1983 Eqs 7-22; CROWE1986 Eqs 8-32.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
from numpy.typing import NDArray
from scipy.optimize import nnls

from metalurgia.balance._network import Network
from metalurgia.errors import ConvergenceError

FloatArray = NDArray[np.float64]

#: Relative threshold on singular values for every rank decision.
RANK_TOLERANCE = 1e-10
#: A row of the null-space basis of ``B`` larger than this marks an unobservable variable.
OBSERVABILITY_TOLERANCE = 1e-8
#: Convergence: relative step and relative constraint residual.
STEP_TOLERANCE = 1e-10
RESIDUAL_TOLERANCE = 1e-10
#: Weakly determined variables: objective change and step accepted together.
OBJECTIVE_TOLERANCE = 1e-12
WEAK_STEP_TOLERANCE = 1e-6
#: Smallest initial unmeasured solids flow, as a fraction of the largest flow.
INITIAL_FLOW_FLOOR = 0.01
#: Misclosure of the reduced constraints that no measurement can absorb.
INCONSISTENCY_TOLERANCE = 1e-8
MAX_ITERATIONS = 100
#: Iterations with a settled objective and closed constraints after which the unmeasured
#: variables that still move are taken as undetermined (they drift along a direction the
#: data do not fix).
DRIFT_ITERATIONS = 5


@dataclass
class Linearization:
    """The projection matrices at one point (everything the statistics need)."""

    mi: NDArray[np.int64]  # measured (free) variable indices
    ui: NDArray[np.int64]  # unmeasured (free) variable indices
    a_hat: FloatArray  # row-scaled A (q × m)
    b_plus: FloatArray  # u = b_plus @ (c_hat − a_hat x) + null part (p × q)
    null_proj: FloatArray  # projector on the null space of B, in u units (p × p)
    observable: NDArray[np.bool_]  # per unmeasured variable
    rank_b: int
    v_nu: FloatArray  # m × ν: orthonormal basis of the row space of H (normalized units)
    s_nu: FloatArray  # ν singular values of G*diag(σ)
    d_nu: FloatArray  # ν reduced right-hand side
    c_hat: FloatArray
    dependent: list[str] = field(default_factory=list)
    inconsistent: list[int] = field(default_factory=list)  # rows of a contradiction

    @property
    def dof(self) -> int:
        return int(self.s_nu.size)


@dataclass
class Solution:
    """Result of the solver on one network."""

    z: FloatArray
    lin: Linearization
    iterations: int
    history: list[float]
    max_residual: float
    fixed: dict[int, float]
    active_bounds: list[tuple[int, float, float]]  # (index, unbounded value, bound)
    drifting: set[int] = field(default_factory=set)  # undetermined, found by drift


class Solver:
    """Reconcile the measurements of ``net`` (measured ``y``, ``sigma``; fixed values)."""

    def __init__(
        self, net: Network, *, max_iterations: int = MAX_ITERATIONS, bounds: bool = True
    ) -> None:
        self.net = net
        self.max_iterations = max_iterations
        self.bounds = bounds
        self.drifting: set[int] = set()
        n = net.n
        self.y = np.zeros(n)
        self.sigma = np.ones(n)
        for i, m in net.measured.items():
            self.y[i] = m.value
            self.sigma[i] = m.sd
        self.lower = np.array([v.lower for v in net.variables])
        self.upper = np.array([v.upper for v in net.variables])

    # ------------------------------------------------------------------ helpers
    def _free(self, fixed: dict[int, float]) -> tuple[NDArray[np.int64], NDArray[np.int64]]:
        mi = [i for i in sorted(self.net.measured) if i not in fixed]
        ui = [i for i in range(self.net.n) if i not in self.net.measured and i not in fixed]
        return np.array(mi, dtype=np.int64), np.array(ui, dtype=np.int64)

    def _typical(self, z: FloatArray) -> FloatArray:
        """Typical magnitude of each variable: the largest value in its family.

        Flows (solids and water) share one unit: a flow family that is numerically zero
        (e.g. water flows nobody measured) takes the scale of the largest flow family, so
        that round-off does not become its scale.
        """
        typ = np.ones(self.net.n)
        flow_scales: list[tuple[list[int], float]] = []
        for indices in self.net.families().values():
            values = np.abs(z[indices])
            if self.net.measured:
                values = np.concatenate(
                    (values, [abs(self.y[i]) for i in indices if i in self.net.measured])
                )
            scale = float(values.max()) if values.size else 1.0
            typ[indices] = scale if scale > 0 else 1.0
            if self.net.variables[indices[0]].is_flow:
                flow_scales.append((indices, scale))
        reference = max((s for _, s in flow_scales), default=0.0)
        if reference > 0:
            for indices, scale in flow_scales:
                if scale <= RANK_TOLERANCE * reference:
                    typ[indices] = reference
        return typ

    def _row_scale(self, jac: FloatArray, typ: FloatArray) -> FloatArray:
        scale = np.abs(jac) @ typ + np.abs(self.net._const)
        return np.where(scale > 0, scale, 1.0)

    # ------------------------------------------------------------------ initialization
    def initialize(self, fixed: dict[int, float]) -> FloatArray:
        """Deterministic starting point (decision 015, section 2)."""
        net = self.net
        z: FloatArray = np.zeros(net.n)
        for i in net.measured:
            z[i] = self.y[i]
        for i, value in fixed.items():
            z[i] = value
        unknown = [i for i in range(net.n) if i not in net.measured and i not in fixed]
        flows = [i for i in unknown if net.variables[i].is_flow]
        comps = [i for i in unknown if not net.variables[i].is_flow]
        # Compositions: mean of the measured values of the same quantity at the nodes of
        # the stream, else over the survey, else a neutral default.
        by_stream_nodes = _neighbours(net)
        for i in comps:
            v = net.variables[i]
            same = [
                j
                for j in net.measured
                if net.variables[j].quantity == v.quantity
                and net.variables[j].index == v.index
                and net.variables[j].element == v.element
            ]
            near = [j for j in same if net.variables[j].stream in by_stream_nodes[v.stream]]
            pool = near or same
            if pool:
                z[i] = float(np.mean([self.y[j] for j in pool]))
            elif v.quantity == "retained_pct":
                z[i] = 100.0 / self.net.survey.n_classes
            elif v.quantity == "solids_pct":
                z[i] = 50.0
            else:
                z[i] = 1.0
        solids = [i for i in flows if net.variables[i].quantity == "solids_tph"]
        for _ in range(2):
            if flows:
                z = self._linear_step(z, flows, nonnegative=True)
                # Keep unmeasured solids flows off zero: at a zero flow the composition of
                # the stream carries no information, and a degenerate start (e.g. no
                # recycle) would make the real flows look unobservable.
                if solids:
                    floor = INITIAL_FLOW_FLOOR * float(np.max(np.abs(z[self.net.flows()])) or 1.0)
                    z[solids] = np.maximum(z[solids], floor)
            if comps:
                z = self._linear_step(z, comps, nonnegative=False)
                z[comps] = np.clip(z[comps], self.lower[comps], self.upper[comps])
        return z

    def _linear_step(self, z: FloatArray, idx: list[int], *, nonnegative: bool) -> FloatArray:
        """Least squares on the variables ``idx`` with the others frozen (exact: bilinear)."""
        f, jac, _ = self.net.evaluate(z)
        typ = self._typical(z)
        scale = self._row_scale(jac, typ)
        a = jac[:, idx] / scale[:, None]
        rhs = (jac[:, idx] @ z[idx] - f) / scale
        active = np.any(a != 0, axis=1)
        if not np.any(active):
            return z
        a, rhs = a[active], rhs[active]
        col = np.linalg.norm(a, axis=0)
        col = np.where(col > 0, col, 1.0)
        if nonnegative:
            solution, _ = nnls(a / col, rhs, maxiter=50 * len(idx) + 100)
        else:
            solution = np.linalg.lstsq(a / col, rhs, rcond=None)[0]
        out = z.copy()
        new = solution / col
        touched = np.linalg.norm(a, axis=0) > 0
        out[np.array(idx)[touched]] = new[touched]
        return out

    # ------------------------------------------------------------------ linearization
    def linearize(self, z: FloatArray, fixed: dict[int, float]) -> tuple[Linearization, FloatArray]:
        net = self.net
        mi, ui = self._free(fixed)
        f, jac, _ = net.evaluate(z)
        typ = self._typical(z)
        scale = self._row_scale(jac, typ)
        a = jac[:, mi] / scale[:, None]
        b = jac[:, ui] / scale[:, None]
        c_hat = (a @ z[mi] + b @ z[ui]) - f / scale
        q, p = jac.shape[0], ui.size
        col = np.linalg.norm(b, axis=0) if p else np.zeros(0)
        # A column that is negligible against the others (e.g. the assay of a stream whose
        # flow is numerically zero) carries no information: it is not rescaled to unit
        # norm, so the variable comes out unobservable instead of a ratio of round-off.
        if p and np.max(col) > 0:
            # Dimensionless: a column norm has the unit 1/(unit of its variable).
            weight = col * typ[ui]
            negligible = weight <= RANK_TOLERANCE * np.max(weight)
            b = b.copy()
            b[:, negligible] = 0.0
            col = np.where(negligible, 0.0, col)
        col = np.where(col > 0, col, 1.0)
        if p and q:
            u_mat, s, vt = np.linalg.svd(b / col, full_matrices=True)
            rank = int(np.count_nonzero(s > RANK_TOLERANCE * s[0])) if s.size and s[0] > 0 else 0
        else:
            u_mat, s, vt = np.eye(q), np.zeros(0), np.eye(p)
            rank = 0
        q1, q2 = u_mat[:, :rank], u_mat[:, rank:]
        vr = vt[:rank].T
        b_plus = (vr / s[:rank]) @ q1.T / col[:, None] if p else np.zeros((0, q))
        null_s = vt[rank:].T  # p × (p − rank), scaled units
        observable = np.linalg.norm(null_s, axis=1) <= OBSERVABILITY_TOLERANCE
        # Null projector in u units: u = u_s / col.
        null_proj = (null_s @ null_s.T) * (col[None, :] / col[:, None]) if p else np.zeros((0, 0))
        g = q2.T @ a
        d = q2.T @ c_hat
        sigma = self.sigma[mi]
        gw = g * sigma[None, :]
        reference = float(np.linalg.norm(a * sigma[None, :])) if a.size else 0.0
        if gw.size and reference > 0:
            ug, sg, vgt = np.linalg.svd(gw, full_matrices=False)
            nu = int(np.count_nonzero(sg > RANK_TOLERANCE * reference))
        else:
            ug, sg, vgt = np.zeros((g.shape[0], 0)), np.zeros(0), np.zeros((0, mi.size))
            nu = 0
        dependent = []
        if g.shape[0] > nu:
            dependent = [f"{g.shape[0] - nu} reduced constraints are dependent or empty"]
        # A combination of constraints that no measurement enters but that does not close
        # (fixed values or the basis linked through unmeasured streams): a contradiction.
        d_perp = d - ug[:, :nu] @ (ug[:, :nu].T @ d) if d.size else d
        inconsistent: list[int] = []
        if d_perp.size and np.linalg.norm(d_perp) > INCONSISTENCY_TOLERANCE * max(
            1.0, float(np.linalg.norm(c_hat))
        ):
            rows = q2 @ d_perp
            inconsistent = [
                int(r) for r in np.flatnonzero(np.abs(rows) > 1e-6 * np.abs(rows).max())
            ]
        lin = Linearization(
            mi=mi,
            ui=ui,
            a_hat=a,
            b_plus=b_plus,
            null_proj=null_proj,
            observable=observable,
            rank_b=rank,
            v_nu=vgt[:nu].T,
            s_nu=sg[:nu],
            d_nu=ug[:, :nu].T @ d,
            c_hat=c_hat,
            dependent=dependent,
            inconsistent=inconsistent,
        )
        return lin, f / scale

    def project(self, lin: Linearization, z: FloatArray) -> FloatArray:
        """Reconciled ``x`` and ``u`` for the linearization ``lin`` (taken at ``z``)."""
        mi, ui = lin.mi, lin.ui
        sigma = self.sigma[mi]
        w = self.y[mi] / sigma
        rho = lin.v_nu.T @ w - lin.d_nu / lin.s_nu if lin.dof else np.zeros(0)
        x_hat = sigma * (w - lin.v_nu @ rho) if lin.dof else self.y[mi].copy()
        out = z.copy()
        out[mi] = x_hat
        if ui.size:
            rhs = lin.c_hat - lin.a_hat @ x_hat
            out[ui] = lin.b_plus @ rhs + lin.null_proj @ z[ui]
        return out

    # ------------------------------------------------------------------ solve
    def objective(self, z: FloatArray, fixed: dict[int, float]) -> float:
        idx = np.array(sorted(self.net.measured), dtype=np.int64)
        if not idx.size:
            return 0.0
        r = (z[idx] - self.y[idx]) / self.sigma[idx]
        return float(r @ r)

    def _converge(
        self, z: FloatArray, fixed: dict[int, float], history: list[float]
    ) -> tuple[FloatArray, Linearization, int, float]:
        unobs: NDArray[np.int64] = np.zeros(0, dtype=np.int64)
        quiet = 0
        for iteration in range(1, self.max_iterations + 1):
            lin, scaled_f = self.linearize(z, fixed)
            new = self.project(lin, z)
            # Unobservable variables are held where they are: their null-space part comes
            # from a basis that changes at every linearization and would drift without
            # bound. They do not count in the step or in the residual.
            unobs = lin.ui[~lin.observable]
            new[unobs] = z[unobs]
            step = new - z
            typ = self._typical(new)
            moved = float(np.max(np.abs(step) / typ)) if step.size else 0.0
            z = new
            history.append(self.objective(z, fixed))
            f, jac, _ = self.net.evaluate(z)
            keep = ~np.any(jac[:, unobs] != 0, axis=1) if unobs.size else None
            residual = _residual(f, jac, typ, self.net, keep)
            # Converged when nothing moves, or, for weakly determined variables (nearly
            # equal compositions), when the objective no longer changes and the step is
            # far below any measurement error.
            settled = len(history) > 1 and abs(history[-1] - history[-2]) <= (
                OBJECTIVE_TOLERANCE * max(history[-1], 1.0)
            )
            small = moved <= STEP_TOLERANCE or (settled and moved <= WEAK_STEP_TOLERANCE)
            if small and residual <= RESIDUAL_TOLERANCE:
                lin, _ = self.linearize(z, fixed)
                return z, lin, iteration, residual
            # Drift: the objective no longer changes and the constraints are closed, but
            # some unmeasured variables keep moving. They follow a direction the data do
            # not fix: report them as undetermined instead of iterating forever.
            quiet = quiet + 1 if settled and residual <= RESIDUAL_TOLERANCE else 0
            if quiet >= DRIFT_ITERATIONS:
                moving = np.abs(step) / typ > WEAK_STEP_TOLERANCE
                measured_moving = any(moving[i] for i in lin.mi)
                if not measured_moving:
                    self.drifting |= {int(i) for i in np.flatnonzero(moving)}
                    lin, _ = self.linearize(z, fixed)
                    return z, lin, iteration, residual
        parts: list[str] = []
        if lin.inconsistent:
            names = [self.net.constraints[r].name for r in lin.inconsistent]
            parts.append(
                f"the balances {names} could not close with the fixed values "
                f"({self._fixed_names(lin.inconsistent, fixed)}) at the last linearization"
            )
        if unobs.size:
            keys = [self.net.variables[i].key for i in unobs]
            parts.append(f"{len(keys)} quantities are not determined by the data: {keys}")
        if not parts:
            parts.append("the data may be grossly inconsistent, or a flow is near zero")
        detail = "; ".join(parts)
        raise ConvergenceError(
            iterations=self.max_iterations,
            residual=residual,
            message=f"reconcile did not converge ({detail}); check the measurements and their sd",
        )

    def _fixed_names(self, rows: list[int], fixed: dict[int, float]) -> str:
        indices: set[int] = set()
        for r in rows:
            con = self.net.constraints[r]
            indices.update(i for _, i, j in con.bilinear for i in (i, j))
            indices.update(i for _, i in con.linear)
        names = [
            f"{self.net.variables[i].key} = {fixed[i]:g}"
            + (" (held at a bound)" if i not in self.net.fixed_value else "")
            for i in sorted(indices)
            if i in fixed
        ]
        return ", ".join(names) if names else "none"

    def _raise_inconsistent(self, rows: list[int], fixed: dict[int, float]) -> None:
        names = [self.net.constraints[r].name for r in rows]
        raise ValueError(
            f"survey: the balances {names} cannot close with the fixed values "
            f"({self._fixed_names(rows, fixed)}); no measured value enters them, so nothing "
            "can be adjusted. Give one of the fixed values (or the basis) an sd instead"
        )

    def check_linear(self, fixed: dict[int, float]) -> None:
        """Refuse fixed values that contradict the linear constraints alone.

        The linear constraints (solids and water balances without sizes, closures) are
        exact; with every non-fixed variable free, they must be solvable. A bilinear
        contradiction is not diagnosed here (a start off the constraint surface would
        look like one); it shows up as a failed solve.
        """
        rows = [r for r, con in enumerate(self.net.constraints) if not con.bilinear]
        if not rows:
            return
        free = [i for i in range(self.net.n) if i not in fixed]
        lin = np.zeros((len(rows), len(free)))
        rhs = np.zeros(len(rows))
        mag = np.zeros(len(rows))
        position = {i: k for k, i in enumerate(free)}
        for k, r in enumerate(rows):
            con = self.net.constraints[r]
            rhs[k] = -con.constant
            mag[k] = abs(con.constant)
            for c, i in con.linear:
                if i in fixed:
                    rhs[k] -= c * fixed[i]
                    mag[k] += abs(c * fixed[i])
                else:
                    lin[k, position[i]] += c
        scale = np.maximum(mag, 1.0)
        lin, rhs = lin / scale[:, None], rhs / scale
        solution = np.linalg.lstsq(lin, rhs, rcond=None)[0] if free else np.zeros(0)
        residual = rhs - lin @ solution if free else rhs
        bad = np.flatnonzero(np.abs(residual) > 1e-9)
        if bad.size:
            self._raise_inconsistent([rows[k] for k in bad], fixed)

    def check_fixed(self, fixed: dict[int, float], *, bounds: bool = False) -> None:
        """Refuse a constraint whose variables are all fixed and that does not close."""
        z = np.zeros(self.net.n)
        for i, value in fixed.items():
            z[i] = value
        f, _, mag = self.net.evaluate(z)
        for r, con in enumerate(self.net.constraints):
            indices = {i for _, i, j in con.bilinear for i in (i, j)} | {i for _, i in con.linear}
            if not indices or not indices <= set(fixed):
                continue
            if abs(f[r]) > 1e-9 * max(mag[r], 1e-300):
                hint = (
                    "a value held at its physical bound makes the balance impossible; "
                    "reconcile with bounds=False to see the unbounded solution"
                    if bounds
                    else "give one of them an sd instead of fixing it"
                )
                raise ValueError(
                    f"survey: the balance {con.name} misses by {f[r]:.4g} with the fixed "
                    f"values ({self._fixed_names([r], fixed)}); {hint}"
                )

    def solve(self) -> Solution:
        fixed = dict(self.net.fixed_value)
        self.check_fixed(fixed)
        self.check_linear(fixed)
        z = self.initialize(fixed)
        history: list[float] = []
        active: list[tuple[int, float, float]] = []
        total = 0
        for _ in range(self.net.n + 1):
            z, lin, iterations, residual = self._converge(z, fixed, history)
            total += iterations
            violation = self._worst_violation(z, lin, fixed) if self.bounds else None
            if violation is None:
                return Solution(
                    z=z,
                    lin=lin,
                    iterations=total,
                    history=history,
                    max_residual=residual,
                    fixed=fixed,
                    active_bounds=active,
                    drifting=set(self.drifting),
                )
            index, value, bound = violation
            fixed[index] = bound
            z[index] = bound
            active.append(violation)
            self.check_fixed(fixed, bounds=True)
        raise ConvergenceError(  # pragma: no cover - every pass fixes one more variable
            iterations=total, residual=float("nan"), message="reconcile: active set did not settle"
        )

    def _worst_violation(
        self, z: FloatArray, lin: Linearization, fixed: dict[int, float]
    ) -> tuple[int, float, float] | None:
        typ = self._typical(z)
        candidates = list(lin.mi) + [u for u, ok in zip(lin.ui, lin.observable) if ok]
        worst: tuple[float, int, float] | None = None
        for i in candidates:
            if z[i] < self.lower[i]:
                excess, bound = self.lower[i] - z[i], self.lower[i]
            elif z[i] > self.upper[i]:
                excess, bound = z[i] - self.upper[i], self.upper[i]
            else:
                continue
            size = excess / typ[i]
            if size > 1e-9 and (worst is None or size > worst[0]):
                worst = (size, int(i), float(bound))
        if worst is None:
            return None
        return worst[1], float(z[worst[1]]), worst[2]

    # ------------------------------------------------------------------ statistics
    def factor(self, lin: Linearization) -> tuple[FloatArray, FloatArray]:
        """``(L_x, L_u)``: ``x̂ = const + L_x e`` and ``û = const + L_u e``, ``e ~ N(0, I)``."""
        sigma = self.sigma[lin.mi]
        m = lin.mi.size
        proj = lin.v_nu @ lin.v_nu.T if lin.dof else np.zeros((m, m))
        lx = sigma[:, None] * (np.eye(m) - proj)
        lu = -lin.b_plus @ lin.a_hat @ lx if lin.ui.size else np.zeros((0, m))
        return lx, lu


def _residual(
    f: FloatArray,
    jac: FloatArray,
    typ: FloatArray,
    net: Network,
    keep: NDArray[np.bool_] | None = None,
) -> float:
    """Largest relative misclosure, over the constraints ``keep`` (all by default)."""
    scale = np.abs(jac) @ typ + np.abs(net._const)
    scale = np.where(scale > 0, scale, 1.0)
    ratio = np.abs(f) / scale
    if keep is not None:
        ratio = ratio[keep]
    return float(np.max(ratio)) if ratio.size else 0.0


def _neighbours(net: Network) -> dict[str, set[str]]:
    """For every stream, the streams that share a node with it (itself included)."""
    out: dict[str, set[str]] = {s.id: {s.id} for s in net.survey.streams}
    for node in net.survey.nodes:
        members = {*node.inputs, *node.outputs}
        for sid in members:
            out[sid] |= members
    return out
