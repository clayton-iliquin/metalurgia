"""Metalurgia — Metallurgical engineering calculations library.

Version 2 is being built around process streams: see ``metalurgia.core`` (``Stream``,
``SizeSeries``, ``mix``) and ROADMAP.md. The v0.1 scalar
functions exported below keep working until they are ported to the new subpackages
(``core``, ``units``, ``flowsheet``, ``balance``, ``fitting``, ``calc``).
"""

from metalurgia.comminution import (
    ball_mill_power_per_tonne_balls,
    bond_ball_mill_work_index,
    bond_mill_power,
    bond_rod_mill_work_index,
    bond_specific_energy,
    mill_critical_speed,
    operating_work_index,
    rod_mill_power_per_tonne_rods,
    specific_energy_from_power,
    wi_efficiency_ratio,
)
from metalurgia.concentration import (
    balance_1_concentrate,
    balance_2_concentrates,
    balance_3_concentrates,
)
from metalurgia.conversions import density_to_solids, mill_charge_level, solids_to_density
from metalurgia.errors import ConvergenceError, ModelRangeWarning
from metalurgia.flotation import bank_recovery, fit_garcia_zuniga, fit_klimpel
from metalurgia.granulometry import (
    GranulometricCurve,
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

__version__ = "0.2.0.dev0"

__all__ = [
    # Errors and warnings
    "ModelRangeWarning",
    "ConvergenceError",
    # Conversions
    "solids_to_density",
    "density_to_solids",
    "mill_charge_level",
    # Recovery
    "metal_recovery",
    # Hydrocyclone
    "circulating_load",
    "hydrocyclone_balance",
    # Comminution (Bond / mill power)
    "bond_specific_energy",
    "bond_mill_power",
    "specific_energy_from_power",
    "operating_work_index",
    "wi_efficiency_ratio",
    "bond_ball_mill_work_index",
    "bond_rod_mill_work_index",
    "mill_critical_speed",
    "ball_mill_power_per_tonne_balls",
    "rod_mill_power_per_tonne_rods",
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
    # Flotation kinetics
    "fit_garcia_zuniga",
    "fit_klimpel",
    "bank_recovery",
]
