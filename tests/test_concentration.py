"""Tests para el módulo de concentración."""

import pytest

from metalurgia.concentration import (
    balance_1_concentrate,
    balance_2_concentrates,
    balance_3_concentrates,
)

# Deprecated in P1b (replacement: metalurgia.balance.n_product_balance).
pytestmark = pytest.mark.filterwarnings(
    r"ignore:metalurgia\.balance_[123]_concentrates? is deprecated:DeprecationWarning"
)


class TestBalance1Concentrate:
    def test_mass_conservation(self):
        result = balance_1_concentrate(
            feed_tons=1000,
            feed_humidity=5,
            element="Cu",
            feed_assay=1.0,
            concentrate_assay=25.0,
            tail_assay=0.1,
        )
        feed = result.streams[0]
        conc = result.streams[1]
        tail = result.streams[2]
        assert feed.mass_tons == pytest.approx(conc.mass_tons + tail.mass_tons, rel=1e-4)

    def test_distribution_sums_100(self):
        result = balance_1_concentrate(
            feed_tons=1000,
            feed_humidity=5,
            element="Cu",
            feed_assay=1.0,
            concentrate_assay=25.0,
            tail_assay=0.1,
        )
        conc_dist = result.streams[1].distributions["Cu"]
        tail_dist = result.streams[2].distributions["Cu"]
        assert conc_dist + tail_dist == pytest.approx(100.0, rel=1e-4)

    def test_feed_dry_tons(self):
        result = balance_1_concentrate(
            feed_tons=1000,
            feed_humidity=10,
            element="Au",
            feed_assay=5.0,
            concentrate_assay=50.0,
            tail_assay=1.0,
        )
        assert result.feed_tons_dry == pytest.approx(900.0)

    def test_element_mass_units(self):
        # element_masses debe ser masa * ley / 100 (toneladas de metal),
        # consistente con balance_2_concentrates y balance_3_concentrates
        result = balance_1_concentrate(
            feed_tons=1000,
            feed_humidity=0,
            element="Cu",
            feed_assay=1.0,
            concentrate_assay=25.0,
            tail_assay=0.1,
        )
        feed = result.streams[0]
        assert feed.element_masses["Cu"] == pytest.approx(1000 * 1.0 / 100)

    def test_ratio_is_concentration_ratio(self):
        # ratio = toneladas de alimentación por tonelada de concentrado (F/C),
        # consistente con balance_2_concentrates y balance_3_concentrates
        result = balance_1_concentrate(
            feed_tons=1000,
            feed_humidity=0,
            element="Cu",
            feed_assay=1.0,
            concentrate_assay=25.0,
            tail_assay=0.1,
        )
        feed = result.streams[0]
        conc = result.streams[1]
        assert conc.ratio == pytest.approx(feed.mass_tons / conc.mass_tons)


class TestKeywordOnlyArguments:
    """Los balances rechazan argumentos posicionales (excepto feed_tons):
    las leyes transpuestas darían un balance plausible pero incorrecto."""

    def test_balance_1_rejects_positional(self):
        with pytest.raises(TypeError):
            balance_1_concentrate(1000, 5, "Cu", 1.0, 25.0, 0.1)

    def test_balance_2_rejects_positional(self):
        with pytest.raises(TypeError):
            balance_2_concentrates(
                1000, 5, ("Cu", "Pb"), (1.5, 3.0), (25.0, 1.0), (0.5, 60.0), (0.1, 0.2)
            )

    def test_balance_3_rejects_positional(self):
        with pytest.raises(TypeError):
            balance_3_concentrates(
                1000,
                5,
                ("Cu", "Pb", "Zn"),
                (1.0, 2.0, 3.0),
                (25.0, 1.0, 2.0),
                (0.5, 55.0, 2.0),
                (0.5, 1.0, 50.0),
                (0.1, 0.2, 0.3),
            )


class TestBalance2Concentrates:
    def test_mass_conservation(self):
        result = balance_2_concentrates(
            feed_tons=1000,
            feed_humidity=5,
            elements=("Cu", "Pb"),
            feed_assays=(1.5, 3.0),
            conc1_assays=(25.0, 1.0),
            conc2_assays=(0.5, 60.0),
            tail_assays=(0.1, 0.2),
        )
        total = sum(s.mass_tons for s in result.streams[1:])
        assert result.streams[0].mass_tons == pytest.approx(total, rel=1e-4)

    def test_streams_count(self):
        result = balance_2_concentrates(
            feed_tons=1000,
            feed_humidity=0,
            elements=("Cu", "Pb"),
            feed_assays=(1.5, 3.0),
            conc1_assays=(25.0, 1.0),
            conc2_assays=(0.5, 60.0),
            tail_assays=(0.1, 0.2),
        )
        assert len(result.streams) == 4


class TestBalance3Concentrates:
    def test_mass_conservation(self):
        result = balance_3_concentrates(
            feed_tons=1000,
            feed_humidity=0,
            elements=("Cu", "Pb", "Zn"),
            feed_assays=(1.5, 3.0, 5.0),
            conc1_assays=(25.0, 1.0, 2.0),
            conc2_assays=(0.5, 60.0, 1.0),
            conc3_assays=(0.3, 0.5, 55.0),
            tail_assays=(0.1, 0.2, 0.3),
        )
        total = sum(s.mass_tons for s in result.streams[1:])
        assert result.streams[0].mass_tons == pytest.approx(total, rel=1e-4)

    def test_streams_count(self):
        result = balance_3_concentrates(
            feed_tons=1000,
            feed_humidity=0,
            elements=("Cu", "Pb", "Zn"),
            feed_assays=(1.5, 3.0, 5.0),
            conc1_assays=(25.0, 1.0, 2.0),
            conc2_assays=(0.5, 60.0, 1.0),
            conc3_assays=(0.3, 0.5, 55.0),
            tail_assays=(0.1, 0.2, 0.3),
        )
        assert len(result.streams) == 5

    def test_to_dataframe(self):
        result = balance_3_concentrates(
            feed_tons=1000,
            feed_humidity=0,
            elements=("Cu", "Pb", "Zn"),
            feed_assays=(1.5, 3.0, 5.0),
            conc1_assays=(25.0, 1.0, 2.0),
            conc2_assays=(0.5, 60.0, 1.0),
            conc3_assays=(0.3, 0.5, 55.0),
            tail_assays=(0.1, 0.2, 0.3),
        )
        df = result.to_dataframe()
        assert df.shape[0] == 5
