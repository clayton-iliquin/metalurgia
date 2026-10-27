"""Data types for metallurgical calculation results."""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import TYPE_CHECKING, Optional

from metalurgia._optional import import_pandas

if TYPE_CHECKING:
    import pandas as pd


@dataclass
class StreamBalance:
    """Balance of an individual stream in a processing circuit.

    Attributes:
        ore_tph: Dry ore (ton/hr).
        water_m3h: Water (m³/hr).
        slurry_tph: Slurry (ton/hr).
        slurry_m3h: Slurry volume (m³/hr).
        density: Slurry density (ton/m³).
        solids_vv: Percent solids by volume (v/v).
        solids_ww: Percent solids by weight (w/w).
    """

    ore_tph: float
    water_m3h: float
    slurry_tph: float
    slurry_m3h: float
    density: float
    solids_vv: float
    solids_ww: float

    def to_series(self, name: str = "") -> pd.Series:
        pd = import_pandas()
        labels = [
            "Ore (ton/hr)",
            "Water (m3/hr)",
            "Slurry (ton/hr)",
            "Slurry (m3/hr)",
            "Density (ton/m3)",
            "%Solids (v/v)",
            "%Solids (w/w)",
        ]
        values = [
            self.ore_tph,
            self.water_m3h,
            self.slurry_tph,
            self.slurry_m3h,
            self.density,
            self.solids_vv,
            self.solids_ww,
        ]
        return pd.Series(values, index=labels, name=name)


@dataclass
class HydrocycloneResult:
    """Result of a hydrocyclone mass balance.

    Attributes:
        feed: Feed stream balance.
        overflow: Overflow stream balance (fines).
        underflow: Underflow stream balance (coarse).
        circulating_load: Circulating load (dimensionless ratio).
    """

    feed: StreamBalance
    overflow: StreamBalance
    underflow: StreamBalance
    circulating_load: float

    def to_dataframe(self) -> pd.DataFrame:
        pd = import_pandas()
        return pd.DataFrame(
            {
                "Feed": self.feed.to_series(),
                "OverFlow": self.overflow.to_series(),
                "UnderFlow": self.underflow.to_series(),
            }
        )


@dataclass
class ConcentrateStream:
    """A stream within a concentration metallurgical balance.

    Attributes:
        name: Stream name (e.g. 'Feed', 'Concentrate', 'Tail').
        mass_tons: Dry mass (tons).
        assays: Assays per element {element_name: value}.
        element_masses: Mass of each element {element_name: value}.
        distributions: Percent distribution {element_name: value}.
        ratio: Concentration ratio (None for feed and tail).
    """

    name: str
    mass_tons: float
    assays: dict[str, float]
    element_masses: dict[str, float]
    distributions: dict[str, float]
    ratio: Optional[float] = None


@dataclass
class ConcentrateResult:
    """Result of a concentration metallurgical balance.

    Attributes:
        streams: List of streams (Feed, Concentrate(s), Tail).
        feed_tons_dry: Dry feed tons.
    """

    streams: list[ConcentrateStream]
    feed_tons_dry: float

    def to_dataframe(self) -> pd.DataFrame:
        pd = import_pandas()
        if not self.streams:
            return pd.DataFrame()

        elements = list(self.streams[0].assays.keys())
        data: dict[str, list] = {
            "Stream": [],
            "Mass of Stream (Ton)": [],
        }
        for el in elements:
            data[f"{el} Assay"] = []
        for el in elements:
            data[f"Mass of {el}"] = []
        for el in elements:
            data[f"% Distribution {el}"] = []
        data["Ratio"] = []

        for s in self.streams:
            data["Stream"].append(s.name)
            data["Mass of Stream (Ton)"].append(s.mass_tons)
            for el in elements:
                data[f"{el} Assay"].append(s.assays.get(el, 0.0))
                data[f"Mass of {el}"].append(s.element_masses.get(el, 0.0))
                data[f"% Distribution {el}"].append(s.distributions.get(el, 0.0))
            data["Ratio"].append(s.ratio if s.ratio is not None else "")

        return pd.DataFrame(data)


@dataclass
class GrindingCircuitResult:
    """Result of a grinding circuit mass balance.

    Attributes:
        streams: Dictionary of streams {name: StreamBalance}.
        circulating_load: Circulating load (dimensionless ratio).
    """

    streams: dict[str, StreamBalance]
    circulating_load: float

    def to_dataframe(self) -> pd.DataFrame:
        pd = import_pandas()
        return pd.DataFrame({name: stream.to_series() for name, stream in self.streams.items()})


@dataclass
class RosinRammlerResult:
    """Result of Rosin-Rammler model fitting.

    Attributes:
        k: Size modulus (microns).
        n: Distribution modulus (dimensionless).
        sizes: Particle sizes used for fitting (microns).
        fitted_values: Fitted cumulative percent passing values.
        r_squared: Coefficient of determination (R²).
    """

    k: float
    n: float
    sizes: list[float]
    fitted_values: list[float]
    r_squared: float

    def to_dataframe(self) -> pd.DataFrame:
        pd = import_pandas()
        return pd.DataFrame(
            {
                "Size (microns)": self.sizes,
                "% Passing (RR)": self.fitted_values,
            }
        )

    def d_size(self, percent_passing: float) -> float:
        """Size at a given cumulative percent passing, from the fitted model.

        Analytic inverse of F(x) = 100*(1 - exp(-(x/k)^n)):
            x = k * (ln(100 / (100 - F)))^(1/n)
        At x = k the model passes 63.2% (the classic Rosin-Rammler property).

        Args:
            percent_passing: Target cumulative percent passing (0-100).

        Returns:
            Particle size (microns) predicted by the fitted model.
        """
        if not (0 < percent_passing < 100):
            raise ValueError(f"percent_passing must be in (0, 100), got {percent_passing}")
        return self.k * math.log(100.0 / (100.0 - percent_passing)) ** (1.0 / self.n)

    def d80(self) -> float:
        """Model 80% passing size: k * (ln 5)^(1/n)."""
        return self.d_size(80.0)

    def d50(self) -> float:
        """Model median size: k * (ln 2)^(1/n)."""
        return self.d_size(50.0)


@dataclass
class GaudinSchumannResult:
    """Result of Gaudin-Schumann model fitting.

    Attributes:
        k: Maximum particle size (microns).
        m: Distribution modulus (dimensionless).
        sizes: Particle sizes used for fitting (microns).
        fitted_values: Fitted cumulative percent passing values.
        r_squared: Coefficient of determination (R²).
    """

    k: float
    m: float
    sizes: list[float]
    fitted_values: list[float]
    r_squared: float

    def to_dataframe(self) -> pd.DataFrame:
        pd = import_pandas()
        return pd.DataFrame(
            {
                "Size (microns)": self.sizes,
                "% Passing (GGS)": self.fitted_values,
            }
        )

    def d_size(self, percent_passing: float) -> float:
        """Size at a given cumulative percent passing, from the fitted model.

        Analytic inverse of F(x) = 100*(x/k)^m:
            x = k * (F/100)^(1/m)
        e.g. P80 = k * 0.8^(1/m) (myengineeringtools.com, Gaudin-Schuhmann
        distribution parameters reference sheet).

        Args:
            percent_passing: Target cumulative percent passing (0-100).

        Returns:
            Particle size (microns) predicted by the fitted model.
        """
        if not (0 < percent_passing < 100):
            raise ValueError(f"percent_passing must be in (0, 100), got {percent_passing}")
        return self.k * (percent_passing / 100.0) ** (1.0 / self.m)

    def d80(self) -> float:
        """Model 80% passing size: k * 0.8^(1/m)."""
        return self.d_size(80.0)

    def d50(self) -> float:
        """Model median size: k * 0.5^(1/m)."""
        return self.d_size(50.0)


@dataclass
class FlotationKineticsResult:
    """Result of fitting a batch flotation kinetics model.

    Attributes:
        model: Model name ('Garcia-Zuniga (first-order)' or 'Klimpel').
        r_max: Ultimate recovery R-infinity (%).
        k: Flotation rate constant (1/min).
        times: Flotation times used for fitting (min).
        fitted_values: Fitted cumulative recovery values (%).
        r_squared: Coefficient of determination (R^2).
    """

    model: str
    r_max: float
    k: float
    times: list[float]
    fitted_values: list[float]
    r_squared: float

    def recovery_at(self, time: float) -> float:
        """Cumulative recovery (%) predicted by the fitted model at a time (min)."""
        if time < 0:
            raise ValueError(f"time must be >= 0, got {time}")
        if time == 0:
            return 0.0
        kt = self.k * time
        if self.model.startswith("Klimpel"):
            return self.r_max * (1.0 - (1.0 - math.exp(-kt)) / kt)
        return self.r_max * (1.0 - math.exp(-kt))

    def to_dataframe(self) -> pd.DataFrame:
        pd = import_pandas()
        return pd.DataFrame(
            {
                "Time (min)": self.times,
                "% Recovery (fitted)": self.fitted_values,
            }
        )
