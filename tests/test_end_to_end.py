
from pathlib import Path
import subprocess
import sys

import pandas as pd


def test_checker_on_unseen_pack(tmp_path):

    root = Path(__file__).resolve().parent.parent

    pack = tmp_path / "synthetic_pack"

    pack.mkdir()

    (pack / "data").mkdir()
    (pack / "gps").mkdir()

    # Artificial station metadata
    stations = pd.DataFrame({
        "station_id": ["TEST_A", "TEST_B"],
        "name": ["Test Station A", "Test Station B"],
        "lat": [40.0, 40.1],
        "lon": [-105.0, -105.1],
        "elevation_m": [1500, 1550],
        "installed": ["2024-01-01", "2024-01-01"],
        "logger_interval_min": [10, 10]
    })

    stations.to_csv(
        pack / "stations.csv",
        index=False
    )

    times = pd.date_range(
        "2026-08-01",
        periods=288,
        freq="10min"
    )

    # Create normal weather observations
    normal = pd.DataFrame({
        "timestamp_utc": times,
        "temp_c": 21.0,
        "rh_pct": 60.0,
        "pressure_hpa": 850.0,
        "wind_kmh": 10.0,
        "wind_dir_deg": 180,
        "rain_mm": 0.0,
        "ghi_wm2": 0
    })

    faulty = normal.copy()

    # Introduce temperature spike
    faulty.loc[20, "temp_c"] = 78.0

    # Introduce invalid humidity
    faulty.loc[40, "rh_pct"] = 112.0

    # Remove five consecutive observations
    faulty = faulty.drop(
        index=range(80, 85)
    )

    # Add identical duplicate observations
    faulty = pd.concat(
        [faulty, faulty.iloc[100:105]],
        ignore_index=True
    )

    faulty["timestamp_utc"] = (
        faulty["timestamp_utc"]
        .dt.strftime("%Y-%m-%d %H:%M")
    )

    normal["timestamp_utc"] = (
        normal["timestamp_utc"]
        .dt.strftime("%Y-%m-%d %H:%M")
    )

    faulty.to_csv(
        pack / "data" / "TEST_A.csv",
        index=False
    )

    normal.to_csv(
        pack / "data" / "TEST_B.csv",
        index=False
    )

    (pack / "maintenance_log.md").write_text(
        "# Synthetic maintenance log\n",
        encoding="utf-8"
    )

    # Execute the real checker as a command
    result = subprocess.run(
        [
            sys.executable,
            str(root / "checker.py"),
            str(pack)
        ],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        timeout=60
    )

    assert result.returncode == 0, result.stderr

    output = tmp_path / "flags.csv"

    assert output.exists()

    flags = pd.read_csv(output)

    # Verify required output format
    assert list(flags.columns) == [
        "station_id",
        "channel",
        "start_utc",
        "end_utc",
        "issue",
        "action",
        "note"
    ]

    # Verify all four artificial problems
    assert len(flags) == 4

    assert "Isolated temperature spike" in (
        flags["issue"].values
    )

    assert "Humidity outside valid range" in (
        flags["issue"].values
    )

    assert "Missing observations" in (
        flags["issue"].values
    )

    assert "Repeated identical observations" in (
        flags["issue"].values
    )

    # Normal station must not be flagged
    assert set(flags["station_id"]) == {
        "TEST_A"
    }

    # Verify action counts
    assert (
        flags["action"] == "exclude"
    ).sum() == 3

    assert (
        flags["action"] == "correct"
    ).sum() == 1
