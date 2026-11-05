"""Hypothesis strategies shared by more than one test module (ROADMAP 6.2).

The balance generators build exactly consistent circuits from :class:`Stream`
operations (``split_by_partition``, ``mix``): a single node with two to four products,
two nodes in series, and a closed grinding circuit (sump, cyclone, mill) with recycle
and water additions. Each returns the streams by id and the survey nodes.
"""

from __future__ import annotations

from typing import Any

import numpy as np
from hypothesis import strategies as st

from metalurgia.balance import (
    NAPIER1996_SIZING,
    ErrorModel,
    Survey,
    SurveyErrorModel,
    SurveyNode,
)
from metalurgia.balance.survey import Conservation
from metalurgia.core import Assay, SizeSeries, Stream, mix

BALANCE_SERIES = SizeSeries.sqrt2(top_um=850, n_sieves=7)
BALANCE_N = BALANCE_SERIES.n_classes

#: An error model covering every quantity the generators measure.
BALANCE_ERRORS = SurveyErrorModel(
    solids_tph=ErrorModel(rel=0.02),
    water_m3h=ErrorModel(abs=0.5, rel=0.02),
    solids_pct=ErrorModel(abs=1.0),
    retained_pct=NAPIER1996_SIZING,
    assays={"Cu": ErrorModel(abs=0.01, rel=0.05)},
)

Circuit = tuple[dict[str, Stream], list[SurveyNode]]


@st.composite
def balance_feeds(draw: Any, *, assays: bool = True) -> Stream:
    """A feed with solids in every class, some water and (optionally) a Cu assay."""
    shares = draw(st.lists(st.floats(0.5, 10), min_size=BALANCE_N, max_size=BALANCE_N))
    total = draw(st.floats(10, 500))
    solids = total * np.array(shares) / sum(shares)
    cu = draw(st.lists(st.floats(0.1, 5), min_size=BALANCE_N, max_size=BALANCE_N))
    return Stream(
        size_series=BALANCE_SERIES,
        solids_tph=solids,
        water_m3h=draw(st.floats(0.3, 2.0)) * total,
        solids_density_tm3=2.7,
        assays={"Cu": Assay(unit="%", values=cu)} if assays else {},
    )


def _partition(draw: Any) -> np.ndarray:
    return np.array(draw(st.lists(st.floats(0.05, 0.95), min_size=BALANCE_N, max_size=BALANCE_N)))


@st.composite
def single_nodes(draw: Any) -> Circuit:
    """One node: a feed split into 2 to 4 products by successive partitions."""
    feed = draw(balance_feeds())
    k = draw(st.integers(2, 4))
    streams = {"feed": feed}
    rest = feed
    outputs = []
    for i in range(k - 1):
        split = rest.split_by_partition(
            partition_frac=_partition(draw), water_frac=draw(st.floats(0.1, 0.9))
        )
        streams[f"p{i}"] = split.first
        outputs.append(f"p{i}")
        rest = split.second
    streams[f"p{k - 1}"] = rest
    outputs.append(f"p{k - 1}")
    return streams, [SurveyNode(id="node", inputs=("feed",), outputs=tuple(outputs))]


@st.composite
def series_nodes(draw: Any) -> Circuit:
    """Two nodes in series: feed -> a + b, b -> c + d."""
    feed = draw(balance_feeds())
    s1 = feed.split_by_partition(
        partition_frac=_partition(draw), water_frac=draw(st.floats(0.1, 0.9))
    )
    s2 = s1.second.split_by_partition(
        partition_frac=_partition(draw), water_frac=draw(st.floats(0.1, 0.9))
    )
    streams = {"feed": feed, "a": s1.first, "b": s1.second, "c": s2.first, "d": s2.second}
    nodes = [
        SurveyNode(id="first", inputs=("feed",), outputs=("a", "b")),
        SurveyNode(id="second", inputs=("b",), outputs=("c", "d")),
    ]
    return streams, nodes


@st.composite
def grinding_circuits(draw: Any) -> Circuit:
    """Reverse closed circuit: fresh feed and mill discharge to a sump with water, the
    cyclone splits the sump discharge, the underflow is ground (with water) back.

    Steady state: the mill discharge carries the underflow solids,
    ``T = Σ p_k FF_k / (1 − Σ p_k m_k)`` for a discharge size shape ``m``.
    """
    ff = draw(balance_feeds(assays=False))
    shape = np.array(draw(st.lists(st.floats(0.5, 10), min_size=BALANCE_N, max_size=BALANCE_N)))
    shape = shape / shape.sum()
    p = _partition(draw)
    total_md = float(p @ ff.solids_tph) / (1.0 - float(p @ shape))
    rf = draw(st.floats(0.1, 0.5))
    mill_water = draw(st.floats(0.0, 0.5)) * total_md
    sump_water = draw(st.floats(0.05, 1.0)) * ff.total_solids_tph
    cf_water = (ff.water_m3h + mill_water + sump_water) / (1.0 - rf)
    md_solids = total_md * shape
    cf = Stream(
        size_series=BALANCE_SERIES,
        solids_tph=ff.solids_tph + md_solids,
        water_m3h=cf_water,
        solids_density_tm3=2.7,
    )
    split = cf.split_by_partition(partition_frac=p, water_frac=rf)
    uf, of = split.first, split.second
    md = Stream(
        size_series=BALANCE_SERIES,
        solids_tph=md_solids * (uf.total_solids_tph / total_md),
        water_m3h=uf.water_m3h + mill_water,
        solids_density_tm3=2.7,
    )
    zero = np.zeros(BALANCE_N)
    water = lambda w: Stream(  # noqa: E731
        size_series=BALANCE_SERIES, solids_tph=zero, water_m3h=w, solids_density_tm3=2.7
    )
    streams = {
        "ff": ff,
        "md": md,
        "sw": water(sump_water),
        "cf": cf,
        "uf": uf,
        "of": of,
        "mw": water(mill_water),
    }
    assert mix(streams=[ff, md, water(sump_water)]).isclose(cf, rel_tol=1e-9, abs_tol=1e-9)
    nodes = [
        SurveyNode(id="sump", inputs=("ff", "md", "sw"), outputs=("cf",)),
        SurveyNode(id="cyclone", inputs=("cf",), outputs=("uf", "of")),
        SurveyNode(
            id="mill",
            inputs=("uf", "mw"),
            outputs=("md",),
            conserve=Conservation(sizes=False, elements=()),
        ),
    ]
    return streams, nodes


def circuits() -> st.SearchStrategy[Circuit]:
    """Any of the three circuit families."""
    return st.one_of(single_nodes(), series_nodes(), grinding_circuits())


def noisy(survey: Survey, seed: int, scale: float = 1.0) -> Survey:
    """``survey`` with every non-fixed measurement moved by ``scale`` standard deviations
    of seeded normal noise, kept in its physical domain; the sd are made explicit."""
    rng = np.random.default_rng(seed)
    data = survey.to_dict()
    sds = {m.key: m for m in survey.measured_values()}
    for s in data["streams"]:
        sid = s["id"]

        def move(value: Any, key: str, upper: float) -> Any:
            m = sds[key]
            if m.fixed:
                return value
            new = float(np.clip(m.value + scale * m.sd * rng.standard_normal(), 0.0, upper))
            return {"value": new, "sd": m.sd}

        for q in ("solids_tph", "water_m3h", "solids_pct"):
            if q in s:
                s[q] = move(s[q], f"{sid}.{q}", 100.0 if q == "solids_pct" else np.inf)
        if "retained_pct" in s:
            s["retained_pct"] = [
                move(v, f"{sid}.retained_pct[{k}]", 100.0) for k, v in enumerate(s["retained_pct"])
            ]
        for e in list(s.get("assays", {})):
            s["assays"][e] = move(s["assays"][e], f"{sid}.assays.{e}", 100.0)
    return Survey.from_dict(data)
