"""Mass balancing of plant surveys: data model, reconciliation and product balances.

Milestone H4a-MVP (decision record 015):

- :class:`Survey`: one sampling campaign, with streams, measurements (each with an
  explicit standard deviation or error model) and balance nodes; JSON
  ``schema_version`` 1.
- :func:`reconcile`: weighted least-squares reconciliation of a survey
  (``balance.reconcile.wls``) giving a :class:`ReconciliationResult`;
  :func:`analyze_survey` (degrees of freedom, redundancy, observability before
  sampling) and :func:`circulating_load`.
- :func:`node_partition`, :func:`fit_node_partition` and :func:`compare_unit`: compare
  equipment models with the balance (``balance.compare``).
- :func:`read_survey_csv` and :func:`read_survey_xlsx`: the survey template (CSV
  files, or an Excel workbook with the optional extra ``metalurgia[excel]``).
- :func:`two_product_split`, :func:`two_product_recovery` and
  :func:`two_product_circulating_load`: the two-product balance with first-order
  standard deviations (``balance.two_product``).
- :func:`n_product_balance`: the splits and recoveries of one node with ``N`` products
  from ``N − 1`` components, with first-order standard deviations
  (``balance.n_product``).

``MODELS`` holds the metadata (:class:`~metalurgia.units.ModelInfo`) of the balance
models; each one has a model card in ``docs/models/``.

Everything is keyword-only and round-trips through JSON. The balance emits no warning:
what does not fit is reported in ``validity``, with the issue kinds ``"inconsistent"``
(the global chi-square test fails), ``"gross_error"`` (a suspect measurement),
``"unobservable"`` (quantities the data do not determine, reported as ``None``),
``"poorly_determined"`` (an sd larger than the value), ``"clipped"`` (an estimate held
at a bound) and ``"model_mismatch"`` (:func:`compare_unit`).

The v0.1 ``concentration``, ``recovery`` and ``hydrocyclone`` balances are ported here
later; until then they keep working at the top level of the package.
"""

from metalurgia.balance.compare import (
    COMPARE_INFO,
    Compared,
    ProductComparison,
    UnitComparison,
    compare_unit,
    fit_node_partition,
    node_partition,
)
from metalurgia.balance.n_product import N_PRODUCT_INFO, NProductBalance, n_product_balance
from metalurgia.balance.reconcile import analyze_survey, circulating_load, reconcile
from metalurgia.balance.result import (
    RECONCILE_INFO,
    Covariance,
    Estimate,
    GlobalTest,
    MeasurementAdjustment,
    NodeBalance,
    ReconciliationResult,
    SolverInfo,
    StreamBalance,
    SurveyAnalysis,
    Value,
)
from metalurgia.balance.survey import (
    NAPIER1996_SIZING,
    NAPIER1996_SIZING_INFO,
    QUANTITIES,
    SCHEMA_VERSION,
    Basis,
    Conservation,
    ErrorModel,
    MeasuredValue,
    Measurement,
    Survey,
    SurveyErrorModel,
    SurveyNode,
    SurveyStream,
)
from metalurgia.balance.template import TEMPLATE_TABLES, read_survey_csv, read_survey_xlsx
from metalurgia.balance.two_product import (
    TWO_PRODUCT_INFO,
    TwoProductEstimate,
    two_product_circulating_load,
    two_product_recovery,
    two_product_split,
)

#: Metadata of the balance models, by ``model_id`` (each has a card in docs/models).
MODELS = {
    info.model_id: info
    for info in (
        RECONCILE_INFO,
        TWO_PRODUCT_INFO,
        N_PRODUCT_INFO,
        COMPARE_INFO,
        NAPIER1996_SIZING_INFO,
    )
}

__all__ = [
    "COMPARE_INFO",
    "MODELS",
    "N_PRODUCT_INFO",
    "RECONCILE_INFO",
    "TEMPLATE_TABLES",
    "Compared",
    "Covariance",
    "Estimate",
    "GlobalTest",
    "MeasurementAdjustment",
    "NProductBalance",
    "NodeBalance",
    "ProductComparison",
    "ReconciliationResult",
    "SolverInfo",
    "StreamBalance",
    "SurveyAnalysis",
    "Value",
    "analyze_survey",
    "circulating_load",
    "compare_unit",
    "fit_node_partition",
    "n_product_balance",
    "node_partition",
    "read_survey_csv",
    "read_survey_xlsx",
    "reconcile",
    "TWO_PRODUCT_INFO",
    "TwoProductEstimate",
    "UnitComparison",
    "two_product_circulating_load",
    "two_product_recovery",
    "two_product_split",
    "NAPIER1996_SIZING",
    "NAPIER1996_SIZING_INFO",
    "QUANTITIES",
    "SCHEMA_VERSION",
    "Basis",
    "Conservation",
    "ErrorModel",
    "MeasuredValue",
    "Measurement",
    "Survey",
    "SurveyErrorModel",
    "SurveyNode",
    "SurveyStream",
]
