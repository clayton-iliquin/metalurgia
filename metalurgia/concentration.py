"""Concentration metallurgical balance (1, 2, or 3 concentrates).

Deprecated: use :func:`metalurgia.balance.n_product_balance`, which balances one node
with any number of products and gives the splits and recoveries with their sd (catalog
entry ``balance.n_product``).
"""

from __future__ import annotations

import warnings

import numpy as np

from metalurgia._solver import solve_linear_system
from metalurgia._types import ConcentrateResult, ConcentrateStream


def _warn(name: str) -> None:
    warnings.warn(
        f"metalurgia.{name} is deprecated; use "
        "metalurgia.balance.n_product_balance(feed=..., concentrates=..., tail=...), "
        "which returns the splits and recoveries as fractions (not %) with their sd; "
        "multiply the splits by the dry feed tonnage, wet * (1 - moisture/100), for tonnes",
        DeprecationWarning,
        stacklevel=3,
    )


def balance_1_concentrate(
    feed_tons: float,
    *,
    feed_humidity: float,
    element: str,
    feed_assay: float,
    concentrate_assay: float,
    tail_assay: float,
) -> ConcentrateResult:
    """Metallurgical balance with one concentrate and one element (lever rule).

    Deprecated: use :func:`metalurgia.balance.n_product_balance` with one concentrate
    (decision record 023). This function emits a ``DeprecationWarning``.

    All arguments except ``feed_tons`` are keyword-only: the assay inputs
    are easy to transpose, and a swapped pair would produce a
    plausible-looking but wrong balance.

    Args:
        feed_tons: Wet feed tons.
        feed_humidity: Feed humidity (%).
        element: Element name (e.g. 'Cu', 'Au').
        feed_assay: Feed assay.
        concentrate_assay: Concentrate assay.
        tail_assay: Tail assay.

    Returns:
        ConcentrateResult with Feed, Concentrate, and Tail.
    """
    _warn("balance_1_concentrate")
    feed_dry = feed_tons * (100 - feed_humidity) / 100

    # Lever rule: the fraction of feed that reports to concentrate.
    # Derived from mass balance: F*f = C*c + T*t and F = C + T,
    # solving for C/F gives: (f - t) / (c - t)
    conc_ratio = (feed_assay - tail_assay) / (concentrate_assay - tail_assay)
    conc_dry = feed_dry * conc_ratio
    tail_dry = feed_dry - conc_dry

    feed_metal = feed_dry * feed_assay / 100
    conc_metal = conc_dry * concentrate_assay / 100
    tail_metal = tail_dry * tail_assay / 100

    conc_dist = 100 * (conc_metal / feed_metal) if feed_metal != 0 else 0.0
    tail_dist = 100 - conc_dist

    streams = [
        ConcentrateStream(
            name="Feed",
            mass_tons=feed_dry,
            assays={element: feed_assay},
            element_masses={element: feed_metal},
            distributions={element: 100.0},
            ratio=None,
        ),
        ConcentrateStream(
            name="Concentrate",
            mass_tons=conc_dry,
            assays={element: concentrate_assay},
            element_masses={element: conc_metal},
            distributions={element: conc_dist},
            ratio=feed_dry / conc_dry if conc_dry != 0 else None,
        ),
        ConcentrateStream(
            name="Tail",
            mass_tons=tail_dry,
            assays={element: tail_assay},
            element_masses={element: tail_metal},
            distributions={element: tail_dist},
            ratio=None,
        ),
    ]

    return ConcentrateResult(streams=streams, feed_tons_dry=feed_dry)


def balance_2_concentrates(
    feed_tons: float,
    *,
    feed_humidity: float,
    elements: tuple[str, str],
    feed_assays: tuple[float, float],
    conc1_assays: tuple[float, float],
    conc2_assays: tuple[float, float],
    tail_assays: tuple[float, float],
) -> ConcentrateResult:
    """Metallurgical balance with two concentrates and two elements.

    Deprecated: use :func:`metalurgia.balance.n_product_balance` with two concentrates
    (decision record 023). This function emits a ``DeprecationWarning``.

    Solves the 3x3 system using linear algebra. All arguments except
    ``feed_tons`` are keyword-only to prevent transposed assay tuples.

    Args:
        feed_tons: Wet feed tons.
        feed_humidity: Feed humidity (%).
        elements: Names of the two elements (e.g. ('Cu', 'Pb')).
        feed_assays: Feed assays (element1, element2).
        conc1_assays: Concentrate 1 assays.
        conc2_assays: Concentrate 2 assays.
        tail_assays: Tail assays.

    Returns:
        ConcentrateResult with Feed, Conc1, Conc2, and Tail.
    """
    _warn("balance_2_concentrates")
    feed_dry = feed_tons * (100 - feed_humidity) / 100
    e1, e2 = elements

    # System of 3 equations (mass balance + 2 element balances):
    #   C1 + C2 + T = 1          (total mass fractions sum to 1)
    #   C1*a1_e1 + C2*a2_e1 + T*t_e1 = f_e1   (element 1 balance)
    #   C1*a1_e2 + C2*a2_e2 + T*t_e2 = f_e2   (element 2 balance)
    # Solving Ax = b gives the mass fractions [C1, C2, T].
    a = np.array(
        [
            [1, 1, 1],
            [conc1_assays[0], conc2_assays[0], tail_assays[0]],
            [conc1_assays[1], conc2_assays[1], tail_assays[1]],
        ]
    )
    b = np.array([1, feed_assays[0], feed_assays[1]])

    fractions = solve_linear_system(a, b)

    conc1_dry = fractions[0] * feed_dry
    conc2_dry = fractions[1] * feed_dry
    tail_dry = fractions[2] * feed_dry

    masses = [feed_dry, conc1_dry, conc2_dry, tail_dry]
    assay_values = [feed_assays, conc1_assays, conc2_assays, tail_assays]
    names = ["Feed", f"Concentrate {e1}", f"Concentrate {e2}", "Tail"]

    # Calculate element masses and distributions
    streams = []
    feed_metal_1 = feed_dry * feed_assays[0] / 100
    feed_metal_2 = feed_dry * feed_assays[1] / 100

    for i, (name, mass, assays) in enumerate(zip(names, masses, assay_values)):
        metal_1 = mass * assays[0] / 100
        metal_2 = mass * assays[1] / 100

        dist_1 = 100.0 if i == 0 else (metal_1 / feed_metal_1 * 100 if feed_metal_1 != 0 else 0.0)
        dist_2 = 100.0 if i == 0 else (metal_2 / feed_metal_2 * 100 if feed_metal_2 != 0 else 0.0)

        ratio = None
        if i in (1, 2):
            ratio = feed_dry / mass if mass != 0 else None

        streams.append(
            ConcentrateStream(
                name=name,
                mass_tons=mass,
                assays={e1: assays[0], e2: assays[1]},
                element_masses={e1: metal_1, e2: metal_2},
                distributions={e1: dist_1, e2: dist_2},
                ratio=ratio,
            )
        )

    return ConcentrateResult(streams=streams, feed_tons_dry=feed_dry)


def balance_3_concentrates(
    feed_tons: float,
    *,
    feed_humidity: float,
    elements: tuple[str, str, str],
    feed_assays: tuple[float, float, float],
    conc1_assays: tuple[float, float, float],
    conc2_assays: tuple[float, float, float],
    conc3_assays: tuple[float, float, float],
    tail_assays: tuple[float, float, float],
) -> ConcentrateResult:
    """Metallurgical balance with three concentrates and three elements.

    Deprecated: use :func:`metalurgia.balance.n_product_balance` with three concentrates
    (decision record 023). This function emits a ``DeprecationWarning``.

    Solves the 4x4 system using linear algebra. All arguments except
    ``feed_tons`` are keyword-only to prevent transposed assay tuples.

    Args:
        feed_tons: Wet feed tons.
        feed_humidity: Feed humidity (%).
        elements: Names of the three elements.
        feed_assays: Feed assays.
        conc1_assays: Concentrate 1 assays.
        conc2_assays: Concentrate 2 assays.
        conc3_assays: Concentrate 3 assays.
        tail_assays: Tail assays.

    Returns:
        ConcentrateResult with Feed, Conc1, Conc2, Conc3, and Tail.
    """
    _warn("balance_3_concentrates")
    feed_dry = feed_tons * (100 - feed_humidity) / 100
    e1, e2, e3 = elements

    # System of 4 equations (mass balance + 3 element balances):
    #   C1 + C2 + C3 + T = 1     (total mass fractions sum to 1)
    #   + one equation per element (assay balance)
    # Same approach as balance_2_concentrates, extended to 4x4.
    a = np.array(
        [
            [1, 1, 1, 1],
            [conc1_assays[0], conc2_assays[0], conc3_assays[0], tail_assays[0]],
            [conc1_assays[1], conc2_assays[1], conc3_assays[1], tail_assays[1]],
            [conc1_assays[2], conc2_assays[2], conc3_assays[2], tail_assays[2]],
        ]
    )
    b = np.array([1, feed_assays[0], feed_assays[1], feed_assays[2]])

    fractions = solve_linear_system(a, b)

    conc1_dry = fractions[0] * feed_dry
    conc2_dry = fractions[1] * feed_dry
    conc3_dry = fractions[2] * feed_dry
    tail_dry = fractions[3] * feed_dry

    masses = [feed_dry, conc1_dry, conc2_dry, conc3_dry, tail_dry]
    assay_values = [feed_assays, conc1_assays, conc2_assays, conc3_assays, tail_assays]
    names = ["Feed", f"Concentrate {e1}", f"Concentrate {e2}", f"Concentrate {e3}", "Tail"]

    feed_metals = [feed_dry * feed_assays[j] / 100 for j in range(3)]

    streams = []
    for i, (name, mass, assays) in enumerate(zip(names, masses, assay_values)):
        metals = {elements[j]: mass * assays[j] / 100 for j in range(3)}
        dists = {}
        for j in range(3):
            if i == 0:
                dists[elements[j]] = 100.0
            else:
                dists[elements[j]] = (
                    metals[elements[j]] / feed_metals[j] * 100 if feed_metals[j] != 0 else 0.0
                )

        ratio = None
        if 1 <= i <= 3:
            ratio = feed_dry / mass if mass != 0 else None

        streams.append(
            ConcentrateStream(
                name=name,
                mass_tons=mass,
                assays={elements[j]: assays[j] for j in range(3)},
                element_masses=metals,
                distributions=dists,
                ratio=ratio,
            )
        )

    return ConcentrateResult(streams=streams, feed_tons_dry=feed_dry)
