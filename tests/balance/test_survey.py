"""Survey data model (``metalurgia.balance.survey``), decision record 015, section 1."""

from __future__ import annotations

import copy
import json
from typing import Any

import pytest
from hypothesis import given
from hypothesis import strategies as st

from metalurgia.balance import (
    NAPIER1996_SIZING,
    Basis,
    Conservation,
    ErrorModel,
    Measurement,
    Survey,
    SurveyErrorModel,
    SurveyNode,
    SurveyStream,
)
from metalurgia.core import Assay, SizeSeries, Stream


def _base() -> dict[str, Any]:
    """A valid cyclone survey with sizes, one element and an error model."""
    return {
        "schema_version": 1,
        "name": "cyclone",
        "solids_density_tm3": 2.8,
        "sizes_um": [300, 150, 75],
        "elements": {"Cu": "%"},
        "error_model": {
            "retained_pct": {"preset": "napier1996_sizing"},
            "assays": {"Cu": {"abs": 0.01, "rel": 0.05}},
        },
        "streams": [
            {
                "id": "f",
                "name": "cyclone feed",
                "solids_tph": {"value": 100, "sd": 2},
                "solids_pct": {"value": 55, "sd": 1},
                "retained_pct": [10, 30, 30, 30],
                "assays": {"Cu": 0.8},
            },
            {
                "id": "u",
                "solids_pct": {"value": 70, "rel_sd": 0.01},
                "retained_pct": [15, 40, 30, 15],
                "assays": {"Cu": {"value": 0.9, "sd": 0.02}},
            },
            {
                "id": "o",
                "solids_pct": {"value": 41, "fixed": True},
                "retained_pct": [0, 10, 30, 60],
                "assays": {"Cu": None},
            },
        ],
        "nodes": [{"id": "cyc", "inputs": ["f"], "outputs": ["u", "o"]}],
    }


@pytest.mark.invariants
class TestInvariants:
    def test_round_trip_through_json(self) -> None:
        survey = Survey.from_dict(_base())
        again = Survey.from_dict(json.loads(json.dumps(survey.to_dict())))
        assert again == survey
        assert again.to_dict() == survey.to_dict()

    def test_measured_values_resolve_every_sd(self) -> None:
        survey = Survey.from_dict(_base())
        values = {m.key: m for m in survey.measured_values()}
        assert values["f.solids_tph"].sd == 2 and values["f.solids_tph"].sd_source == "given"
        assert values["u.solids_pct"].sd == pytest.approx(0.7)
        assert values["o.solids_pct"].fixed and values["o.solids_pct"].sd == 0
        # NAPIER1996 Table 5.6: 10 % retained -> 1.0, 0 % -> 0.1.
        assert values["f.retained_pct[0]"].sd == pytest.approx(1.0)
        assert values["o.retained_pct[0]"].sd == pytest.approx(0.1)
        assert values["f.assays.Cu"].sd == pytest.approx(0.01 + 0.05 * 0.8)
        assert values["f.assays.Cu"].sd_source == "error_model"
        assert "o.assays.Cu" not in values
        assert values["u.retained_pct[2]"].index == 2
        assert values["f.assays.Cu"].element == "Cu"

    @given(x=st.floats(min_value=0, max_value=100))
    def test_napier1996_sizing_matches_the_table_rule(self, x: float) -> None:
        # NAPIER1996 Table 5.6 (p. 127): 1 % above 9 % retained, else 0.1 + x/10.
        expected = 1.0 if x > 9 else 0.1 + x / 10
        assert NAPIER1996_SIZING.sd(x) == pytest.approx(expected, rel=1e-12)

    def test_passing_basis_becomes_retained(self) -> None:
        data = _base()
        data["psd_basis"] = "passing"
        for s, passing in zip(data["streams"], ([90, 60, 30], [85, 45, 15], [100, 90, 60])):
            del s["retained_pct"]
            s["passing_pct"] = passing
        survey = Survey.from_dict(data)
        assert [m.value for m in survey.stream("f").retained_pct or ()] == [10, 30, 30, 30]
        assert survey.to_dict()["psd_basis"] == "retained"

    def test_from_streams_is_noise_free(self) -> None:
        series = SizeSeries(sizes_um=[300, 150])
        feed = Stream(
            size_series=series,
            solids_tph=[10, 40, 50],
            water_m3h=80,
            solids_density_tm3=2.7,
            assays={"Au": Assay(unit="g/t", values=[2, 1, 0.5])},
        )
        water = Stream(
            size_series=series, solids_tph=[0, 0, 0], water_m3h=20, solids_density_tm3=2.7
        )
        heavy = feed.scaled(factor=0.5)
        heavy = Stream(
            size_series=series,
            solids_tph=heavy.solids_tph,
            water_m3h=heavy.water_m3h,
            solids_density_tm3=4.0,
            assays=heavy.assays,
        )
        survey = Survey.from_streams(
            streams={"feed": feed, "water": water, "heavy": heavy},
            nodes=[SurveyNode(id="n", inputs=("feed", "water"), outputs=("heavy",))],
            error_model=SurveyErrorModel(
                solids_tph=ErrorModel(rel=0.02),
                water_m3h=ErrorModel(abs=0.5),
                solids_pct=ErrorModel(abs=1),
                retained_pct=NAPIER1996_SIZING,
                assays={"Au": ErrorModel(rel=0.05)},
            ),
            fixed=("feed.solids_tph",),
        )
        assert survey.stream("water").kind == "water"
        assert survey.stream("heavy").solids_density_tm3 == 4.0
        assert survey.elements == {"Au": "g/t"}
        values = {m.key: m for m in survey.measured_values()}
        assert values["feed.solids_tph"].fixed
        assert values["feed.assays.Au"].value == pytest.approx(feed.assay("Au"))
        assert values["feed.retained_pct[1]"].value == pytest.approx(40.0)
        assert survey.density("heavy") == 4.0 and survey.density("feed") == 2.7
        only = Survey.from_streams(
            streams={"feed": feed, "heavy": heavy},
            nodes=[SurveyNode(id="n", inputs=("feed",), outputs=("heavy",))],
            error_model=SurveyErrorModel(solids_pct=ErrorModel(abs=1)),
            measure=("solids_pct",),
            basis=Basis(stream="feed", solids_tph=100),
        )
        assert only.sizes_um is None and only.n_classes == 0 and not only.elements


@pytest.mark.reference
class TestReference:
    def test_napier1996_table_5_6_sizing_errors(self) -> None:
        # NAPIER1996 Table 5.6 (p. 127), tabulated absolute sd of % retained in a sqrt(2)
        # size fraction: 0.1 -> 0.11, 0.5 -> 0.15, 1 -> 0.2, 5 -> 0.6, 10, 20, 50 -> 1.0.
        table = {0.1: 0.11, 0.5: 0.15, 1.0: 0.2, 5.0: 0.6, 10.0: 1.0, 20.0: 1.0, 50.0: 1.0}
        for retained, sd in table.items():
            assert NAPIER1996_SIZING.sd(retained) == pytest.approx(sd, abs=5e-3)


def _mutate(path: list[Any], value: Any) -> dict[str, Any]:
    data = copy.deepcopy(_base())
    target: Any = data
    for key in path[:-1]:
        target = target[key]
    if value is _DELETE:
        del target[path[-1]]
    else:
        target[path[-1]] = value
    return data


_DELETE = object()


@pytest.mark.validity
class TestValidity:
    @pytest.mark.parametrize(
        ("path", "value", "message"),
        [
            (["schema_version"], 2, "schema_version must be 1"),
            (["extra"], 1, "survey has unknown keys"),
            (["name"], 3, "name must be a string"),
            (["solids_density_tm3"], 0, "solids_density_tm3 must be > 0"),
            (["sizes_um"], [75, 150], "sizes_um: "),
            (["sizes_um"], "75", "sizes_um must be a list"),
            (["psd_basis"], "cumulative", "psd_basis must be"),
            (["elements"], {"Cu": "kg"}, r"elements.Cu must be one of"),
            (["elements"], {"C.u": "%"}, "elements: names"),
            (["elements"], [], "elements must be a mapping"),
            (["streams"], {}, "streams must be a list"),
            (["nodes"], "cyc", "nodes must be a list"),
            (["streams", 0, "id"], "f.1", r"streams\[0\].id must be 1-64"),
            (["streams", 1, "id"], "f", r"streams\[1\].id 'f' is repeated"),
            (["streams", 0, "colour"], 1, r"streams\[0\] has unknown keys"),
            (["streams", 0, "name"], 1, r"streams\[0\].name must be a string"),
            (["streams", 0, "kind"], "gas", r"streams\[0\].kind must be"),
            (["streams", 0, "solids_density_tm3"], -1, r"streams\[0\].solids_density_tm3"),
            (
                ["streams", 0, "solids_tph"],
                {"value": -1, "sd": 1},
                r"streams\[0\].solids_tph must be >= 0",
            ),
            (
                ["streams", 0, "solids_tph"],
                {"value": 1, "sd": -1},
                r"streams\[0\].solids_tph.sd must be > 0",
            ),
            (["streams", 0, "solids_tph"], {"value": 1, "sd": 1, "fixed": True}, "give one of sd"),
            (
                ["streams", 0, "solids_tph"],
                {"value": 1, "fixed": 1},
                r"solids_tph.fixed must be true",
            ),
            (["streams", 0, "solids_tph"], {"value": 0, "rel_sd": 0.1}, "rel_sd gives sd 0"),
            (["streams", 0, "solids_tph"], {"sd": 1}, "missing keys"),
            (["streams", 0, "solids_tph"], "x", r"streams\[0\].solids_tph must be a number"),
            (
                ["streams", 0, "solids_tph"],
                100,
                r"streams\[0\].solids_tph has no sd and error_model has no entry 'solids_tph'",
            ),
            (
                ["streams", 0, "solids_pct"],
                {"value": 120, "sd": 1},
                r"solids_pct must be in \[0, 100\]",
            ),
            (["streams", 0, "retained_pct"], [10, 30, 60], "must have 4 values"),
            (["streams", 0, "retained_pct"], [0.1, 0.3, 0.3, 0.3], "fractions instead of %"),
            (["streams", 0, "retained_pct"], [10, 30, 30, 130], r"retained_pct\[3\] must be in"),
            (["streams", 0, "retained_pct"], "10", "retained_pct must be a list"),
            (
                ["streams", 0, "retained_pct", 1],
                {"value": 30, "sd": -1},
                r"retained_pct\[1\].sd must be > 0",
            ),
            (["streams", 0, "passing_pct"], [90, 60, 30], "passing_pct needs psd_basis 'passing'"),
            (["streams", 0, "assays"], {"Zn": 1.0}, r"assays.Zn: element not declared"),
            (["streams", 0, "assays"], {"Cu": 120.0}, r"assays.Cu must be in \[0, 100\]"),
            (["streams", 0, "assays"], [1], "assays must be a mapping"),
            (["streams", 2, "solids_pct"], 41, r"streams\[2\].solids_pct has no sd"),
            (["streams"], [{"id": "f"}], "at least 2 streams"),
            (["nodes"], [], "at least 1 node"),
            (["nodes", 0, "id"], "a b", r"nodes\[0\].id must be"),
            (["nodes", 0, "inputs"], [], r"nodes\[0\].inputs must be a non-empty list"),
            (["nodes", 0, "outputs"], ["u", "x"], r"nodes\[0\].outputs\[1\] 'x' is not a stream"),
            (["nodes", 0, "outputs"], ["u", "f"], "both an input and an output"),
            (["nodes", 0, "outputs"], ["u"], r"streams \['o'\] are not attached"),
            (["nodes", 0, "conserve"], {"sizes": True, "solids": False}, "sizes requires solids"),
            (["nodes", 0, "conserve"], {"water": "yes"}, "water must be true or false"),
            (["nodes", 0, "conserve"], {"elements": "Cu"}, "elements must be 'all' or a list"),
            (["nodes", 0, "conserve"], {"elements": ["Zn"]}, "conserve.elements: 'Zn'"),
            (["nodes", 0, "conserve"], {"heat": True}, "conserve has unknown keys"),
            (
                ["error_model", "solids_pct"],
                {"abs": 0, "rel": 0},
                r"error_model.solids_pct: abs \+ rel",
            ),
            (["error_model", "solids_pct"], {"abs": -1, "rel": 1}, "abs and rel must be >= 0"),
            (["error_model", "solids_pct"], {"abs": 1, "cap": 0}, "cap must be > 0"),
            (["error_model", "solids_pct"], {"preset": "napier1996_sizing"}, "is for % retained"),
            (["error_model", "retained_pct"], {"preset": "whiten"}, "preset must be one of"),
            (["error_model", "assays"], [1], "error_model.assays must be a mapping"),
            (["error_model", "assays", "Cu"], {"abs": 0, "rel": 0.1}, "gives sd 0 for the value 0"),
            (["error_model", "flows"], {"abs": 1}, "error_model has unknown keys"),
            (["basis"], {"stream": "u", "solids_tph": 10}, None),
            (["basis"], {"stream": "f", "solids_tph": 10}, "has a measured solids_tph"),
            (["basis"], {"stream": "x", "solids_tph": 10}, "basis.stream 'x' is not a stream"),
            (["basis"], {"stream": "u", "solids_tph": -10}, "basis.solids_tph must be > 0"),
            (["basis"], {"stream": "u"}, "basis is missing keys"),
        ],
    )
    def test_invalid_surveys_name_the_field(
        self, path: list[Any], value: Any, message: str | None
    ) -> None:
        data = _mutate(path, value)
        if path[:3] == ["error_model", "assays", "Cu"]:
            data["streams"][1]["assays"]["Cu"] = 0.0  # a measured 0 with a relative model
            data["streams"][1]["assays"]["Cu"] = 0
        if message is None:
            assert Survey.from_dict(data).basis == Basis(stream="u", solids_tph=10)
            return
        with pytest.raises(ValueError, match=message):
            Survey.from_dict(data)

    def test_missing_basis_and_water_streams(self) -> None:
        data = _base()
        del data["streams"][0]["solids_tph"]
        with pytest.raises(ValueError, match="basis is required: no solids or water flow"):
            Survey.from_dict(data)
        data["streams"].append({"id": "w", "kind": "water", "water_m3h": {"value": 5, "sd": 1}})
        data["nodes"][0]["inputs"] = ["f", "w"]
        assert Survey.from_dict(data).stream("w").kind == "water"
        data["basis"] = {"stream": "w", "solids_tph": 10}
        with pytest.raises(ValueError, match="'w' is a water stream"):
            Survey.from_dict(data)
        del data["basis"]
        data["streams"][-1]["solids_pct"] = {"value": 1, "sd": 1}
        with pytest.raises(ValueError, match=r"streams\[3\].solids_pct must not be measured"):
            Survey.from_dict(data)

    def test_stream_belongs_to_one_node_per_side(self) -> None:
        data = _base()
        data["nodes"].append({"id": "n2", "inputs": ["u"], "outputs": ["o"]})
        with pytest.raises(ValueError, match=r"nodes\[1\].outputs\[0\] 'o' is already an output"):
            Survey.from_dict(data)
        data["nodes"][1] = {"id": "n2", "inputs": ["u"], "outputs": ["x"]}
        with pytest.raises(ValueError, match="'x' is not a stream"):
            Survey.from_dict(data)
        data["nodes"][1] = {"id": "cyc", "inputs": ["u"], "outputs": ["f"]}
        with pytest.raises(ValueError, match=r"nodes\[1\].id 'cyc' is repeated"):
            Survey.from_dict(data)

    def test_passing_input_checks(self) -> None:
        data = _base()
        data["psd_basis"] = "passing"
        with pytest.raises(ValueError, match="retained_pct needs psd_basis 'retained'"):
            Survey.from_dict(data)
        for s in data["streams"]:
            del s["retained_pct"]
        data["streams"][0]["passing_pct"] = [90, 95, 30]
        with pytest.raises(ValueError, match=r"passing_pct\[1\] must not exceed"):
            Survey.from_dict(data)
        data["streams"][0]["passing_pct"] = [90, 60, 130]
        with pytest.raises(ValueError, match=r"passing_pct\[2\] must be in"):
            Survey.from_dict(data)
        data["streams"][0]["passing_pct"] = 3
        with pytest.raises(ValueError, match="passing_pct must be a list"):
            Survey.from_dict(data)

    def test_direct_construction_checks(self) -> None:
        with pytest.raises(ValueError, match="sd must not be given for a fixed"):
            Measurement(value=1, sd=1, fixed=True)
        with pytest.raises(ValueError, match="fixed must be true or false"):
            Measurement(value=1, fixed=1)  # type: ignore[arg-type]
        with pytest.raises(ValueError, match="retained_pct and assays must not"):
            SurveyStream(id="w", kind="water", assays={"Cu": Measurement(value=1)})
        with pytest.raises(ValueError, match="conserve must be a Conservation"):
            SurveyNode(id="n", inputs=("a",), outputs=("b",), conserve={})  # type: ignore[arg-type]
        with pytest.raises(ValueError, match="error_model.solids_tph must be an ErrorModel"):
            SurveyErrorModel(solids_tph=1)  # type: ignore[arg-type]
        with pytest.raises(ValueError, match="error_model.assays.Cu must be an ErrorModel"):
            SurveyErrorModel(assays={"Cu": NAPIER1996_SIZING})
        with pytest.raises(ValueError, match="error_model.assays must be a mapping"):
            SurveyErrorModel(assays=[1])  # type: ignore[arg-type]
        survey = Survey.from_dict(_base())
        with pytest.raises(ValueError, match="streams must hold at least 2"):
            Survey(name="x", solids_density_tm3=2.7, streams=survey.streams[:1], nodes=())
        with pytest.raises(ValueError, match=r"streams\[0\] must be a SurveyStream"):
            Survey(name="x", solids_density_tm3=2.7, streams=(1, 2), nodes=())  # type: ignore[arg-type]
        with pytest.raises(ValueError, match=r"nodes\[0\] must be a SurveyNode"):
            Survey(
                name="x",
                solids_density_tm3=2.7,
                streams=survey.streams,
                nodes=(1,),
                sizes_um=survey.sizes_um,
                elements=survey.elements,
            )  # type: ignore[arg-type]
        with pytest.raises(ValueError, match="error_model must be a SurveyErrorModel"):
            Survey(
                name="x",
                solids_density_tm3=2.7,
                streams=survey.streams,
                nodes=survey.nodes,
                error_model={},  # type: ignore[arg-type]
            )
        with pytest.raises(ValueError, match="node 'x' is not a node"):
            survey.node("x")
        assert survey.node("cyc").conserve == Conservation()
        assert (survey == 1) is False
        assert (survey.stream("f") == 1) is False
        assert (survey.error_model == 1) is False
        assert survey.size_series == SizeSeries(sizes_um=[300, 150, 75])

    def test_from_streams_checks(self) -> None:
        series = SizeSeries(sizes_um=[100])
        a = Stream(size_series=series, solids_tph=[1, 1], water_m3h=1, solids_density_tm3=2.7)
        b = Stream(
            size_series=SizeSeries(sizes_um=[50]),
            solids_tph=[1, 1],
            water_m3h=1,
            solids_density_tm3=2.7,
        )
        node = [SurveyNode(id="n", inputs=("a",), outputs=("b",))]
        em = SurveyErrorModel(solids_tph=ErrorModel(rel=0.1))
        with pytest.raises(ValueError, match="non-empty mapping"):
            Survey.from_streams(streams={}, nodes=node, error_model=em)
        with pytest.raises(ValueError, match="measure has unknown"):
            Survey.from_streams(
                streams={"a": a, "b": a}, nodes=node, error_model=em, measure=("x",)
            )
        with pytest.raises(ValueError, match="different size_series"):
            Survey.from_streams(streams={"a": a, "b": b}, nodes=node, error_model=em)
        c = Stream(
            size_series=series,
            solids_tph=[1, 1],
            water_m3h=1,
            solids_density_tm3=2.7,
            assays={"Cu": Assay(unit="%", values=[1, 1])},
        )
        d = Stream(
            size_series=series,
            solids_tph=[1, 1],
            water_m3h=1,
            solids_density_tm3=2.7,
            assays={"Cu": Assay(unit="ppm", values=[1, 1])},
        )
        with pytest.raises(ValueError, match="another unit"):
            Survey.from_streams(streams={"a": c, "b": d}, nodes=node, error_model=em)
