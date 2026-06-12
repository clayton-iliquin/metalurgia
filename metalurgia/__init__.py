"""Metalurgia — Metallurgical engineering calculations library."""

from metalurgia.concentration import (
    balance_1_concentrate,
    balance_2_concentrates,
    balance_3_concentrates,
)
from metalurgia.conversions import density_to_solids, mill_charge_level, solids_to_density
from metalurgia.granulometry import (
    GranulometricCurve,
    GranulometryPlot,
    fit_gaudin_schumann,
    fit_rosin_rammler,
)
from metalurgia.grinding import (
    direct_circuit_balance,
    reverse_circuit_balance,
    sag_circuit_balance,
)
from metalurgia.hydrocyclone import circulating_load, hydrocyclone_balance
from metalurgia.recovery import metal_recovery

__version__ = "0.1.0"

__all__ = [
    # Conversions
    "solids_to_density",
    "density_to_solids",
    "mill_charge_level",
    # Recovery
    "metal_recovery",
    # Hydrocyclone
    "circulating_load",
    "hydrocyclone_balance",
    # Concentration
    "balance_1_concentrate",
    "balance_2_concentrates",
    "balance_3_concentrates",
    # Grinding
    "direct_circuit_balance",
    "reverse_circuit_balance",
    "sag_circuit_balance",
    # Granulometry
    "GranulometricCurve",
    "fit_rosin_rammler",
    "fit_gaudin_schumann",
    "GranulometryPlot",
]
