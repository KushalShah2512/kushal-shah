
import pandas as pd
import pytest

from src.flags import continuous_periods
from src.sensor_checks import check_sensors
from src.integrity_checks import (
    remove_exact_duplicates,
    check_integrity
)
from src.gps_checks import correct_clock
from src.calibration_checks import find_change


# Create artificial weather data
def make_weather(rows=144):

    return pd.DataFrame({
        "timestamp_utc": pd.date_range(
            "2026-06-01",
            periods=rows,
            freq="10min"
        ),
        "temp_c": 20.0,
        "rh_pct": 55.0,
        "pressure_hpa": 850.0,
        "wind_kmh": 12.0,
        "wind_dir_deg": 180,
        "rain_mm": 0.0,
        "ghi_wm2": 0,
        "source_row": range(rows)
    })


# TEST 1: Normal data should not be flagged
def test_normal_weather():

    df = make_weather()
    flags = []

    check_sensors("TEST01", df, 10, flags)

    assert len(flags) == 0


# TEST 2: Detect an isolated temperature spike
def test_temperature_spike():

    df = make_weather()

    df.loc[50, "temp_c"] = 72.0

    flags = []

    check_sensors("TEST02", df, 10, flags)

    assert len(flags) == 1
    assert flags[0]["channel"] == "temp_c"
    assert flags[0]["action"] == "exclude"


# TEST 3: Detect invalid humidity
def test_invalid_humidity():

    df = make_weather()

    df.loc[25, "rh_pct"] = 110

    flags = []

    check_sensors("TEST03", df, 10, flags)

    assert len(flags) == 1
    assert flags[0]["channel"] == "rh_pct"


# TEST 4: Genuine saturated humidity is retained
def test_natural_high_humidity():

    df = make_weather()

    df["rh_pct"] = 100
    df["temp_c"] = 5

    flags = []

    check_sensors("TEST04", df, 10, flags)

    assert len(flags) == 0


# TEST 5: Detect sustained humidity malfunction
def test_humidity_malfunction():

    df = make_weather()

    df["rh_pct"] = 103
    df["ghi_wm2"] = 600
    df.loc[72:, "temp_c"] = 35

    flags = []

    check_sensors("TEST05", df, 10, flags)

    assert len(flags) == 1
    assert flags[0]["action"] == "exclude"
    assert "Sustained" in flags[0]["issue"]


# TEST 6: Remove identical duplicate records
def test_duplicate_records():

    df = make_weather()

    df = pd.concat(
        [df, df.iloc[20:25]],
        ignore_index=True
    )

    flags = []

    cleaned = remove_exact_duplicates(
        "TEST06", df, 10, flags
    )

    assert len(cleaned) == 144
    assert len(flags) == 1
    assert flags[0]["action"] == "correct"


# TEST 7: Detect missing observations
def test_missing_records():

    df = make_weather()

    df = df.drop(index=range(30, 36))

    flags = []

    check_integrity(
        "TEST07", df, 10, flags
    )

    assert len(flags) == 1
    assert flags[0]["issue"] == "Missing observations"
    assert "6 expected" in flags[0]["note"]


# TEST 8: Conflicting timestamps are not exact duplicates
def test_conflicting_timestamps():

    df = make_weather()

    extra = df.iloc[[20]].copy()
    extra["temp_c"] = 35

    df = pd.concat(
        [df, extra],
        ignore_index=True
    )

    flags = []

    cleaned = remove_exact_duplicates(
        "TEST08", df, 10, flags
    )

    assert len(cleaned) == 145

    check_integrity(
        "TEST08", cleaned, 10, flags
    )

    assert any(
        flag["issue"] == "Conflicting timestamps"
        for flag in flags
    )


# TEST 9: Group consecutive anomalies
def test_continuous_periods():

    times = pd.to_datetime([
        "2026-06-01 10:00",
        "2026-06-01 10:10",
        "2026-06-01 10:20",
        "2026-06-01 12:00"
    ])

    periods = continuous_periods(times, 10)

    assert len(periods) == 2
    assert periods[0][2] == 3
    assert periods[1][2] == 1


# TEST 10: Correct a different GPS clock offset
def test_gps_clock_correction():

    df = make_weather(288)

    original = df["timestamp_utc"].copy()

    # Introduce a two-hour clock error
    df.loc[144:, "timestamp_utc"] -= (
        pd.Timedelta(hours=2)
    )

    gps_times = original.iloc[::6].reset_index(
        drop=True
    )

    gps = pd.DataFrame({
        "gps_time": gps_times,
        "offset": [
            0 if t < original.iloc[144] else 120
            for t in gps_times
        ]
    })

    flags = []

    corrected = correct_clock(
        "TEST10", df, gps, 10, flags
    )

    assert len(flags) == 1
    assert flags[0]["action"] == "correct"

    assert corrected["timestamp_utc"].equals(
        original
    )


# TEST 11: Detect a persistent calibration change
def test_calibration_change():

    times = pd.date_range(
        "2026-07-01",
        periods=30,
        freq="D"
    )

    values = pd.Series(
        [2.0] * 15 + [9.0] * 15,
        index=times
    )

    result = find_change(values)

    assert result is not None
    assert result["change"] == pytest.approx(7.0)


# TEST 12: Stable calibration should not show a change
def test_stable_calibration():

    times = pd.date_range(
        "2026-07-01",
        periods=30,
        freq="D"
    )

    values = pd.Series(
        [3.0] * 30,
        index=times
    )

    result = find_change(values)

    assert result is None
