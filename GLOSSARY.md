# metalurgia

The vocabulary of this library: one word per concept, so that people and agents read a
result the same way. Explanations for newcomers are in `docs/en/domain-concepts.md`.

## Streams and products

**Percent solids**:
The mass of dry solids per 100 units of mass of slurry.
_Avoid_: solids w/w, sol, pulp solids

**Solids density**:
The density of the dry solids, in t/m³.
_Avoid_: specific gravity, SG

**Underflow** / **Overflow**:
The coarse and the fine product of a classifier.
_Avoid_: coarse product, fine product, sands, slimes

**Concentrate** / **Tail**:
The valuable product and the reject of a separator.
_Avoid_: tailing, tailings, reject

## Classification

**Partition number**:
The fraction of one size class of the feed that reports to a given product; unqualified,
to the underflow. The partition curve is the partition number against particle size.
_Avoid_: efficiency, efficiency curve, Tromp curve, classification curve

**Sharpness**:
How steep a partition curve is. Each model has its own sharpness parameter (`m` in Plitt,
`alpha` in Whiten).
_Avoid_: alpha for any other quantity, slope

**Sharpness index**:
The ratio d25/d75 of a partition curve.
_Avoid_: SI without definition

## Mass balance

**Split**:
The fraction of the solids or of the water of the feed that reports to a product.
_Avoid_: yield, mass pull, water recovery, solids recovery

**Recovery**:
The fraction of one element (a metal) of the feed that reports to a product.
_Avoid_: distribution

**Circulating load** (Spanish: carga circulante):
The solids flow returned to the mill by the classifier of a closed grinding circuit (the
underflow) divided by the solids flow of the circuit product (the overflow, equal to the
new feed at steady state): U/O, a ratio (1.6 is 160 %).
_Avoid_: circulating load ratio, recirculation, U/F (that is the split to the underflow)

**Mass balance**:
The whole calculation that makes the flows and compositions of a circuit conserve mass at
every node.
_Avoid_: balance (alone, for a result)

**Reconciled value**:
A measurement after the least adjustment, within its errors, that closes every balance.
A **reconciled stream** is a stream built from reconciled values.
_Avoid_: balanced value, balanced stream, adjusted value

**Basis**:
The flow held fixed to set the scale of a mass balance.
_Avoid_: basis for any other meaning (such as the form of a size distribution)

**Significance level**:
The probability of flagging a correct measurement or model as wrong in a statistical test.
_Avoid_: alpha

## Comminution

**F80** / **P80**:
The size, in µm, that 80 % of the feed / of the product passes. For a closed grinding
circuit, the circuit feed (the new feed) and the circuit product (the classifier overflow).
_Avoid_: d80 for a feed or a product, F and P without the 80

**Throughput**:
The dry solids flow treated by a mill or a circuit (its new feed), in metric t/h.
_Avoid_: tonnage, capacity, feed rate

**Specific energy**:
The energy used per tonne of dry solids, in kWh per metric tonne: the power at the mill
pinion divided by the throughput.
_Avoid_: specific power, energy consumption (without "per tonne")

**Work index**:
The ore hardness parameter of Bond's equation, in kWh per metric tonne: the specific
energy that takes the ore from a very large size to a P80 of 100 µm. Unqualified, the
laboratory value (Bond ball mill, rod mill or crushing test).
_Avoid_: Bond index, grindability (the grams per revolution of the laboratory test), kWh
per short ton without saying so

**Operating work index**:
The work index back-calculated from the specific energy, F80 and P80 measured on an
operating mill or circuit. The laboratory work index divided by it is the work index
efficiency ratio (below 1, the circuit uses more energy than the Bond standard).
_Avoid_: Wio without definition, field work index

## Flotation

**Rate constant** (Spanish: constante cinética):
The constant k of first-order flotation kinetics, in 1/min: the rate at which the
floatable mass leaves the pulp divided by that mass. In Klimpel's model the argument of the
same name is the maximum rate constant K of a rectangular distribution of rate constants
(from 0 to K), not comparable with a first-order k.
_Avoid_: flotation rate, kinetic constant, k in 1/s or 1/h

**Maximum recovery** (Spanish: recuperación máxima):
The recovery R∞ that a flotation test approaches after an infinite time, in %
(first-order or Klimpel model).
_Avoid_: Rmax, ultimate recovery, equilibrium recovery

**Residence time** (Spanish: tiempo de residencia):
The mean time the pulp spends in a cell or a bank, in min: the pulp volume (without the
air) divided by the volumetric flow of pulp. In a batch test, the flotation time.
_Avoid_: retention time

**Cell** / **Bank** (Spanish: celda / banco):
A cell is one flotation tank with its mechanism; a bank is a series of cells in which the
tail of each cell feeds the next one.
_Avoid_: machine or tank for a cell; row or line for a bank

**Gas holdup** (Spanish: retención de gas):
The volume of air in the aerated pulp of a flotation cell, in % of that volume.
_Avoid_: air content, pulp expansion (the factor it gives)

## Trust

**Verification level**:
How faithfully the code reproduces its published source: N0 (implemented and tested),
N1 (reproduces a worked example), N2 (also matches reference software).
_Avoid_: maturity, validation level

**Validated**:
Compared with measured plant data. Nothing in this library is validated unless its model
says so.
_Avoid_: validated for a check against a book or a program (that is verified)
