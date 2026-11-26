"""Warnings and exceptions shared by the whole library.

The behaviour they encode is fixed by ROADMAP section 3.4:

- A physically impossible input (negative flow, fractions that do not add up to 1)
  raises the built-in :class:`ValueError`, with a message that names the argument
  and says why it is invalid. No custom class is used, so callers can rely on the
  standard exception.
- A valid input outside the validity range of a model is still calculated; the
  result reports it in ``validity.issues`` and a :class:`ModelRangeWarning` is
  emitted.
- An iterative solver or fit that does not converge (today the reconciliation and the
  nonlinear size-distribution fits) raises :class:`ConvergenceError`, which carries the
  iteration count, the final residual and, for a circuit solver, the tear streams.
"""

from __future__ import annotations

from collections.abc import Iterable

__all__ = ["ConvergenceError", "ModelRangeWarning"]


class ModelRangeWarning(UserWarning):
    """A model was evaluated outside its declared validity range.

    The calculation is still carried out and returned. The structured detail lives in
    the result's validity report; this warning only makes the condition visible to
    callers that do not inspect it. Filter it with the standard :mod:`warnings`
    machinery, e.g. ``warnings.simplefilter("error", ModelRangeWarning)`` to turn
    out-of-range evaluations into hard failures.
    """


class ConvergenceError(RuntimeError):
    """An iterative solver stopped without reaching its convergence tolerance.

    Args:
        iterations: Number of iterations performed before stopping.
        residual: Residual at the last iteration (solver-specific norm).
        tear_streams: Names of the tear (cut) streams being iterated on.
        message: Optional extra context; it is prefixed to the standard message.

    Attributes:
        iterations: Number of iterations performed before stopping.
        residual: Residual at the last iteration.
        tear_streams: Names of the tear streams, as a tuple.
    """

    def __init__(
        self,
        *,
        iterations: int,
        residual: float,
        tear_streams: Iterable[str] = (),
        message: str = "",
    ) -> None:
        self.iterations = int(iterations)
        self.residual = float(residual)
        self.tear_streams: tuple[str, ...] = tuple(tear_streams)
        self.message = message
        super().__init__(self._format())

    def _format(self) -> str:
        streams = ", ".join(self.tear_streams) if self.tear_streams else "none"
        text = (
            f"solver did not converge after {self.iterations} iterations "
            f"(residual {self.residual:.3e}; tear streams: {streams})"
        )
        return f"{self.message}: {text}" if self.message else text

    def __reduce__(self) -> tuple[object, ...]:
        # Exceptions are pickled as cls(*args); the keyword-only constructor needs a
        # custom reduction so the error survives multiprocessing and similar transports.
        return (
            _rebuild_convergence_error,
            (self.iterations, self.residual, self.tear_streams, self.message),
        )


def _rebuild_convergence_error(
    iterations: int, residual: float, tear_streams: tuple[str, ...], message: str
) -> ConvergenceError:
    return ConvergenceError(
        iterations=iterations, residual=residual, tear_streams=tear_streams, message=message
    )
