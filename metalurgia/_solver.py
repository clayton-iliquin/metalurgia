"""Linear system solver for metallurgical balances."""

import numpy as np


def solve_linear_system(
    a: np.ndarray, b: np.ndarray
) -> np.ndarray:
    """Solve the linear system Ax = b.

    Args:
        a: Coefficient matrix (n x n).
        b: Right-hand side vector (n,).

    Returns:
        Solution vector x (n,).

    Raises:
        ValueError: If the matrix is singular (determinant = 0).
    """
    a = np.asarray(a, dtype=float)
    b = np.asarray(b, dtype=float)

    # Check for singular or near-singular matrix.
    # A condition number above 1e12 indicates the system is ill-conditioned,
    # meaning small changes in assays would produce very different results.
    det = np.linalg.det(a)
    if det == 0:
        raise ValueError(
            "The coefficient matrix is singular. "
            "Verify that the assays are not linearly dependent."
        )
    cond = np.linalg.cond(a)
    if cond > 1e12:
        raise ValueError(
            f"The coefficient matrix is ill-conditioned (condition number: {cond:.1e}). "
            "The assays may be nearly linearly dependent."
        )

    return np.linalg.solve(a, b)
