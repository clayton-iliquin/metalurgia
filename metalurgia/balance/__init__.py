"""Mass balancing of plant surveys: data model, reconciliation and product balances.

Milestone H4a-MVP (decision record 015):

- :class:`Survey`: one sampling campaign, with streams, measurements (each with an
  explicit standard deviation or error model) and balance nodes; JSON
  ``schema_version`` 1.
- :func:`two_product_split` and :func:`two_product_recovery`: the two-product balance
  with first-order standard deviations (``balance.two_product``).

``MODELS`` holds the metadata (:class:`~metalurgia.units.ModelInfo`) of the balance
models; each one has a model card in ``docs/models/``.

The v0.1 ``concentration``, ``recovery`` and ``hydrocyclone`` balances are ported here
later; until then they keep working at the top level of the package.
"""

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
from metalurgia.balance.two_product import (
    TWO_PRODUCT_INFO,
    TwoProductEstimate,
    two_product_recovery,
    two_product_split,
)

#: Metadata of the balance models, by ``model_id`` (each has a card in docs/models).
MODELS = {info.model_id: info for info in (TWO_PRODUCT_INFO,)}

__all__ = [
    "MODELS",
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
