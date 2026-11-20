"""Tests para el módulo de recuperación."""

import pytest

from metalurgia.recovery import metal_recovery

# The v0.1 function is deprecated (record 024); these legacy tests still cover it.
pytestmark = pytest.mark.filterwarnings(
    "ignore:metalurgia.metal_recovery is deprecated:DeprecationWarning"
)


def test_typical_recovery():
    # Feed=1%, Tail=0.1%, Conc=25%
    rec = metal_recovery(1.0, 0.1, 25.0)
    assert 90 < rec < 100


def test_perfect_recovery():
    # Si tail_law = 0, recuperación = 100%
    assert metal_recovery(1.0, 0.0, 25.0) == 100.0


def test_no_upgrade():
    # Si conc_law = feed_law, algo anda mal pero la fórmula debe dar 100%
    rec = metal_recovery(1.0, 0.5, 1.0)
    assert rec == 100.0
