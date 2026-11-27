# Domain Concepts for Non-Metallurgists

This page explains the metallurgical concepts used in the library. You don't need to be a metallurgist to contribute code, but understanding these terms will help you reason about what the formulas compute and why the results make sense.

---

## Ore and Slurry

**Ore** is the rock containing valuable minerals (e.g. copper, gold, zinc). It is mined, crushed, and ground into fine particles.

**Slurry** (or **pulp**) is a mixture of ground ore and water. Almost every operation in mineral processing works with slurry, not dry ore. A slurry is described by:

- **Percent solids (w/w):** the weight fraction of dry ore in the slurry. A slurry with 65% solids means 65 kg of ore per 100 kg of slurry.
- **Density (ton/m³):** mass per unit volume of the slurry. Pure water = 1.0; typical slurries range from 1.2 to 2.0.
- **Specific gravity (SG):** density of the dry mineral relative to water. For example, SG = 2.7 means the ore weighs 2.7 ton/m³ when perfectly dry and compact.

These three properties are mathematically linked (see `metalurgia.core.pulp`), so knowing any two lets you compute the third. A pulp is never lighter than water nor heavier than the dry solids, so a measured pulp density outside [1, SG] is rejected as impossible.

---

## Process Streams

In the library a **stream** (`metalurgia.core.Stream`) is everything flowing in one pipe or launder: dry solids split into **size classes** (t/h per class), water (m³/h), the density of the solids (t/m³) and, optionally, **assays** by size class and element (`%`, `g/t` or `ppm`). Only these primary quantities are stored; percent solids, pulp density, P80 and global assays are computed from them, so they can never disagree.

The size classes come from a **sieve series** (`SizeSeries`): `n` sieves, coarsest first, give `n + 1` classes. Class 0 is what stays on the coarsest sieve, class `i` passes sieve `i − 1` and stays on sieve `i`, and the last class is the **pan** (finer than the smallest sieve). The standard series are geometric: √2 between sieves, or the Tyler series anchored at 200 mesh = 74 µm.

---

## Mass Balance

The fundamental principle: **mass in = mass out** for any steady-state process. If 100 tph of dry ore enters a mill, 100 tph must exit. This applies to total mass, water, and each individual element.

Every function in this library enforces mass conservation. If the output doesn't add up, something is wrong with the inputs.

---

## Grinding

**Grinding** (or **milling**) is the process of reducing ore particle size using rotating cylindrical mills filled with steel balls or the ore itself.

### Mill types

- **Ball mill:** uses steel balls as grinding media. Receives relatively fine feed.
- **SAG mill (Semi-Autogenous Grinding):** uses a combination of steel balls and large ore rocks. Receives coarse feed directly from the crusher.

### Circuits

A grinding **circuit** is the closed loop of mill + classifier. The classifier separates fine particles (product) from coarse particles (returned to the mill for more grinding).

| Circuit | Flow path | When used |
|---------|-----------|-----------|
| **Direct** | Fresh feed → Mill → Cyclone | Simple circuits |
| **Reverse** | Fresh feed → Cyclone → Mill (underflow only) | When fresh feed has enough fines |
| **D-SAG** | Fresh feed → SAG → Trommel → Ball mill (reverse) → Cyclone | Large-scale operations |

### Circulating load

The **circulating load (CC)** is the ratio of recirculated material to the product stream. A CC of 2.5 means 2.5 tons recirculate for every 1 ton of final product. Typical values range from 1.5 to 4.0.

It is calculated from the percent solids in the three cyclone streams (overflow, underflow, feed) using the solids dilution formula.

---

## Hydrocyclone

A **hydrocyclone** is a conical device that uses centrifugal force to classify particles by size:

- **Feed:** slurry pumped in tangentially.
- **Overflow:** fine particles and most of the water (the product in grinding circuits).
- **Underflow:** coarse particles with less water (returned to the mill).

The hydrocyclone has no moving parts — separation happens purely from the fluid vortex.

---

## Concentration

**Concentration** is the process of separating valuable minerals from waste rock (**gangue**). The input is the ground ore; the outputs are:

- **Concentrate:** enriched stream with high metal content. Sent to a smelter or refinery.
- **Tail (tailings):** depleted waste stream. Sent to a tailings dam.

### Key terms

- **Assay:** the concentration of a metal in a stream, expressed as % (e.g. 1.5% Cu in the feed).
- **Distribution:** what fraction (%) of the total metal reports to each output stream. If 95% of the copper goes to the concentrate, the distribution to concentrate is 95%.
- **Ratio of concentration:** how many tons of feed are needed to produce one ton of concentrate. A ratio of 20:1 means 20 tons of ore produce 1 ton of concentrate.
- **Recovery:** the percentage of the valuable metal captured in the concentrate (see `recovery.py`).

### Multi-product balances

When ore contains multiple valuable metals (e.g. copper, lead, zinc), the plant may produce multiple concentrates — one for each metal. The balance becomes a system of linear equations solved via linear algebra (see `concentration.py`).

---

## Particle Size Distribution (Granulometry)

After grinding, the particle sizes are not uniform — they follow a distribution. This is measured by **sieve analysis**: passing the sample through a stack of screens with decreasing mesh sizes and weighing what is retained on each.

The result is a **granulometric curve**: cumulative % passing vs. particle size (in microns).

### Models

Two empirical models are commonly used to fit granulometric data:

- **Rosin-Rammler:** F(x) = 100 × (1 - exp(-(x/k)^n)). The parameters k (characteristic size) and n (uniformity index) describe the distribution shape.
- **Gaudin-Schumann:** F(x) = 100 × (x/k)^m. Simpler power-law model. Works well for narrower size ranges.

Both are fitted by linearizing the equation and applying least-squares regression (see `metalurgia.core.psd` and the model cards in `docs/models/`).

### Characteristic sizes (D80, P80, F80, D50)

A single number is often used to summarize the whole distribution: the **80% passing size** is the screen size through which 80% of the mass would pass. It is called **F80** when describing a feed stream, **P80** for a product stream, and **D80** generically. The **D50** (median size) splits the mass in half.

The P80 is the standard size descriptor in comminution: Bond's energy equations and most circuit-efficiency methods take F80 and P80 as inputs. In practice it is found by interpolating between the two sieves that bracket 80% passing. The library makes the interpolation explicit: log-log by default (exact for a Gaudin-Schuhmann distribution, and the method Moly-Cop Tools uses), with semi-log and linear as options. It never extrapolates beyond the sieve series. See `Stream.passing_size_um()` and the model card `docs/models/core.psd.interpolation.md`.

---

## Flotation Kinetics

**Froth flotation** is the main concentration process for sulfide ores: air bubbles are dispersed in the pulp and chemically conditioned valuable particles attach to them and float to the surface as froth, which is skimmed off as concentrate.

Recovery is not instantaneous — it builds up over time, fast at first and then leveling off. Batch laboratory tests measure cumulative recovery at increasing flotation times, and **kinetics models** are fitted to that data:

- **Garcia-Zuniga (1935), classical first-order:** R(t) = Rmax×(1 − e^(−kt)). The oldest and simplest model, proposed in Chile.
- **Klimpel (1980), rectangular distribution:** R(t) = Rmax×[1 − (1 − e^(−Kt))/(Kt)]. Assumes particles have a spread of floatabilities instead of a single rate constant: rate constants spread evenly from 0 to a maximum K (WILLS2016 Eq. 12.53, p. 323) — see `metalurgia.calc.fit_klimpel()`.

The two fitted parameters are what metallurgists compare between reagent schemes, grinds, and ore types: **Rmax** (ultimate recovery, %) tells *how much* can be recovered, and **k** (rate constant, 1/min) tells *how fast*.

### From the lab to the plant

Industrial flotation happens in a **bank**: a row of cells connected in series, where the tails of one cell feed the next. Each cell behaves approximately as a perfectly mixed reactor, so for the same total residence time, more cells in series recover more (the tanks-in-series model, approaching plug flow as N grows). This is why plants use many small cells instead of one big one — see `metalurgia.calc.bank_recovery_pct()`.

---

## Comminution Energy (Bond's Law)

**Comminution** is the collective name for crushing and grinding — breaking rock into smaller particles. It is the largest energy consumer in a concentrator plant, which is why predicting its energy demand matters so much.

**Bond's third theory** (Fred Bond, 1952/1961) states that the energy needed to grind a tonne of ore is proportional to the difference of the inverse square roots of the product and feed sizes:

> W = Wi × (10/√P80 − 10/√F80)

where W is the specific energy (kWh/t), and F80/P80 are the feed and product 80% passing sizes in microns.

### Work index (Wi)

The **Bond work index** is the ore's resistance to grinding, expressed as kWh/t. Conceptually it is the energy to reduce the ore from infinite size down to P80 = 100 µm. It is measured in standardized laboratory tests (Bond ball mill, rod mill, and impact crushing tests), each valid over a different size range.

- **Test work index (WiBM, WiRM):** measured in the lab from a grindability test.
- **Operating work index (Wio):** back-calculated from actual plant power, tonnage, F80 and P80.
- **Wi efficiency ratio (WiSTD/Wio):** comparing the two benchmarks how efficiently a circuit uses energy versus the Bond standard circuit (GMG guideline, 2021).

### Mill power

The power a tumbling mill draws depends on its diameter, the volume occupied by the grinding charge, and how fast it turns relative to the **critical speed** — the speed at which centrifugal force pins the media against the shell (Nc = 42.3/√D rpm, D in meters) and grinding stops. Mills run at 65–80% of critical. The Bond / Rowland-Kjos equations in `comminution.py` estimate power per tonne of grinding media.

---

## Units Convention

| Quantity | Unit | Notes |
|----------|------|-------|
| Mass flow | ton/hr (tph) | Dry ore unless stated otherwise |
| Volume flow | m³/hr | |
| Density | ton/m³ | Slurry density |
| Percent solids | % (w/w) | Weight of solids / weight of slurry × 100 |
| Assay | same as input | Library does not convert units (%, g/t, ppm) |
| Particle size | microns (µm) | 1 µm = 0.001 mm |
