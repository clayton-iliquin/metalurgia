# Domain Concepts for Non-Metallurgists

This page explains the metallurgical concepts used in the library. You don't need to be a metallurgist to contribute code, but understanding these terms will help you reason about what the formulas compute and why the results make sense.

---

## Ore and Slurry

**Ore** is the rock containing valuable minerals (e.g. copper, gold, zinc). It is mined, crushed, and ground into fine particles.

**Slurry** (or **pulp**) is a mixture of ground ore and water. Almost every operation in mineral processing works with slurry, not dry ore. A slurry is described by:

- **Percent solids (w/w):** the weight fraction of dry ore in the slurry. A slurry with 65% solids means 65 kg of ore per 100 kg of slurry.
- **Density (ton/m³):** mass per unit volume of the slurry. Pure water = 1.0; typical slurries range from 1.2 to 2.0.
- **Specific gravity (SG):** density of the dry mineral relative to water. For example, SG = 2.7 means the ore weighs 2.7 ton/m³ when perfectly dry and compact.

These three properties are mathematically linked (see `conversions.py`), so knowing any two lets you compute the third.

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

Both are fitted by linearizing the equation and applying least-squares regression (see `granulometry/models.py`).

### Characteristic sizes (D80, P80, F80, D50)

A single number is often used to summarize the whole distribution: the **80% passing size** is the screen size through which 80% of the mass would pass. It is called **F80** when describing a feed stream, **P80** for a product stream, and **D80** generically. The **D50** (median size) splits the mass in half.

The P80 is the standard size descriptor in comminution: Bond's energy equations and most circuit-efficiency methods take F80 and P80 as inputs. In practice it is found by interpolating between the two sieves that bracket 80% passing. There is no single mandated interpolation method — the GMG Bond Efficiency guideline (2021) leaves it to each laboratory — so this library lets you choose the interpolation space explicitly (log-log by default, following the Bond / Gaudin-Schumann tradition of PSDs plotting as straight lines on log-log paper). See `GranulometricCurve.d_size()`.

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
