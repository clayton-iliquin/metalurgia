"""Tool functions of the MCP server, called in-process (decision 018)."""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

import pytest

from metalurgia.balance import Survey, analyze_survey, read_survey_csv, reconcile
from metalurgia.mcp import tools

EXAMPLES = Path(__file__).resolve().parents[2] / "examples" / "surveys"
CSV_DIR = EXAMPLES / "cyclone_survey"
XLSX = EXAMPLES / "cyclone_survey.xlsx"
JSON = EXAMPLES / "cyclone_survey.json"

METERS = {
    "schema_version": 1,
    "name": "meters",
    "solids_density_tm3": 2.7,
    "streams": [
        {"id": "f1", "solids_tph": {"value": 10, "sd": 1}},
        {"id": "f2", "solids_tph": {"value": 20, "sd": 1}},
        {"id": "q", "solids_tph": {"value": 33, "sd": 1}},
    ],
    "nodes": [{"id": "join", "inputs": ["f1", "f2"], "outputs": ["q"]}],
}


class TestReconcileSurvey:
    def test_example_template_matches_the_library(self) -> None:
        expected = reconcile(read_survey_csv(CSV_DIR)).to_dict()
        for path in (XLSX, CSV_DIR, JSON):
            out = tools.reconcile_survey(path=str(path))
            assert out["dof"] == expected["dof"] == 15
            assert out["global_test"] == expected["global_test"]
            assert "covariance" not in out
            flagged = [m["key"] for m in out["measurements"] if m["flagged"]]
            assert flagged == ["cf.retained_pct[7]", "cu.retained_pct[7]"]
            assert out["validity"]["ok"] is False
        json.dumps(out)  # plain JSON

    def test_inline_json_and_options(self) -> None:
        out = tools.reconcile_survey(survey=METERS, alpha=0.1, include_covariance=True)
        values = {m["key"]: m["reconciled"] for m in out["measurements"]}
        assert values["f1.solids_tph"] == pytest.approx(11.0)
        assert values["q.solids_tph"] == pytest.approx(32.0)
        assert out["dof"] == 1
        assert "covariance" in out
        json.dumps(out)

    def test_bounds_is_passed(self) -> None:
        a = tools.reconcile_survey(path=str(JSON), bounds=False)
        b = reconcile(Survey.from_dict(json.loads(JSON.read_text("utf-8"))), bounds=False)
        assert a == b.to_dict()


class TestAnalyzeSurvey:
    def test_example_and_inline(self) -> None:
        out = tools.analyze_survey(path=str(XLSX))
        assert out == analyze_survey(read_survey_csv(CSV_DIR)).to_dict()
        assert out["dof"] == 15
        small = tools.analyze_survey(survey=METERS)
        assert small["dof"] == 1
        assert set(small["redundant"]) == {"f1.solids_tph", "f2.solids_tph", "q.solids_tph"}


@pytest.mark.validity
class TestErrors:
    def test_exactly_one_input(self) -> None:
        with pytest.raises(ValueError, match="exactly one of survey"):
            tools.reconcile_survey()
        with pytest.raises(ValueError, match="exactly one of survey"):
            tools.analyze_survey(survey=METERS, path=str(JSON))

    def test_bad_paths(self, tmp_path: Path) -> None:
        with pytest.raises(ValueError, match="does not exist"):
            tools.reconcile_survey(path=str(tmp_path / "missing.xlsx"))
        other = tmp_path / "survey.txt"
        other.write_text("x", encoding="utf-8")
        with pytest.raises(ValueError, match="must be a .xlsx workbook"):
            tools.analyze_survey(path=str(other))
        bad = tmp_path / "bad.json"
        bad.write_text("{not json", encoding="utf-8")
        with pytest.raises(ValueError, match="not valid UTF-8 JSON"):
            tools.reconcile_survey(path=str(bad))
        bad.write_text("[1, 2]", encoding="utf-8")
        with pytest.raises(ValueError, match="must hold a JSON object"):
            tools.reconcile_survey(path=str(bad))
        with pytest.raises(ValueError, match="non-empty string"):
            tools.reconcile_survey(path=" ")
        with pytest.raises(ValueError, match="JSON object"):
            tools.reconcile_survey(survey=[1])  # type: ignore[arg-type]

    def test_bad_template_names_the_place(self, tmp_path: Path) -> None:
        folder = tmp_path / "survey"
        shutil.copytree(CSV_DIR, folder)
        path = folder / "measured.csv"
        text = path.read_text(encoding="utf-8")
        path.write_text(text.replace("62.1", "162.1", 1), encoding="utf-8")
        with pytest.raises(ValueError, match=r"measured\.csv.*streams\[0\]\.solids_pct"):
            tools.reconcile_survey(path=str(folder))
        openpyxl = pytest.importorskip("openpyxl")
        workbook = openpyxl.load_workbook(XLSX)
        workbook["measured"]["D3"] = "62,1"
        workbook.save(tmp_path / "bad.xlsx")
        with pytest.raises(ValueError, match=r"sheet 'measured', cell D3"):
            tools.analyze_survey(path=str(tmp_path / "bad.xlsx"))

    def test_corrupt_workbook_is_a_value_error(self, tmp_path: Path) -> None:
        pytest.importorskip("openpyxl")
        fake = tmp_path / "survey.xlsx"
        fake.write_text("SECRET-CONTENT,not a zip", encoding="utf-8")
        with pytest.raises(ValueError, match=r"survey\.xlsx.*\(BadZipFile\)") as info:
            tools.reconcile_survey(path=str(fake))
        assert "SECRET-CONTENT" not in str(info.value)

    @pytest.mark.parametrize(
        ("parts", "error"),
        [
            ({"notes.txt": "SECRET-CONTENT"}, "KeyError"),
            ({"[Content_Types].xml": "SECRET-CONTENT <<"}, "ParseError"),
        ],
    )
    def test_zip_that_is_not_a_workbook_is_a_value_error(
        self, parts: dict[str, str], error: str, tmp_path: Path
    ) -> None:
        pytest.importorskip("openpyxl")
        fake = tmp_path / "survey.xlsx"
        with zipfile.ZipFile(fake, "w") as archive:
            for name, text in parts.items():
                archive.writestr(name, text)
        with pytest.raises(ValueError, match=rf"survey\.xlsx.*\({error}\)") as info:
            tools.analyze_survey(path=str(fake))
        assert "SECRET-CONTENT" not in str(info.value)

    @pytest.mark.parametrize(
        ("kind", "target"),
        [("xlsx", "_xlsx_tables"), ("csv", "read_survey_csv"), ("json", None)],
    )
    def test_unreadable_file_is_a_value_error(
        self, kind: str, target: str | None, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        path = {"xlsx": tmp_path / "s.xlsx", "csv": tmp_path, "json": tmp_path / "s.json"}[kind]
        if kind != "csv":
            path.write_text("SECRET-CONTENT", encoding="utf-8")

        def locked(*args: object, **kwargs: object) -> None:
            raise PermissionError(13, "Permission denied", str(path))

        if target is None:
            monkeypatch.setattr(Path, "read_text", locked)
        else:
            monkeypatch.setattr(tools, target, locked)
        with pytest.raises(ValueError, match=r"\(PermissionError: Permission denied\)") as info:
            tools.analyze_survey(path=str(path))
        assert repr(str(path)) in str(info.value) and "SECRET-CONTENT" not in str(info.value)

    def test_invalid_workbook_and_encoding(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        exceptions = pytest.importorskip("openpyxl.utils.exceptions")

        def invalid(*args: object, **kwargs: object) -> None:
            raise exceptions.InvalidFileException("unsupported format")

        monkeypatch.setattr(tools, "_xlsx_tables", invalid)
        book = tmp_path / "s.xlsx"
        book.write_bytes(b"x")
        with pytest.raises(ValueError, match=r"\(InvalidFileException\); it must be a valid"):
            tools.reconcile_survey(path=str(book))
        latin = tmp_path / "s.json"
        latin.write_bytes(b'{"name": "\xe9"}')
        with pytest.raises(ValueError, match=r"\(UnicodeDecodeError\); it must be a UTF-8"):
            tools.reconcile_survey(path=str(latin))

    def test_key_error_while_building_is_not_a_file_error(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        # Only the workbook loading maps KeyError to "could not be read".
        def build(tables: object) -> None:
            raise KeyError("bug in the builder")

        monkeypatch.setattr(tools, "_xlsx_tables", lambda path: {})
        monkeypatch.setattr(tools, "_build", build)
        book = tmp_path / "s.xlsx"
        book.write_bytes(b"x")
        with pytest.raises(KeyError, match="bug in the builder"):
            tools.reconcile_survey(path=str(book))

    def test_bad_inline_json_names_the_field(self) -> None:
        survey = json.loads(json.dumps(METERS))
        del survey["streams"][0]["solids_tph"]["sd"]
        survey["streams"][0]["solids_tph"] = 10
        with pytest.raises(ValueError, match=r"streams\[0\]\.solids_tph"):
            tools.reconcile_survey(survey=survey)
        with pytest.raises(ValueError, match="alpha"):
            tools.reconcile_survey(survey=METERS, alpha=2.0)


class TestSurveyFormat:
    def test_describes_schema_and_template(self) -> None:
        out = tools.survey_format()
        json.dumps(out)
        assert out["json"]["schema_version"] == 1
        assert set(out["json"]["stream"]) >= {"solids_tph", "water_m3h", "retained_pct"}
        assert out["template"]["required"] == ["survey", "streams", "nodes", "measured"]
        assert "sd" in out["template"]["layout"]

    def test_descriptions_state_units_sd_and_issues(self) -> None:
        for text in (tools.RECONCILE_DESCRIPTION, tools.ANALYZE_DESCRIPTION):
            assert "t/h" in text and "m3/h" in text and "standard deviation" in text
        assert "poorly_determined" in tools.RECONCILE_DESCRIPTION
        assert "`validity.ok` false" in tools.RECONCILE_DESCRIPTION


def test_library_never_imports_the_sdk() -> None:
    code = (
        "import sys, metalurgia, metalurgia.balance, metalurgia.mcp.tools, "
        "metalurgia.mcp.server; print('mcp' in sys.modules)"
    )
    out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=True)
    assert out.stdout.strip() == "False"
