"""Process-stream core: size series, streams and their basic operations.

Will hold ``SizeSeries`` (sieve series in µm, descending), ``Stream`` (primary
quantities only: solids per size class in t/h, water in m³/h, solids density in t/m³
and optional assays per class) with its derived properties (percent solids, pulp
density, P80...), and the basic operations: mixing, splitting by fraction or by a
partition curve, adding or removing water. The slurry properties and granulometry of
v0.1 are ported here.

Filled in milestone H1 (ROADMAP section 8). Empty in H0.
"""
