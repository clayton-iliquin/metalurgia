"""Survey templates (``metalurgia.balance.template``), decision record 017."""

from __future__ import annotations

import json
import re
import shutil
import sys
from pathlib import Path

import pytest

from metalurgia._optional import install_hint
from metalurgia.balance import Survey, read_survey_csv, read_survey_xlsx

EXAMPLES = Path(__file__).resolve().parents[2] / "examples" / "surveys"
CSV_DIR = EXAMPLES / "cyclone_survey"
XLSX = EXAMPLES / "cyclone_survey.xlsx"
JSON = EXAMPLES / "cyclone_survey.json"


def copy_csv(tmp_path: Path) -> Path:
    target = tmp_path / "survey"
    shutil.copytree(CSV_DIR, target)
    return target


def edit(folder: Path, name: str, old: str, new: str) -> None:
    path = folder / f"{name}.csv"
    text = path.read_text(encoding="utf-8")
    assert old in text, (name, old)
    path.write_text(text.replace(old, new, 1), encoding="utf-8")


def edit_xlsx(tmp_path: Path, sheet: str, cell: str, value: object) -> Path:
    import openpyxl

    target = tmp_path / "survey.xlsx"
    workbook = openpyxl.load_workbook(XLSX)
    workbook[sheet][cell] = value
    workbook.save(target)
    return target


@pytest.mark.invariants
class TestInvariants:
    def test_csv_xlsx_and_json_twins_agree(self) -> None:
        twin = Survey.from_dict(json.loads(JSON.read_text(encoding="utf-8")))
        assert read_survey_csv(CSV_DIR) == twin
        assert read_survey_xlsx(XLSX) == twin
        assert twin.stream("cf").name == "cyclone feed"
        assert twin.n_classes == 12 and twin.elements == {"Cu": "%"}

    def test_passing_basis_and_optional_tables(self, tmp_path: Path) -> None:
        folder = copy_csv(tmp_path)
        (folder / "sd.csv").unlink()
        (folder / "error_model.csv").write_text(
            "quantity,abs,rel,cap,preset\n"
            "solids_tph,,0.02,,\nsolids_pct,1,,,\nretained_pct,,,,napier1996_sizing\n"
            "assay:Cu,0.005,0.05,,\n",
            encoding="utf-8",
        )
        survey = read_survey_csv(folder)
        assert survey.stream("cf").solids_pct is not None
        assert survey.stream("cf").solids_pct.sd is None  # from the error model
        lines = (folder / "measured.csv").read_text(encoding="utf-8").splitlines()
        head, rest = lines[:4], lines[4:]
        passing = []
        cumulative = {k: 100.0 for k in range(3)}
        for line in rest[:-1]:
            parts = line.split(",")
            values = []
            for k in range(3):
                cumulative[k] -= float(parts[3 + k])
                values.append(f"{max(cumulative[k], 0.0):.4f}")
            passing.append(",".join(["passing_pct", parts[1], "%", *values]))
        (folder / "measured.csv").write_text("\n".join(head + passing) + "\n", encoding="utf-8")
        edit(folder, "survey", "psd_basis,retained", "psd_basis,passing")
        passing_survey = read_survey_csv(folder)
        retained = passing_survey.stream("cf").retained_pct
        assert retained is not None and len(retained) == 12


@pytest.mark.validity
class TestValidity:
    @pytest.mark.parametrize(
        ("table", "old", "new", "message"),
        [
            (
                "measured",
                "solids_pct,,%,62.1",
                'solids_pct,,%,"62,1"',
                r"file measured.csv, row 3, column 'cf': '62,1' is not a number \(use '.'",
            ),
            (
                "measured",
                "solids_pct,,%,62.1",
                "solids_pct,,%,120",
                r"file measured.csv, row 3, column 'cf': streams\[0\].solids_pct must be in",
            ),
            (
                "measured",
                "solids_pct,,%",
                "solids_pct,,kg",
                r"file measured.csv, row 3, column 'unit': unit of solids_pct must be %",
            ),
            ("measured", "assay:Cu,,%", "assay:Cu,,g/t", "unit of Cu must be %"),
            ("measured", "assay:Cu", "assay:Zn", "element 'Zn' is not in the elements table"),
            ("measured", "solids_tph,,t/h", "tonnage,,t/h", "unknown quantity 'tonnage'"),
            (
                "measured",
                "retained_pct,834",
                "retained_pct,1500",
                r"row 6, column 'size_um': sizes must decrease",
            ),
            ("measured", "retained_pct,834", "retained_pct,1180", "sizes must decrease"),
            (
                "measured",
                "retained_pct,pan",
                "retained_pct,20",
                "needs a last row with size_um = pan",
            ),
            (
                "measured",
                "retained_pct,1180",
                "passing_pct,1180",
                "passing_pct rows need psd_basis = passing",
            ),
            ("measured", ",cf,cu,co", ",cf,cu,xx", r"row 1, column 6: 'xx' is not a stream"),
            ("measured", ",cf,cu,co", ",cf,cu,cu", "the column 'cu' is repeated"),
            ("measured", "retained_pct,1180,%,0.8", "retained_pct,1180,%,x", "'x' is not a number"),
            (
                "sd",
                "solids_pct,,%,1.0",
                "solids_pct,,%,-1",
                r"file sd.csv, row 3, column 'cf': sd must be > 0",
            ),
            ("sd", "solids_pct,,%,1.0", "solids_pct,,%,abc", "'abc' is not a number"),
            ("survey", "name,Synthetic cyclone survey", "colour,red", r"unknown keys \['colour'\]"),
            (
                "survey",
                "solids_density_tm3,2.8",
                "solids_density_tm3,",
                "the key 'solids_density_tm3' needs a value",
            ),
            (
                "survey",
                "solids_density_tm3,2.8",
                "solids_density_tm3,-2",
                r"file survey.csv, row 3, column 'value': solids_density_tm3 must be > 0",
            ),
            (
                "survey",
                "psd_basis,retained",
                "psd_basis,cumulative",
                "psd_basis must be retained or passing",
            ),
            (
                "survey",
                "psd_basis,retained",
                "basis_stream,cu",
                "basis_stream needs basis_solids_tph",
            ),
            (
                "streams",
                "cu,cyclone underflow,slurry",
                "cu,cyclone underflow,gas",
                r"file streams.csv, row 3, column 'kind': streams\[1\].kind must be",
            ),
            ("streams", "id,name", "ident,name", "missing column 'id'"),
            (
                "streams",
                "co,cyclone overflow",
                "c.o,cyclone overflow",
                r"file streams.csv, row 4, column 'id': stream id must be 1-64",
            ),
            (
                "nodes",
                "cyclone,cf,cu;co,TRUE",
                "cyclone,cf,cu;co,maybe",
                r"file nodes.csv, row 2, column 'solids': expected TRUE or FALSE",
            ),
            (
                "nodes",
                "cyclone,cf,cu;co",
                "cyclone,cf,cu;xx",
                r"file nodes.csv, row 2, column 'outputs': nodes\[0\].outputs\[1\] 'xx'",
            ),
            ("nodes", "cyclone,cf,cu;co", "cyclone,,cu;co", "expected stream ids separated by ';'"),
            ("nodes", "TRUE,all", "TRUE,Zn", r"nodes\[0\].conserve.elements: 'Zn'"),
            ("error_model", "assay:Cu,0.005", "assay:Cu,x", "'x' is not a number"),
            (
                "error_model",
                "retained_pct,,,,napier1996_sizing",
                "retained_pct,,,,whiten",
                r"error_model.csv, row 2, column 'quantity': error_model.retained_pct.preset",
            ),
            ("error_model", "assay:Cu,0.005", "density,0.005", "unknown quantity 'density'"),
        ],
    )
    def test_csv_errors_point_to_the_file_row_and_column(
        self, tmp_path: Path, table: str, old: str, new: str, message: str
    ) -> None:
        folder = copy_csv(tmp_path)
        edit(folder, table, old, new)
        with pytest.raises(ValueError, match=message):
            read_survey_csv(folder)

    @pytest.mark.parametrize(
        ("sd_text", "message"),
        [
            # A typo in the size: the sd would be silently ignored.
            (
                "retained_pct,105,%,0.3,0.3,0.3",
                r"file sd.csv, row 4, column 'cf': the sd row retained_pct 105.0 has no "
                r"matching row \(quantity and size_um\) in file measured.csv",
            ),
            # A typo in the quantity.
            ("retained,104,%,0.3,0.3,0.3", "the sd row retained 104.0 has no matching row"),
            ("solid_pct,,%,1,1,1", "the sd row solid_pct has no matching row"),
            # An sd next to a blank measurement.
            (
                "solids_tph,,t/h,8.0,7.0,",
                r"file sd.csv, row 3, column 'cu': an sd is given for 'cu' but its solids_tph "
                "is blank",
            ),
        ],
    )
    def test_every_sd_cell_matches_a_measurement(
        self, tmp_path: Path, sd_text: str, message: str
    ) -> None:
        folder = copy_csv(tmp_path)
        path = folder / "sd.csv"
        lines = path.read_text(encoding="utf-8").splitlines()
        if sd_text.startswith("solids_tph"):
            lines = [line for line in lines if not line.startswith("solids_tph")]
        path.write_text("\n".join([*lines, sd_text]) + "\n", encoding="utf-8")
        with pytest.raises(ValueError, match=message):
            read_survey_csv(folder)
        # A matching sd row is used.
        folder = copy_csv(tmp_path / "ok")
        path = folder / "sd.csv"
        path.write_text(
            path.read_text(encoding="utf-8") + "retained_pct,104,%,0.3,0.3,0.3\n", encoding="utf-8"
        )
        values = {m.key: m for m in read_survey_csv(folder).measured_values()}
        assert values["cf.retained_pct[7]"].sd == 0.3
        assert values["cf.retained_pct[7]"].sd_source == "given"

    def test_non_utf8_csv_is_refused_with_a_hint(self, tmp_path: Path) -> None:
        folder = copy_csv(tmp_path)
        path = folder / "streams.csv"
        text = path.read_text(encoding="utf-8").replace("cyclone feed", "alimentación")
        path.write_bytes(text.encode("cp1252"))
        with pytest.raises(
            ValueError, match="file streams.csv is not UTF-8 text: save it as 'CSV UTF-8'"
        ):
            read_survey_csv(folder)

    def test_spanish_booleans(self, tmp_path: Path) -> None:
        folder = copy_csv(tmp_path)
        edit(folder, "nodes", "TRUE,TRUE,TRUE", "VERDADERO,falso,VERDADERO")
        conserve = read_survey_csv(folder).nodes[0].conserve
        assert conserve.solids and not conserve.water and conserve.sizes

    def test_csv_files_and_format(self, tmp_path: Path) -> None:
        with pytest.raises(ValueError, match="is not a folder"):
            read_survey_csv(tmp_path / "missing")
        folder = copy_csv(tmp_path)
        (folder / "nodes.csv").unlink()
        with pytest.raises(ValueError, match="missing file nodes.csv"):
            read_survey_csv(folder)
        folder = copy_csv(tmp_path / "b")
        text = (folder / "streams.csv").read_text(encoding="utf-8").replace(",", ";")
        (folder / "streams.csv").write_text(text, encoding="utf-8")
        with pytest.raises(
            ValueError, match="file streams.csv, row 1: columns are separated by ';'"
        ):
            read_survey_csv(folder)
        folder = copy_csv(tmp_path / "c")
        (folder / "elements.csv").write_text("\n", encoding="utf-8")
        with pytest.raises(ValueError, match="file elements.csv is empty"):
            read_survey_csv(folder)
        folder = copy_csv(tmp_path / "d")
        lines = (folder / "measured.csv").read_text(encoding="utf-8").splitlines()
        lines.insert(2, lines[2])  # the solids_pct row twice
        (folder / "measured.csv").write_text("\n".join(lines) + "\n", encoding="utf-8")
        with pytest.raises(ValueError, match="row 4, column 'quantity': the row solids_pct  is"):
            read_survey_csv(folder)

    def test_survey_level_errors_name_a_table(self, tmp_path: Path) -> None:
        folder = copy_csv(tmp_path)
        edit(folder, "measured", "solids_tph,,t/h,390.2,,", "solids_tph,,t/h,,,")
        edit(folder, "sd", "solids_tph,,t/h,8.0,,", "solids_tph,,t/h,,,")
        with pytest.raises(ValueError, match=r"file survey.csv: basis is required"):
            read_survey_csv(folder)
        edit(
            folder,
            "survey",
            "psd_basis,retained",
            "psd_basis,retained\nbasis_stream,cf\nbasis_solids_tph,400",
        )
        assert read_survey_csv(folder).basis is not None
        edit(folder, "sd", "solids_pct,,%,1.0", "solids_pct,,%,fixed")
        survey = read_survey_csv(folder)
        assert survey.stream("cf").solids_pct is not None and survey.stream("cf").solids_pct.fixed

    def test_xlsx_errors_point_to_the_sheet_and_cell(self, tmp_path: Path) -> None:
        with pytest.raises(ValueError, match="is not a file"):
            read_survey_xlsx(tmp_path / "missing.xlsx")
        path = edit_xlsx(tmp_path, "measured", "D3", 120)
        with pytest.raises(
            ValueError, match=r"sheet 'measured', cell D3: streams\[0\].solids_pct must be in"
        ):
            read_survey_xlsx(path)
        path = edit_xlsx(tmp_path, "measured", "D3", "62,1")
        with pytest.raises(ValueError, match=r"sheet 'measured', cell D3: '62,1' is not a number"):
            read_survey_xlsx(path)
        import openpyxl

        workbook = openpyxl.load_workbook(XLSX)
        workbook["measured"]["D3"] = 0.621
        workbook["measured"]["D3"].number_format = "0.0%"
        workbook.save(tmp_path / "percent.xlsx")
        with pytest.raises(
            ValueError,
            match=r"sheet 'measured', cell D3: the cell is formatted as a percentage, so Excel "
            r"stores 62.1 % as 0.621; type the number in a cell with Number format",
        ):
            read_survey_xlsx(tmp_path / "percent.xlsx")
        path = edit_xlsx(tmp_path, "measured", "D2", "=390+0.2")  # saved without a value
        with pytest.raises(
            ValueError, match=r"sheet 'measured', cell D2: the formula =390\+0.2 has no saved value"
        ):
            read_survey_xlsx(path)
        path = edit_xlsx(tmp_path, "nodes", "F2", "no")
        assert read_survey_xlsx(path).nodes[0].conserve.sizes is False
        workbook = openpyxl.load_workbook(XLSX)
        del workbook["nodes"]
        workbook.save(tmp_path / "no_nodes.xlsx")
        with pytest.raises(ValueError, match="the workbook has no sheet 'nodes'"):
            read_survey_xlsx(tmp_path / "no_nodes.xlsx")
        workbook = openpyxl.load_workbook(XLSX)
        del workbook["elements"]
        workbook.create_sheet("elements")
        workbook.save(tmp_path / "empty.xlsx")
        with pytest.raises(ValueError, match="sheet 'elements' is empty"):
            read_survey_xlsx(tmp_path / "empty.xlsx")

    def test_xlsx_needs_the_excel_extra(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setitem(sys.modules, "openpyxl", None)
        with pytest.raises(ImportError, match=re.escape(install_hint("excel"))):
            read_survey_xlsx(XLSX)
