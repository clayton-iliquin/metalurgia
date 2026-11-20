---
name: metalurgia
description: "Mineral processing calculations with the metalurgia MCP server: mass balance and data reconciliation of plant surveys, checking a sampling plan, fitting the partition curve of a hydrocyclone or other classifier, and reading the model catalog (which models exist, their verification level and expected accuracy). Use it whenever the user asks for a mass balance, a reconciliation of sampling data, a cyclone cut size, sharpness or bypass, a partition curve, or which model to trust. Spanish triggers: 'balance de masa', 'balance metalúrgico', 'reconciliar muestreo', 'reconciliación de datos', 'muestreo de planta', 'plan de muestreo', 'ciclón', 'hidrociclón', 'curva de partición', 'curva de clasificación', 'd50', 'by-pass', 'catálogo de modelos', 'nivel de verificación'."
---

# metalurgia: plant survey balance, cyclone partition and model catalog

The `metalurgia` MCP server exposes the library as six read-only tools. In Claude Code
they appear as `mcp__metalurgia__<tool>`:

| Tool | Use it to |
|---|---|
| `survey_format` | learn how to write a survey (JSON schema, Excel/CSV template layout, units) |
| `analyze_survey` | check a sampling plan: degrees of freedom, redundancy, observability |
| `reconcile_survey` | reconcile a survey by weighted least squares (mass balance) |
| `fit_cyclone_partition` | fit a Plitt or Whiten partition curve to a classifier node of a reconciled survey |
| `list_models` | list the model catalog, optionally by family |
| `get_model` | read one catalog entry: validity ranges, expected accuracy, sources, api, card |

If the tools are not available, tell the user to register the server (see Install
below) instead of computing by hand.

## Hard rules

1. **Compute only through the metalurgia tools.** Never improvise a formula, a balance,
   a cut size or a partition by hand or in ad-hoc code. If no tool covers the request,
   say so.
2. **Always state the model behind a number**: its `model_id`, its verification level
   and its expected accuracy, or "none reported" when `expected_accuracy` is empty.
   `fit_cyclone_partition` returns them in `models`; for other results use `get_model`
   (`balance.reconcile.wls` for `reconcile_survey` and `analyze_survey`).
   - Verification level (N0, N1, N2) says how faithfully the code reproduces its
     published source (N0: implemented and tested; N1: reproduces a worked example of a
     paper or book; N2: also matches a reference software). It is not a measure of how
     well the model predicts a plant.
   - Expected accuracy lists the errors against measured data that a source reports,
     with its conditions. An empty list means no published error, not zero error.
3. **Every measurement needs a standard deviation (sd).** If the user gives values
   without an sd or an error model, ask for it. Never invent one. The only built-in
   preset is `napier1996_sizing` for % retained; offer it only for sizing data.
4. **Pass absolute paths** to `path` (a `.xlsx` template, a directory of CSV files or a
   `.json` file). A relative path is resolved from the server's working directory, not
   the user's.
5. **`validity.ok = false` is not a failure: read the issues** and explain each one:
   - `inconsistent`: the global chi-square test fails; the data do not close within
     their sd.
   - `gross_error`: a suspect measurement (also listed as `flagged`); a gross error can
     spread to its neighbours, so name it as a suspect, not as proven wrong.
   - `poorly_determined`: an estimate, split or recovery whose sd exceeds its value; the
     survey does not determine it usefully. Suggest adding or improving measurements.
   - `unobservable` (and the `unobservable` list): quantities the data cannot
     determine at all. Do not report a value for them.
   - `clipped`: an estimate held at a physical bound (a flow at 0, a percentage at 0 or
     100).
   In `fit_cyclone_partition`, the same issues come in `reconciliation.validity` and
   carry over to the fitted curve; also report `fit.at_bound` (a bypass held at 0 means
   the curve does not describe the fines).
6. **Never claim plant validation.** No model of the library is validated on plant
   data. Say "faithful to the published source and verified" at most.
7. Report sd next to every reconciled or fitted value (`sd`, `std_errors`,
   `partition_sd`), and keep the units of the tools (t/h, m3/h, %, micrometres).

## Workflow

1. `survey_format`: when the user has to prepare data, or when a survey comes back
   with a tool error, read the schema and point to the field, file, row, column, sheet
   or cell named in the message.
2. `analyze_survey`: before reconciling (or before sampling), report `dof`, which
   measured keys are `redundant` or `non_redundant` and which unmeasured keys are
   `unobservable`. With `dof = 0` nothing can be checked.
3. `reconcile_survey`: report `global_test.passed`, the `flagged` measurements, the
   key estimates with their sd and every validity issue (rule 5).
4. `fit_cyclone_partition`: for a classifier node, pass `node` and `product` = the
   output that takes the coarse solids (the underflow of a cyclone). Report `d50c_um`,
   `sharpness` and `bypass_frac` with their sd, `params` (unit parameters with the
   reconciled water recovery), the `models` entries (rule 2) and the reconciliation
   issues. Compare `plitt` and `whiten` only by fitting both, never by hand.

Use `list_models` and `get_model` whenever the user asks what the library can compute,
which model to use, or how far a result can be trusted.

## Install

1. Install the library with the MCP extra in a Python environment:
   `pip install "metalurgia[mcp]"`.
2. Register the server in Claude Code at user scope (every project, like the skill),
   with the full path of the command in that environment (`Scripts` on Windows, `bin`
   on Linux and macOS):
   `claude mcp add --scope user metalurgia -- <path-to-venv>/Scripts/metalurgia-mcp`.
   If it was registered before (with an earlier version or at the default local scope,
   one project only),
   remove it first with `claude mcp remove metalurgia` (add `--scope local` or
   `--scope user` to pick one) and add it again, so the new tools are listed.
3. Copy this folder (`skills/metalurgia`, with this `SKILL.md`) to the user's skills
   folder, `~/.claude/skills/metalurgia/` (on Windows
   `%USERPROFILE%\.claude\skills\metalurgia\`), or to `.claude/skills/metalurgia/` of a
   project. Skills reload live (or with `/reload-skills`); only the MCP server needs a
   new Claude Code session to load.
