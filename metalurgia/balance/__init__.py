"""Mass balancing of plant surveys: data model, reconciliation and product balances.

Milestone H4a-MVP (decision record 015):

- :class:`Survey`: one sampling campaign, with streams, measurements (each with an
  explicit standard deviation or error model) and balance nodes; JSON
  ``schema_version`` 1.
- :func:`reconcile`: weighted least-squares reconciliation of a survey
  (``balance.reconcile.wls``) giving a :class:`ReconciliationResult`;
  :func:`analyze_survey` (degrees of freedom, redundancy, observability before
  sampling) and :func:`circulating_load`.
- :func:`read_survey_csv` and :func:`read_survey_xlsx`: the survey template (CSV
  files, or an Excel workbook with the optional extra ``metalurgia[excel]``).
- :func:`two_product_split` and :func:`two_product_recovery`: the two-product balance
  with first-order standard deviations (``balance.two_product``).

``MODELS`` holds the metadata (:class:`~metalurgia.units.ModelInfo`) of the balance
models; each one has a model card in ``docs/models/``.

The v0.1 ``concentration``, ``recovery`` and ``hydrocyclone`` balances are ported here
later; until then they keep working at the top level of the package.
"""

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
    two_product_recovery,
    two_product_split,
)

#: Metadata of the balance models, by ``model_id`` (each has a card in docs/models).
MODELS = {info.model_id: info for info in (RECONCILE_INFO, TWO_PRODUCT_INFO)}

__all__ = [
    "MODELS",
    "RECONCILE_INFO",
    "TEMPLATE_TABLES",
    "Covariance",
    "Estimate",
    "GlobalTest",
    "MeasurementAdjustment",
    "NodeBalance",
    "ReconciliationResult",
    "SolverInfo",
    "StreamBalance",
    "SurveyAnalysis",
    "Value",
    "analyze_survey",
    "circulating_load",
    "read_survey_csv",
    "read_survey_xlsx",
    "reconcile",
    "TWO_PRODUCT_INFO",
    "TwoProductEstimate",
    "two_product_recovery",
    "two_product_split",
    "NAPIER1996_SIZING",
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
