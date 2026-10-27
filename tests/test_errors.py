"""Library-wide warnings and exceptions (ROADMAP 3.4)."""

from __future__ import annotations

import pickle
import warnings

import pytest

import metalurgia
from metalurgia.errors import ConvergenceError, ModelRangeWarning


class TestModelRangeWarning:
    def test_is_a_user_warning(self) -> None:
        assert issubclass(ModelRangeWarning, UserWarning)

    def test_can_be_filtered_into_an_error(self) -> None:
        with warnings.catch_warnings():
            warnings.simplefilter("error", ModelRangeWarning)
            with pytest.raises(ModelRangeWarning, match="feed solids"):
                warnings.warn("feed solids above model range", ModelRangeWarning, stacklevel=1)

    def test_exported_from_package(self) -> None:
        assert metalurgia.ModelRangeWarning is ModelRangeWarning
        assert "ModelRangeWarning" in metalurgia.__all__


class TestConvergenceError:
    def test_carries_iterations_residual_and_tear_streams(self) -> None:
        err = ConvergenceError(iterations=200, residual=3.2e-4, tear_streams=["cyclone_uf"])
        assert err.iterations == 200
        assert err.residual == pytest.approx(3.2e-4)
        assert err.tear_streams == ("cyclone_uf",)

    def test_message_names_iterations_residual_and_streams(self) -> None:
        err = ConvergenceError(
            iterations=50, residual=0.01, tear_streams=("a", "b"), message="ball circuit"
        )
        text = str(err)
        assert text.startswith("ball circuit: ")
        assert "50 iterations" in text
        assert "1.000e-02" in text
        assert "tear streams: a, b" in text

    def test_without_tear_streams(self) -> None:
        assert "tear streams: none" in str(ConvergenceError(iterations=1, residual=1.0))

    def test_is_a_runtime_error(self) -> None:
        with pytest.raises(RuntimeError):
            raise ConvergenceError(iterations=1, residual=1.0)

    def test_arguments_are_keyword_only(self) -> None:
        with pytest.raises(TypeError):
            ConvergenceError(10, 0.1)  # type: ignore[misc]

    def test_survives_pickling(self) -> None:
        err = ConvergenceError(iterations=7, residual=0.5, tear_streams=["x"], message="m")
        clone = pickle.loads(pickle.dumps(err))
        assert isinstance(clone, ConvergenceError)
        assert (clone.iterations, clone.residual, clone.tear_streams, clone.message) == (
            7,
            0.5,
            ("x",),
            "m",
        )
        assert str(clone) == str(err)

    def test_exported_from_package(self) -> None:
        assert metalurgia.ConvergenceError is ConvergenceError
        assert "ConvergenceError" in metalurgia.__all__
