"""Flowsheets: units, streams and connections, and the steady-state circuit solver.

Will hold ``Flowsheet`` and the solver for circuits with recycle (successive
substitution with Wegstein acceleration and tear-stream detection), raising
:class:`metalurgia.errors.ConvergenceError` when it does not converge.

Filled in milestone H3 (iteration 3b). Empty in H0.
"""
