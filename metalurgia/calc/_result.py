"""The result of a scalar calculation model: :class:`CalcResult`."""

from __future__ import annotations

import math
from collections.abc import Mapping
from dataclasses import dataclass
from types import MappingProxyType
from typing import Any

from metalurgia.core._validation import check_keys, finite_float, non_negative
from metalurgia.units.base import ValidityReport

__all__ = ["CalcResult"]

_KEYS = {"model_id", "quantity", "value", "sd", "derivatives", "variance_terms", "validity"}
# Tolerance of the check that the variance terms add up to sd² (rounding only).
_REL_TOL = 1e-9
_ABS_TOL = 1e-300


def _name(value: Any, name: str) -> str:
    if not isinstance(value, str) or not value:
        raise ValueError(f"{name} must be a non-empty string, got {value!r}")
    return value


def _float_mapping(
    value: Any, name: str, check: Any = finite_float
) -> MappingProxyType[str, float]:
    if not isinstance(value, Mapping):
        raise ValueError(f"{name} must be a mapping of argument names to numbers")
    return MappingProxyType(
        {_name(key, f"{name} key"): check(item, f"{name}.{key}") for key, item in value.items()}
    )


@dataclass(frozen=True, kw_only=True)
class CalcResult:
    """One quantity computed by a scalar model, with its first-order sd and validity.

    Every function of :mod:`metalurgia.calc` returns one. The standard deviation comes
    from first-order propagation of independent errors in the arguments that accept one
    (an argument ``x`` has its sd in ``sd_x``, default 0):
    ``sd = √Σ (∂value/∂x * sd_x)²``. ``derivatives`` and ``variance_terms`` are keyed
    by the argument name (``"f80_um"``, not ``"sd_f80_um"``) and list every argument
    that accepts an sd, also when its sd is 0.

    Attributes:
        model_id: The catalog entry of the model (``"comminution.bond"``).
        quantity: What ``value`` is, with its unit suffix (``"specific_energy_kwht"``).
        value: The computed quantity.
        sd: Its first-order standard deviation (0 when every input sd is 0).
        derivatives: ``∂value/∂x`` for each argument ``x`` that accepts an sd.
        variance_terms: ``(∂value/∂x * sd_x)²`` for the same arguments; they add up to
            ``sd²``.
        validity: The validity report: an issue for each declared range the
            evaluation is outside of (the value is still computed: an extrapolation).

    Raises:
        ValueError: If a name is empty, a number is not finite, ``sd`` or a variance
            term is negative, ``derivatives`` and ``variance_terms`` name different
            arguments, the variance terms do not add up to ``sd²`` (relative
            tolerance 1e-9), or ``validity`` is not a
            :class:`~metalurgia.units.ValidityReport`.

    Examples:
        >>> from metalurgia.calc import specific_energy_kwht
        >>> r = specific_energy_kwht(power_kw=3150, throughput_tph=450, sd_power_kw=31.5)
        >>> r.quantity, round(r.value, 2), round(r.sd, 3), r.validity.ok
        ('specific_energy_kwht', 7.0, 0.07, True)
        >>> CalcResult.from_dict(r.to_dict()) == r
        True
    """

    model_id: str
    quantity: str
    value: float
    sd: float
    derivatives: Mapping[str, float]
    variance_terms: Mapping[str, float]
    validity: ValidityReport

    __hash__ = None  # type: ignore[assignment]

    def __post_init__(self) -> None:
        _name(self.model_id, "model_id")
        _name(self.quantity, "quantity")
        object.__setattr__(self, "value", finite_float(self.value, "value"))
        object.__setattr__(self, "sd", non_negative(self.sd, "sd"))
        derivatives = _float_mapping(self.derivatives, "derivatives")
        terms = _float_mapping(self.variance_terms, "variance_terms", non_negative)
        if list(derivatives) != list(terms):
            raise ValueError(
                f"variance_terms must name the arguments of derivatives {list(derivatives)}, "
                f"got {list(terms)}"
            )
        total = math.fsum(terms.values())
        if not math.isclose(total, self.sd**2, rel_tol=_REL_TOL, abs_tol=_ABS_TOL):
            raise ValueError(
                f"variance_terms must add up to sd² ({self.sd**2:.12g}), got {total:.12g}"
            )
        object.__setattr__(self, "derivatives", derivatives)
        object.__setattr__(self, "variance_terms", terms)
        if not isinstance(self.validity, ValidityReport):
            raise ValueError(
                f"validity must be a ValidityReport, got {type(self.validity).__name__}"
            )

    def to_dict(self) -> dict[str, Any]:
        """JSON-ready representation."""
        return {
            "model_id": self.model_id,
            "quantity": self.quantity,
            "value": self.value,
            "sd": self.sd,
            "derivatives": dict(self.derivatives),
            "variance_terms": dict(self.variance_terms),
            "validity": self.validity.to_dict(),
        }

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> CalcResult:
        """Inverse of :meth:`to_dict`."""
        check_keys(data, required=_KEYS, optional=set(), name="calc result")
        return cls(
            model_id=data["model_id"],
            quantity=data["quantity"],
            value=data["value"],
            sd=data["sd"],
            derivatives=data["derivatives"],
            variance_terms=data["variance_terms"],
            validity=ValidityReport.from_dict(data["validity"]),
        )


def _calc_result(
    *,
    model_id: str,
    quantity: str,
    value: float,
    derivatives: Mapping[str, float],
    sds: Mapping[str, float],
    validity: ValidityReport,
) -> CalcResult:
    """A :class:`CalcResult` with the variance terms and sd of ``derivatives`` and ``sds``
    (both keyed by argument name, in the same order)."""
    terms = {name: (d * sds[name]) ** 2 for name, d in derivatives.items()}
    return CalcResult(
        model_id=model_id,
        quantity=quantity,
        value=value,
        sd=math.sqrt(math.fsum(terms.values())),
        derivatives=derivatives,
        variance_terms=terms,
        validity=validity,
    )


def _check_warn(warn: Any) -> None:
    if not isinstance(warn, bool):
        raise ValueError(f"warn must be True or False, got {warn!r}")


def _sds(**sds: Any) -> dict[str, float]:
    """The standard deviations, keyed by argument name (``sd_x`` becomes ``x``)."""
    return {name.removeprefix("sd_"): non_negative(value, name) for name, value in sds.items()}
