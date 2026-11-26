"""N-product balance: splits and recoveries of one node (``balance.n_product``).

One node, a feed split into ``N`` products (``N − 1`` concentrates and a tail),
characterised by ``N − 1`` components measured on the ``N + 1`` streams (assays, size
fractions…, each component in one unit common to its streams):

- mass splits ``s_k`` of the feed to each product from the solids balance and one
  balance per component, ``Σ s_k = 1`` and ``Σ s_k x_jk = f_j`` (WILLS2016 Eqs
  3.28–3.29 and Table 3.1), solved as one linear system;
- recovery of each component to each product, ``R_jk = s_k x_jk / f_j`` (the
  definition of WILLS2016 Eq. 3.27);
- their variances by first-order propagation of independent errors in the components
  (WILLS2016 Eq. 3.30; NAPIER2014 Eq. 3.31).

At ``N = 2`` it is the two-product balance of :mod:`metalurgia.balance.two_product`.

Model card: ``docs/models/balance.n_product.md``.
"""

from __future__ import annotations

import math
from collections.abc import Mapping
from dataclasses import dataclass
from types import MappingProxyType
from typing import Any

import numpy as np

from metalurgia.balance.result import Value, _JsonEq
from metalurgia.core._validation import check_keys, finite_float, non_negative
from metalurgia.units.base import ModelInfo

__all__ = ["N_PRODUCT_INFO", "NProductBalance", "n_product_balance"]

N_PRODUCT_INFO = ModelInfo(
    model_id="balance.n_product",
    name="N-product balance: splits and recoveries from N - 1 components",
    family="balance",
    maturity="N1",
    sources=("WILLS2016", "NAPIER2014"),
    products=(),
    api=("metalurgia.balance.n_product_balance", "metalurgia.balance.NProductBalance"),
)

# The key of the tail in NProductBalance.splits and recoveries.
_TAIL = "tail"
# Largest condition number of the row-scaled system (the limit of v0.1).
_MAX_COND = 1e12


@dataclass(frozen=True, kw_only=True, eq=False)
class NProductBalance(_JsonEq):
    """Splits and recoveries of an N-product balance, with first-order sd.

    Products are keyed by the names given in ``concentrates``, in that order, then
    ``"tail"``. Nothing is clipped: a split outside [0, 1] (or a negative recovery)
    means the assays are inconsistent with a balance of these products.

    Attributes:
        splits: Mass split of the feed solids to each product, ``s_k`` (fractions that
            add up to 1).
        recoveries: Recovery of each component to each product, by product then by
            component, ``R_jk = s_k x_jk / f_j`` (fractions; for each component they add
            up to 1 over the products).
    """

    splits: Mapping[str, Value]
    recoveries: Mapping[str, Mapping[str, Value]]

    def __post_init__(self) -> None:
        object.__setattr__(self, "splits", MappingProxyType(dict(self.splits)))
        recoveries = {k: MappingProxyType(dict(v)) for k, v in self.recoveries.items()}
        object.__setattr__(self, "recoveries", MappingProxyType(recoveries))

    def to_dict(self) -> dict[str, Any]:
        """JSON-ready representation."""
        return {
            "splits": {k: v.to_dict() for k, v in self.splits.items()},
            "recoveries": {
                k: {c: v.to_dict() for c, v in by.items()} for k, by in self.recoveries.items()
            },
        }

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> NProductBalance:
        """Rebuild from :meth:`to_dict`."""
        check_keys(data, required={"splits", "recoveries"}, optional=set(), name="n-product")
        return cls(
            splits={k: Value.from_dict(v) for k, v in data["splits"].items()},
            recoveries={
                k: {c: Value.from_dict(v) for c, v in by.items()}
                for k, by in data["recoveries"].items()
            },
        )


def _mapping(value: Any, path: str) -> Mapping[str, Any]:
    if not isinstance(value, Mapping):
        raise ValueError(f"{path} must be a mapping, got {type(value).__name__}")
    return value


def _components(
    value: Any, path: str, components: list[str], check: Any = finite_float
) -> list[float]:
    """The values of ``value`` (a mapping) for ``components``, in that order."""
    table = _mapping(value, path)
    missing = [c for c in components if c not in table]
    unknown = [c for c in table if c not in components]
    if missing or unknown:
        raise ValueError(
            f"{path} must have the components of feed {components}; "
            f"missing {missing}, unknown {unknown}"
        )
    return [check(table[c], f"{path}.{c}") for c in components]


def _products(
    value: Any, path: str, names: list[str], components: list[str], check: Any = finite_float
) -> list[list[float]]:
    """``[product][component]`` values of a mapping of product to components."""
    table = _mapping(value, path)
    if set(table) != set(names):
        raise ValueError(
            f"{path} must have the products of concentrates {names}, got {list(table)}"
        )
    return [_components(table[k], f"{path}.{k}", components, check) for k in names]


def n_product_balance(
    *,
    feed: Mapping[str, float],
    concentrates: Mapping[str, Mapping[str, float]],
    tail: Mapping[str, float],
    sd_feed: Mapping[str, float] | None = None,
    sd_concentrates: Mapping[str, Mapping[str, float]] | None = None,
    sd_tail: Mapping[str, float] | None = None,
) -> NProductBalance:
    """Splits and recoveries of one node with ``N`` products from ``N − 1`` components.

    The feed splits into the ``N − 1`` ``concentrates`` and the ``tail``. The splits
    ``s_k`` solve the solids balance and one balance per component (WILLS2016 Eqs
    3.28–3.29), ``Σ s_k = 1`` and ``Σ s_k x_jk = f_j``, a linear system with exactly
    one solution when the products differ in the components; the recoveries are
    ``R_jk = s_k x_jk / f_j``. The standard deviations propagate independent errors in
    the components to first order (WILLS2016 Eq. 3.30; NAPIER2014 Eq. 3.31). At
    ``N = 2`` this is :func:`two_product_split` and :func:`two_product_recovery`.

    When to use it, and when :func:`reconcile`: this function solves the exactly
    determined case (one node, ``N − 1`` components). It adjusts nothing and always
    closes the balance, so it cannot detect bad data; a split below 0 or above 1 is the
    only sign of inconsistent assays. With more components than ``N − 1`` (redundant
    data), several nodes, measured flows, or to test for gross errors, use
    :func:`reconcile`.

    Tonnages: the splits are fractions of the dry feed. From a wet feed tonnage and its
    moisture (%), ``dry = wet * (1 − moisture/100)`` and each product is
    ``split * dry``.

    Args:
        feed: The component values of the feed, by component; the components (exactly
            ``N − 1``) are its keys. Each must be > 0 (a recovery divides by it).
        concentrates: The component values of each concentrate, by product name then by
            component (the same components as ``feed``). At least one; no product may
            be named ``"tail"``.
        tail: The component values of the tail, by component.
        sd_feed: Standard deviations of ``feed`` (>= 0, same keys); ``None`` for 0.
        sd_concentrates: Standard deviations of ``concentrates`` (>= 0, same keys);
            ``None`` for 0.
        sd_tail: Standard deviations of ``tail`` (>= 0, same keys); ``None`` for 0.

    Returns:
        An :class:`NProductBalance`: ``splits`` and ``recoveries`` keyed by the
        concentrate names and ``"tail"``, each a :class:`Value` with its sd.

    Raises:
        ValueError: If an argument is not a mapping of the expected keys, a value is not
            finite, an sd is negative, a feed value is <= 0, a concentrate is named
            ``"tail"``, the number of components is not ``N − 1`` (more: use
            :func:`reconcile`), or the components do not separate the products (the
            system is singular, or nearly: its condition number, with each row scaled
            to a largest value of 1, exceeds 1e12); the message names the products
            that are nearly a mixture of each other.

    References:
        WILLS2016 Eqs 3.27–3.29 (p. 70), Table 3.1 and Eq. 3.30 (p. 71); NAPIER2014
        Eq. 3.31 (p. 95).

    Examples:
        >>> b = n_product_balance(
        ...     feed={"Cu": 0.867, "Zn": 2.896},
        ...     concentrates={"Cu conc": {"Cu": 25.0, "Zn": 4.0},
        ...                   "Zn conc": {"Cu": 0.5, "Zn": 50.0}},
        ...     tail={"Cu": 0.1, "Zn": 0.3},
        ... )
        >>> {k: round(v.value, 4) for k, v in b.splits.items()}
        {'Cu conc': 0.03, 'Zn conc': 0.05, 'tail': 0.92}
        >>> round(b.recoveries["Cu conc"]["Cu"].value, 4)
        0.8651
        >>> dry_tph = 100.0 * (1 - 4.0 / 100)  # 100 t/h wet at 4 % moisture
        >>> round(b.splits["Zn conc"].value * dry_tph, 2)
        4.8
    """
    components = list(_mapping(feed, "feed"))
    names = list(_mapping(concentrates, "concentrates"))
    if not names:
        raise ValueError("concentrates must name at least one concentrate")
    if _TAIL in names:
        raise ValueError(
            f"concentrates must not have a product named {_TAIL!r}: the tail is reported "
            "under that name"
        )
    n = len(names) + 1
    if len(components) > n - 1:
        raise ValueError(
            f"feed gives the components {components} for {n} products; the "
            f"n-product balance needs exactly {n - 1} (N - 1). With more components the "
            "data are redundant: use metalurgia.balance.reconcile"
        )
    if len(components) < n - 1:
        raise ValueError(
            f"feed gives the components {components} for {n} products; the "
            f"n-product balance needs exactly {n - 1} (N - 1)"
        )
    f = np.array(_components(feed, "feed", components))
    for c, value in zip(components, f):
        if value <= 0:
            raise ValueError(f"feed.{c} must be > 0 for a recovery, got {value!r}")
    # x[j, k]: component j in product k (the concentrates, then the tail).
    x = np.array(
        [
            *_products(concentrates, "concentrates", names, components),
            _components(tail, "tail", components),
        ]
    ).T
    zeros = {c: 0.0 for c in components}
    sf = np.array(
        _components(zeros if sd_feed is None else sd_feed, "sd_feed", components, non_negative)
    )
    sx = np.array(
        [
            *_products(
                {k: zeros for k in names} if sd_concentrates is None else sd_concentrates,
                "sd_concentrates",
                names,
                components,
                non_negative,
            ),
            _components(zeros if sd_tail is None else sd_tail, "sd_tail", components, non_negative),
        ]
    ).T

    # A s = b: the solids balance (row 0) and one balance per component (WILLS2016
    # Eqs 3.28-3.29).
    a = np.vstack([np.ones(n), x])
    b = np.concatenate([[1.0], f])
    # Both checks run on A with each row scaled to a largest value of 1, so that the unit
    # of a component does not matter; a component that is zero in every product is a
    # zero row, so the balance is singular.
    row_max = np.abs(a).max(axis=1, keepdims=True)
    zero_row = bool((row_max == 0).any())
    scaled = a / np.where(row_max == 0, 1.0, row_max)
    if zero_row or np.linalg.matrix_rank(scaled) < n:
        raise ValueError(
            f"concentrates and tail do not differ enough in the components {components}: "
            f"the balance of the {n} products is singular (a product is a mixture of the "
            "others in these components); use other components"
        )
    # Nearly singular: the limit of v0.1 (condition number 1e12).
    _, singular, vt = np.linalg.svd(scaled)
    cond = singular[0] / singular[-1]
    if cond > _MAX_COND:
        mixture = np.abs(vt[-1])
        near = [p for p, w in zip([*names, _TAIL], mixture) if w >= 0.1 * mixture.max()]
        raise ValueError(
            f"concentrates and tail do not differ enough in the components {components}: "
            f"the balance of the {n} products is nearly singular (condition number "
            f"{cond:.1e} > {_MAX_COND:.0e}; {near} are nearly a mixture of each other in "
            "these components), so small errors in the components give very different "
            "splits; use other components"
        )
    a_inv = np.linalg.inv(a)
    s = a_inv @ b

    # Jacobian of s with respect to the inputs (f_j, then x_jk with k slowest):
    # ds/df_j = A^-1 e_j and ds/dx_jk = -s_k A^-1 e_j (e_j: the row of component j).
    m = n - 1
    cols = a_inv[:, 1:]
    jac_s = np.zeros((n, m + m * n))
    jac_s[:, :m] = cols
    for k in range(n):
        jac_s[:, m + k * m : m + (k + 1) * m] = -s[k] * cols
    sigma = np.concatenate([sf, sx.T.ravel()])

    def sd(gradient: np.ndarray) -> float:
        return math.sqrt(math.fsum((gradient * sigma) ** 2))

    products = [*names, _TAIL]
    splits = {p: Value(value=float(s[k]), sd=sd(jac_s[k])) for k, p in enumerate(products)}
    recoveries: dict[str, dict[str, Value]] = {}
    for k, p in enumerate(products):
        recoveries[p] = {}
        for j, c in enumerate(components):
            r = s[k] * x[j, k] / f[j]
            gradient = (x[j, k] / f[j]) * jac_s[k]
            gradient[j] -= r / f[j]
            gradient[m + k * m + j] += s[k] / f[j]
            recoveries[p][c] = Value(value=float(r), sd=sd(gradient))
    return NProductBalance(splits=splits, recoveries=recoveries)
