import pytest
from app.bot_logic import calc_pet_stats, parse_cooldown_seconds


@pytest.mark.parametrize(
    "energy,hours,expected",
    [
        (50, 0.0, 50),
        (50, 1.0, 60),
        (50, 2.5, 75),
        (50, 24.0, 100),  # потолок max_energy=100
        (0, 0.5, 5),
    ],
)
def test_calc_pet_stats_parametrized(energy, hours, expected):
    assert calc_pet_stats(energy, hours) == expected


@pytest.mark.parametrize("bad_hours", [-0.1, -5.0])
def test_calc_pet_stats_negative_hours_raises(bad_hours):
    with pytest.raises(ValueError):
        calc_pet_stats(50, bad_hours)


@pytest.mark.parametrize(
    "raw,expected_sec",
    [
        ("30s", 30),
        (" 5m ", 300),
        ("2h", 7200),
    ],
)
def test_parse_cooldown_valid(raw, expected_sec):
    assert parse_cooldown_seconds(raw) == expected_sec


@pytest.mark.parametrize("bad_raw", ["", "0s", "-10m", "abc", "10d"])
def test_parse_cooldown_invalid(bad_raw):
    with pytest.raises(ValueError):
        parse_cooldown_seconds(bad_raw)


def test_time_mocked_via_monkeypatch(monkeypatch):
    monkeypatch.setattr("time.time", lambda: 1_700_003_600.0)
    import time

    elapsed = (time.time() - 1_700_000_000.0) / 3600.0
    assert calc_pet_stats(20, elapsed) == 30