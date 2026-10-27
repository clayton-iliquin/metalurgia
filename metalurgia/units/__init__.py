"""Equipment (unit) models built on the common ``Unit`` interface.

Every unit takes ``Stream`` objects and returns a ``UnitResult`` with the product
streams, equipment quantities and a validity report; parameters are immutable objects
kept separate from the unit (ROADMAP section 3.3). Models are grouped by family in
subpackages (classification, comminution, flotation...).

Filled from milestone H2 (interface and classification) onwards: mills in H3, the
remaining families in H5 and dynamic models in H7. Empty in H0.
"""
