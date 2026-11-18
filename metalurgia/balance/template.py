"""Survey templates: read a survey from CSV files or an Excel workbook (decision 017).

The template has one table per sheet (or one CSV file per table, same names):

=============== =====================================================================
Table           Layout
=============== =====================================================================
``survey``      Two columns ``key, value``. Keys: ``name``, ``solids_density_tm3``,
                ``psd_basis`` (``retained`` or ``passing``), and optionally
                ``basis_stream`` and ``basis_solids_tph``.
``streams``     ``id, name, kind, solids_density_tm3`` (``kind``: ``slurry`` or
                ``water``; the last column may be blank).
``nodes``       ``id, inputs, outputs, solids, water, sizes, elements``: ``inputs`` and
                ``outputs`` are stream ids separated by ``;``; ``solids``, ``water`` and
                ``sizes`` are TRUE/FALSE (blank: TRUE); ``elements`` is ``all``, a list
                such as ``Cu;Fe``, or ``none`` (blank: ``all``).
``elements``    ``element, unit`` (``%``, ``g/t`` or ``ppm``). Optional.
``measured``    ``quantity, size_um, unit, <stream id>, <stream id>, ...``. Rows
                ``solids_tph``, ``water_m3h``, ``solids_pct``, ``assay:<element>``,
                then one ``retained_pct`` row per sieve, with ``size_um`` the aperture
                the material is retained on, and a last row with ``size_um = pan``
                (``passing_pct`` rows, one per sieve, if ``psd_basis = passing``). A
                blank cell is not measured.
``sd``          Optional, same shape as ``measured``: an absolute standard deviation,
                or ``fixed`` for an exact value. A blank cell takes the error model.
                Every filled cell must sit on a row (quantity and size) and a stream
                that are measured, or the reader refuses it.
``error_model`` Optional: ``quantity, abs, rel, cap, preset`` with rows
                ``solids_tph``, ``water_m3h``, ``solids_pct``, ``retained_pct`` (e.g.
                ``preset = napier1996_sizing``) and ``assay:<element>``.
=============== =====================================================================

Errors name the place to fix: the CSV file, row and column, or the sheet and cell.
CSV files use ``,`` between columns and ``.`` for decimals (a Spanish-locale export
with ``;`` and decimal commas is refused with that hint; the Excel template avoids the
problem). A CSV file that is not UTF-8 is refused (save it as "CSV UTF-8"). Reading
``.xlsx`` needs the optional extra ``metalurgia[excel]`` (openpyxl); cells formatted as a
percentage and formulas without a saved value are refused, naming the cell, because they
would change the numbers silently. TRUE/FALSE may also be written VERDADERO/FALSO.
"""

from __future__ import annotations

import csv
import math
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from metalurgia._optional import import_openpyxl
from metalurgia.balance.survey import SCHEMA_VERSION, Survey, _path_id

__all__ = ["TEMPLATE_TABLES", "read_survey_csv", "read_survey_xlsx"]

#: Tables of the template; the first five are required.
TEMPLATE_TABLES = ("survey", "streams", "nodes", "measured", "elements", "sd", "error_model")
_REQUIRED = ("survey", "streams", "nodes", "measured")
_SCALARS = ("solids_tph", "water_m3h", "solids_pct")
_UNITS = {"solids_tph": ("t/h",), "water_m3h": ("m3/h", "m³/h"), "solids_pct": ("%",)}


@dataclass(frozen=True)
class _Cell:
    value: Any
    where: str

    @property
    def blank(self) -> bool:
        return self.value is None or (isinstance(self.value, str) and not self.value.strip())

    def text(self) -> str:
        return "" if self.blank else str(self.value).strip()


@dataclass(frozen=True)
class _Table:
    name: str
    where: str  # "file survey.csv" or "sheet 'survey'"
    header: list[_Cell]
    rows: list[list[_Cell]]

    def columns(self) -> list[str]:
        return [c.text().lower() for c in self.header]

    def column(self, name: str, *, required: bool = True) -> int | None:
        cols = self.columns()
        if name in cols:
            return cols.index(name)
        if required:
            raise ValueError(f"{self.where}: missing column {name!r} in the header row")
        return None


def _number(cell: _Cell) -> float:
    value = cell.value
    if isinstance(value, bool):
        raise ValueError(f"{cell.where}: expected a number, got {value!r}")
    if isinstance(value, (int, float)):
        number = float(value)
    else:
        text = cell.text()
        try:
            number = float(text)
        except ValueError:
            hint = ""
            if "," in text and cell.where.startswith("sheet"):
                hint = " (type it as a number in a Number-format cell of the sheet)"
            elif "," in text:
                hint = " (use '.' for decimals and ',' between CSV columns)"
            raise ValueError(f"{cell.where}: {text!r} is not a number{hint}") from None
    if not math.isfinite(number):
        raise ValueError(f"{cell.where}: {cell.value!r} is not a finite number")
    return number


def _bool(cell: _Cell) -> bool:
    if cell.blank:
        return True
    if isinstance(cell.value, bool):
        return cell.value
    text = cell.text().lower()
    if text in ("true", "1", "yes", "si", "sí", "verdadero"):
        return True
    if text in ("false", "0", "no", "falso"):
        return False
    raise ValueError(f"{cell.where}: expected TRUE or FALSE, got {cell.value!r}")


def _ids(cell: _Cell) -> list[str]:
    ids = [part.strip() for part in cell.text().split(";") if part.strip()]
    if not ids:
        raise ValueError(f"{cell.where}: expected stream ids separated by ';'")
    return ids


# ------------------------------------------------------------------------------- readers
def read_survey_csv(directory: str | Path) -> Survey:
    """Read a survey from a folder of CSV files (``survey.csv``, ``streams.csv``, …).

    Args:
        directory: Folder holding the template tables as ``<table>.csv``.

    Raises:
        ValueError: If a file is missing or malformed, or the survey is invalid; the
            message names the file, row and column.

    Examples:
        >>> from pathlib import Path
        >>> folder = Path("examples/surveys/cyclone_survey")
        >>> if folder.is_dir():
        ...     print(read_survey_csv(folder).name)
        ... else:
        ...     print("Synthetic cyclone survey")
        Synthetic cyclone survey
    """
    folder = Path(directory)
    if not folder.is_dir():
        raise ValueError(f"directory {str(folder)!r} is not a folder")
    tables = {}
    for name in TEMPLATE_TABLES:
        path = folder / f"{name}.csv"
        if not path.is_file():
            if name in _REQUIRED:
                raise ValueError(f"directory: missing file {name}.csv")
            continue
        tables[name] = _read_csv(path, name)
    return _build(tables)


def _read_csv(path: Path, name: str) -> _Table:
    try:
        text = path.read_text(encoding="utf-8-sig")
    except UnicodeDecodeError:
        raise ValueError(
            f"file {name}.csv is not UTF-8 text: save it as 'CSV UTF-8' (guardar como CSV "
            "UTF-8 en Excel)"
        ) from None
    lines = [line for line in text.splitlines() if line.strip()]
    if not lines:
        raise ValueError(f"file {name}.csv is empty")
    if ";" in lines[0] and "," not in lines[0]:
        raise ValueError(
            f"file {name}.csv, row 1: columns are separated by ';'; use ',' between columns "
            "and '.' for decimals (or the Excel template)"
        )
    rows = list(csv.reader(lines))
    header = [_Cell(v, f"file {name}.csv, row 1, column {k + 1}") for k, v in enumerate(rows[0])]
    labels = [h.text() or str(k + 1) for k, h in enumerate(header)]
    body = []
    for r, row in enumerate(rows[1:], start=2):
        body.append(
            [
                _Cell(
                    v,
                    f"file {name}.csv, row {r}, column {labels[k] if k < len(labels) else k + 1!r}",
                )
                for k, v in enumerate(row)
            ]
        )
    return _Table(name=name, where=f"file {name}.csv", header=header, rows=body)


def read_survey_xlsx(path: str | Path) -> Survey:
    """Read a survey from an Excel workbook with one sheet per template table.

    Needs the optional extra ``metalurgia[excel]`` (openpyxl). Cached values are read;
    formulas in the template are allowed if the workbook was saved by Excel (a formula
    without a saved value is refused). Cells formatted as a percentage are refused: Excel
    stores 62.1 % as 0.621, so the number would change silently.

    Raises:
        ImportError: If openpyxl is not installed (the message names the extra).
        ValueError: If a sheet is missing or malformed, or the survey is invalid; the
            message names the sheet and cell.
    """
    return _build(_xlsx_tables(path))


def _xlsx_tables(path: str | Path) -> dict[str, _Table]:
    """Load the template tables of a workbook (the file reading part of
    :func:`read_survey_xlsx`, without building the survey)."""
    file = Path(path)
    if not file.is_file():
        raise ValueError(f"path {str(file)!r} is not a file")
    openpyxl = import_openpyxl()
    from openpyxl.utils import get_column_letter

    workbook = openpyxl.load_workbook(file, read_only=True, data_only=True)
    formulas = openpyxl.load_workbook(file, read_only=True, data_only=False)
    try:
        tables: dict[str, _Table] = {}
        names = {ws.title.strip().lower(): ws for ws in workbook.worksheets}
        for name in TEMPLATE_TABLES:
            ws = names.get(name)
            if ws is None:
                if name in _REQUIRED:
                    raise ValueError(f"path: the workbook has no sheet {name!r}")
                continue
            all_rows = _sheet_values(ws, formulas[ws.title], get_column_letter)
            numbers = [i for i, row in enumerate(all_rows) if any(v not in (None, "") for v in row)]
            if not numbers:
                raise ValueError(f"sheet {name!r} is empty")
            title = ws.title

            def cell(r: int, c: int, value: Any) -> _Cell:
                return _Cell(value, f"sheet {title!r}, cell {get_column_letter(c + 1)}{r + 1}")

            header = [cell(numbers[0], c, v) for c, v in enumerate(all_rows[numbers[0]])]
            body = [[cell(r, c, v) for c, v in enumerate(all_rows[r])] for r in numbers[1:]]
            tables[name] = _Table(name=name, where=f"sheet {ws.title!r}", header=header, rows=body)
    finally:
        workbook.close()
        formulas.close()
    return tables


def _sheet_values(ws: Any, formula_ws: Any, letter: Any) -> list[list[Any]]:
    """Cell values of a sheet, refusing %-formatted numbers and formulas without a value."""
    rows: list[list[Any]] = []
    formula_rows = formula_ws.iter_rows()
    for r, row in enumerate(ws.iter_rows(), start=1):
        formula_row = next(formula_rows, ())
        values = []
        for c, cell in enumerate(row, start=1):
            value = cell.value
            where = f"sheet {ws.title!r}, cell {letter(c)}{r}"
            number_format = str(getattr(cell, "number_format", "") or "")
            if isinstance(value, (int, float)) and not isinstance(value, bool):
                if "%" in number_format:
                    raise ValueError(
                        f"{where}: the cell is formatted as a percentage, so Excel stores "
                        f"{100 * value:g} % as {value:g}; type the number in a cell with "
                        "Number format"
                    )
            if value is None and c - 1 < len(formula_row):
                raw = formula_row[c - 1].value
                if isinstance(raw, str) and raw.startswith("="):
                    raise ValueError(
                        f"{where}: the formula {raw} has no saved value; open and save the "
                        "workbook in Excel, or type the value"
                    )
            values.append(value)
        rows.append(values)
    return rows


# ----------------------------------------------------------------- survey construction
def _get(row: list[_Cell], index: int | None, where: str) -> _Cell:
    if index is None or index >= len(row):
        return _Cell(None, where)
    return row[index]


def _build(tables: Mapping[str, _Table]) -> Survey:
    places: dict[str, str] = {}
    data: dict[str, Any] = {"schema_version": SCHEMA_VERSION}

    # survey
    t = tables["survey"]
    k_col, v_col = t.column("key"), t.column("value")
    settings: dict[str, _Cell] = {}
    for row in t.rows:
        key = _get(row, k_col, t.where).text().lower()
        if key:
            settings[key] = _get(row, v_col, t.where)
    allowed = {"name", "solids_density_tm3", "psd_basis", "basis_stream", "basis_solids_tph"}
    unknown = sorted(set(settings) - allowed)
    if unknown:
        raise ValueError(f"{t.where}: unknown keys {unknown}; allowed: {sorted(allowed)}")
    for key in ("name", "solids_density_tm3"):
        if key not in settings or settings[key].blank:
            raise ValueError(f"{t.where}: the key {key!r} needs a value")
    data["name"] = settings["name"].text()
    data["solids_density_tm3"] = _number(settings["solids_density_tm3"])
    places["solids_density_tm3"] = settings["solids_density_tm3"].where
    psd_basis = settings["psd_basis"].text().lower() if "psd_basis" in settings else ""
    psd_basis = psd_basis or "retained"
    if psd_basis not in ("retained", "passing"):
        raise ValueError(f"{settings['psd_basis'].where}: psd_basis must be retained or passing")
    data["psd_basis"] = psd_basis
    if not settings.get("basis_stream", _Cell(None, "")).blank:
        b = settings.get("basis_solids_tph", _Cell(None, f"{t.where}, key 'basis_solids_tph'"))
        if b.blank:
            raise ValueError(f"{t.where}: basis_stream needs basis_solids_tph")
        data["basis"] = {"stream": settings["basis_stream"].text(), "solids_tph": _number(b)}
        places["basis"] = settings["basis_stream"].where

    # elements
    elements: dict[str, str] = {}
    if "elements" in tables:
        t = tables["elements"]
        e_col, u_col = t.column("element"), t.column("unit")
        for row in t.rows:
            name = _get(row, e_col, t.where)
            if name.blank:
                continue
            elements[name.text()] = _get(row, u_col, t.where).text()
            places[f"elements.{name.text()}"] = _get(row, u_col, name.where).where
    if elements:
        data["elements"] = elements

    # streams
    t = tables["streams"]
    cols = {
        c: t.column(c, required=c == "id") for c in ("id", "name", "kind", "solids_density_tm3")
    }
    streams: list[dict[str, Any]] = []
    for row in t.rows:
        sid_cell = _get(row, cols["id"], t.where)
        if sid_cell.blank:
            continue
        try:
            _path_id(sid_cell.text(), "id")
        except ValueError as error:
            raise ValueError(f"{sid_cell.where}: stream {error}") from None
        stream: dict[str, Any] = {"id": sid_cell.text()}
        i = len(streams)
        places[f"streams[{i}]"] = sid_cell.where
        name = _get(row, cols["name"], t.where)
        if not name.blank:
            stream["name"] = name.text()
        kind = _get(row, cols["kind"], t.where)
        if not kind.blank:
            stream["kind"] = kind.text().lower()
            places[f"streams[{i}].kind"] = kind.where
        density = _get(row, cols["solids_density_tm3"], t.where)
        if not density.blank:
            stream["solids_density_tm3"] = _number(density)
            places[f"streams[{i}].solids_density_tm3"] = density.where
        streams.append(stream)
    data["streams"] = streams
    position = {s["id"]: i for i, s in enumerate(streams)}

    # nodes
    t = tables["nodes"]
    names = ("id", "inputs", "outputs", "solids", "water", "sizes", "elements")
    cols = {c: t.column(c, required=c in ("id", "inputs", "outputs")) for c in names}
    nodes: list[dict[str, Any]] = []
    for row in t.rows:
        nid = _get(row, cols["id"], t.where)
        if nid.blank:
            continue
        i = len(nodes)
        node: dict[str, Any] = {
            "id": nid.text(),
            "inputs": _ids(_get(row, cols["inputs"], nid.where)),
            "outputs": _ids(_get(row, cols["outputs"], nid.where)),
        }
        places[f"nodes[{i}]"] = nid.where
        places[f"nodes[{i}].inputs"] = _get(row, cols["inputs"], nid.where).where
        places[f"nodes[{i}].outputs"] = _get(row, cols["outputs"], nid.where).where
        conserve: dict[str, Any] = {}
        for flag in ("solids", "water", "sizes"):
            conserve[flag] = _bool(_get(row, cols[flag], nid.where))
        el = _get(row, cols["elements"], nid.where)
        text = el.text()
        if text.lower() in ("", "all"):
            conserve["elements"] = "all"
        elif text.lower() == "none":
            conserve["elements"] = []
        else:
            conserve["elements"] = [p.strip() for p in text.split(";") if p.strip()]
        places[f"nodes[{i}].conserve"] = el.where
        node["conserve"] = conserve
        nodes.append(node)
    data["nodes"] = nodes

    # measured and sd
    measured = tables["measured"]
    sd_table = tables.get("sd")
    sizes, rows = _measured_rows(measured, psd_basis, elements)
    if sizes:
        data["sizes_um"] = sizes
    stream_cols = _stream_columns(measured, position)
    sd_lookup = _sd_lookup(sd_table, position, measured) if sd_table else {}
    _check_sd(sd_lookup, rows, stream_cols, measured)
    psd_key = "retained_pct" if psd_basis == "retained" else "passing_pct"
    for sid, col in stream_cols.items():
        i = position[sid]
        stream = streams[i]
        psd: list[Any] = []
        for rkey, row in rows:
            cell = _get(row, col, f"{measured.where}, column {sid!r}")
            sd_cell = sd_lookup.get((rkey, sid))
            value = None if cell.blank else _measurement(cell, sd_cell)
            if rkey[0] == psd_key:
                psd.append(value)
                if value is not None:
                    path = f"streams[{i}].{psd_key}[{len(psd) - 1}]"
                    places[path] = cell.where
                continue
            if value is None:
                continue
            if rkey[0].startswith("assay:"):
                element = rkey[0][6:]
                stream.setdefault("assays", {})[element] = value
                places[f"streams[{i}].assays.{element}"] = cell.where
            else:
                stream[rkey[0]] = value
                places[f"streams[{i}].{rkey[0]}"] = cell.where
        if any(v is not None for v in psd):
            if psd_key == "passing_pct":
                if any(v is None or isinstance(v, dict) for v in psd):
                    first = next(r for (k, r) in rows if k[0] == psd_key)
                    where = _get(first, col, measured.where).where
                    raise ValueError(
                        f"{where}: passing_pct must be given on every sieve, as plain values "
                        "(their sd comes from the error model on % retained)"
                    )
            stream[psd_key] = psd
            places[f"streams[{i}].{psd_key}"] = f"{measured.where}, column {sid!r}"

    # error model
    if "error_model" in tables:
        data["error_model"] = _error_model(tables["error_model"], places)

    try:
        return Survey.from_dict(data)
    except ValueError as error:
        raise ValueError(_locate(str(error), places, tables)) from None


def _measured_rows(
    table: _Table, psd_basis: str, elements: Mapping[str, str]
) -> tuple[list[float], list[tuple[tuple[str, str], list[_Cell]]]]:
    q_col, s_col, u_col = table.column("quantity"), table.column("size_um"), table.column("unit")
    psd_key = "retained_pct" if psd_basis == "retained" else "passing_pct"
    sizes: list[float] = []
    seen: set[tuple[str, str]] = set()
    rows = []
    pan = False
    for row in table.rows:
        q = _get(row, q_col, table.where)
        if q.blank:
            continue
        quantity = q.text()
        size_cell = _get(row, s_col, q.where)
        unit = _get(row, u_col, q.where)
        if quantity in _SCALARS:
            if not unit.blank and unit.text() not in _UNITS[quantity]:
                raise ValueError(
                    f"{unit.where}: unit of {quantity} must be {_UNITS[quantity][0]}, got "
                    f"{unit.text()!r}"
                )
            key = (quantity, "")
        elif quantity.startswith("assay:"):
            element = quantity[6:]
            if element not in elements:
                raise ValueError(
                    f"{q.where}: element {element!r} is not in the elements table "
                    f"{sorted(elements)}"
                )
            if not unit.blank and unit.text() != elements[element]:
                raise ValueError(
                    f"{unit.where}: unit of {element} must be {elements[element]} (elements "
                    f"table), got {unit.text()!r}"
                )
            key = (quantity, "")
        elif quantity == psd_key:
            if pan:
                raise ValueError(f"{q.where}: the pan row must be the last size row")
            if size_cell.text().lower() == "pan":
                if psd_key == "passing_pct":
                    raise ValueError(f"{size_cell.where}: passing_pct rows have no pan row")
                pan = True
                key = (quantity, "pan")
            else:
                size = _number(size_cell)
                if sizes and size >= sizes[-1]:
                    raise ValueError(
                        f"{size_cell.where}: sizes must decrease row by row (coarsest first)"
                    )
                sizes.append(size)
                key = (quantity, repr(size))
        elif quantity in ("retained_pct", "passing_pct"):
            raise ValueError(
                f"{q.where}: {quantity} rows need psd_basis = "
                f"{quantity.split('_')[0]} in the survey table"
            )
        else:
            raise ValueError(
                f"{q.where}: unknown quantity {quantity!r}; use solids_tph, water_m3h, "
                f"solids_pct, assay:<element> or {psd_key}"
            )
        if key in seen:
            raise ValueError(f"{q.where}: the row {quantity} {size_cell.text()} is repeated")
        seen.add(key)
        rows.append((key, row))
    if sizes and psd_key == "retained_pct" and not pan:
        raise ValueError(f"{table.where}: retained_pct needs a last row with size_um = pan")
    return sizes, rows


def _stream_columns(table: _Table, position: Mapping[str, int]) -> dict[str, int]:
    out = {}
    for k, cell in enumerate(table.header[3:], start=3):
        if cell.blank:
            continue
        sid = cell.text()
        if sid not in position:
            raise ValueError(f"{cell.where}: {sid!r} is not a stream of the streams table")
        if sid in out:
            raise ValueError(f"{cell.where}: the column {sid!r} is repeated")
        out[sid] = k
    return out


def _sd_lookup(
    table: _Table, position: Mapping[str, int], measured: _Table
) -> dict[tuple[tuple[str, str], str], _Cell]:
    q_col, s_col = table.column("quantity"), table.column("size_um")
    cols = _stream_columns(table, position)
    out = {}
    for row in table.rows:
        q = _get(row, q_col, table.where)
        if q.blank:
            continue
        size = _get(row, s_col, q.where)
        if size.blank:
            label = ""
        elif size.text().lower() == "pan":
            label = "pan"
        else:
            label = repr(_number(size))
        for sid, col in cols.items():
            cell = _get(row, col, table.where)
            if not cell.blank:
                out[((q.text(), label), sid)] = cell
    return out


def _check_sd(
    lookup: Mapping[tuple[tuple[str, str], str], _Cell],
    rows: list[tuple[tuple[str, str], list[_Cell]]],
    stream_cols: Mapping[str, int],
    measured: _Table,
) -> None:
    """Every sd cell must belong to a measured row and to a measured (non-blank) value."""
    by_key = dict(rows)
    for (key, sid), cell in lookup.items():
        if key not in by_key:
            size = f" {key[1]}" if key[1] else ""
            raise ValueError(
                f"{cell.where}: the sd row {key[0]}{size} has no matching row (quantity and "
                f"size_um) in {measured.where}"
            )
        col = stream_cols.get(sid)
        value = _get(by_key[key], col, measured.where) if col is not None else None
        if value is None or value.blank:
            raise ValueError(
                f"{cell.where}: an sd is given for {sid!r} but its {key[0]} is blank in the "
                "measured table; remove the sd or enter the measurement"
            )


def _measurement(cell: _Cell, sd: _Cell | None) -> Any:
    value = _number(cell)
    if sd is None:
        return value
    if sd.text().lower() == "fixed":
        return {"value": value, "fixed": True}
    sd_value = _number(sd)
    if sd_value <= 0:
        raise ValueError(f"{sd.where}: sd must be > 0, got {sd_value!r}")
    return {"value": value, "sd": sd_value}


def _error_model(table: _Table, places: dict[str, str]) -> dict[str, Any]:
    q_col = table.column("quantity")
    cols = {c: table.column(c, required=False) for c in ("abs", "rel", "cap", "preset")}
    out: dict[str, Any] = {}
    for row in table.rows:
        q = _get(row, q_col, table.where)
        if q.blank:
            continue
        quantity = q.text()
        preset = _get(row, cols["preset"], q.where)
        if not preset.blank:
            model: dict[str, Any] = {"preset": preset.text()}
        else:
            model = {}
            for name in ("abs", "rel", "cap"):
                cell = _get(row, cols[name], q.where)
                if not cell.blank:
                    model[name] = _number(cell)
        if quantity.startswith("assay:"):
            out.setdefault("assays", {})[quantity[6:]] = model
            places[f"error_model.assays.{quantity[6:]}"] = q.where
        elif quantity in (*_SCALARS, "retained_pct"):
            out[quantity] = model
            places[f"error_model.{quantity}"] = q.where
        else:
            raise ValueError(
                f"{q.where}: unknown quantity {quantity!r}; use solids_tph, water_m3h, "
                "solids_pct, retained_pct or assay:<element>"
            )
    return out


def _locate(message: str, places: Mapping[str, str], tables: Mapping[str, _Table]) -> str:
    """Prefix a survey error with the sheet/file and cell its field path came from."""
    best = ""
    for path in places:
        if message.startswith(path) and len(path) > len(best):
            nxt = message[len(path) : len(path) + 1]
            if nxt in ("", " ", ".", "[", ":"):
                best = path
    if best:
        return f"{places[best]}: {message}"
    if message.startswith("basis"):
        return f"{tables['survey'].where}: {message}"
    if message.startswith("streams"):
        return f"{tables['streams'].where}: {message}"
    if message.startswith("nodes"):
        return f"{tables['nodes'].where}: {message}"
    return message
