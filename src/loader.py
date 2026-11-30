
from pathlib import Path
import pandas as pd


WEATHER_COLUMNS = [
    "timestamp_utc",
    "temp_c",
    "rh_pct",
    "pressure_hpa",
    "wind_kmh",
    "wind_dir_deg",
    "rain_mm",
    "ghi_wm2"
]


def load_data_pack(pack_path):

    pack_path = Path(pack_path)

    if not pack_path.is_dir():
        raise FileNotFoundError(
            f"Data pack not found: {pack_path}"
        )

    metadata_path = pack_path / "stations.csv"

    if not metadata_path.is_file():
        raise FileNotFoundError(
            "stations.csv not found"
        )

    stations = pd.read_csv(metadata_path)

    required_metadata = [
        "station_id",
        "lat",
        "lon",
        "elevation_m",
        "logger_interval_min"
    ]

    for column in required_metadata:

        if column not in stations.columns:
            raise ValueError(
                f"Missing metadata column: {column}"
            )

    if stations["station_id"].duplicated().any():
        raise ValueError("Duplicate station IDs")

    weather = {}

    for station_id in stations["station_id"]:

        file = pack_path / "data" / f"{station_id}.csv"

        if not file.is_file():
            raise FileNotFoundError(
                f"Weather file missing: {file}"
            )

        df = pd.read_csv(file)

        for column in WEATHER_COLUMNS:

            if column not in df.columns:
                raise ValueError(
                    f"{station_id}: Missing {column}"
                )

        # Keep original logger timestamps
        df["logger_timestamp"] = df["timestamp_utc"]

        df["timestamp_utc"] = pd.to_datetime(
            df["timestamp_utc"],
            format="%Y-%m-%d %H:%M",
            errors="coerce"
        )

        # Convert sensor columns to numeric values
        for column in WEATHER_COLUMNS[1:]:

            df[column] = pd.to_numeric(
                df[column],
                errors="coerce"
            )

        # Preserve original file sequence
        df["source_row"] = df.index

        weather[station_id] = df

    gps_dir = pack_path / "gps"

    gps_files = {
        file.stem: file
        for file in gps_dir.glob("*.nmea")
    }

    maintenance_path = pack_path / "maintenance_log.md"

    maintenance = ""

    if maintenance_path.exists():

        maintenance = maintenance_path.read_text(
            encoding="utf-8-sig"
        )

    return stations, weather, gps_files, maintenance
