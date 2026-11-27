# Survey templates

`cyclone_survey.xlsx` is a filled survey template with **synthetic** numbers: a cyclone
feed, underflow and overflow with solids flow (feed only), % solids, % retained on 11
sieves plus the pan, and a Cu assay. The same survey is given as CSV files
(`cyclone_survey/`) and as JSON (`cyclone_survey.json`). One feed size class carries a
deliberate gross error, so the diagnostics have something to show. Its % retained do not
sum exactly to 100, on purpose (as with real sieve data): the closure of each size
distribution is part of the reconciliation.

To balance your own survey, copy the workbook, keep the sheet names and the first three
columns of `measured` and `sd`, and replace the stream columns, sieves and values.
Errors name the sheet and cell (or the CSV file, row and column) to fix. Reading the
workbook needs the optional extra `excel` (the CSV and JSON readers do not):

```bash
pip install "metalurgia[excel] @ git+https://github.com/clayton-iliquin/metalurgia"
```

```python
from metalurgia.balance import read_survey_xlsx, reconcile

survey = read_survey_xlsx("examples/surveys/cyclone_survey.xlsx")
result = reconcile(survey)
print(result.global_test.passed, [m.key for m in result.measurements if m.flagged])
```

The layout of every sheet is in the docstring of `metalurgia.balance.template` and in
the getting-started guides (`docs/en`, `docs/es`); the design is in decision records
015 and 017. Walkthrough: `examples/mass_balance.ipynb`.

---

`cyclone_survey.xlsx` es una plantilla de muestreo llena con números **sintéticos**. Para
balancear un muestreo propio, copie el libro, conserve los nombres de las hojas y las
tres primeras columnas de `measured` y `sd`, y reemplace las columnas de corrientes, las
mallas y los valores. Los errores indican la hoja y la celda que hay que corregir.
