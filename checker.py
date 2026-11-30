
import argparse

from src.loader import load_data_pack
from src.flags import save_flags
from src.sensor_checks import check_sensors


def main():

    parser = argparse.ArgumentParser(
        description="Ridgeline Weather Network Quality Checker"
    )

    parser.add_argument(
        "pack",
        help="Path to the weather data pack folder"
    )

    args = parser.parse_args()

    stations, weather, gps_files, maintenance = (
        load_data_pack(args.pack)
    )

    flags = []

    print("=" * 60)
    print("RIDGELINE WEATHER NETWORK QUALITY CHECKER")
    print("=" * 60)

    print(f"\nLoaded {len(weather)} weather stations")

    for _, station in stations.iterrows():

        station_id = station["station_id"]

        interval = int(
            station["logger_interval_min"]
        )

        df = weather[station_id]

        print(f"Checking {station_id}...")

        # Temporary clean subset for initial sensor checks.
        # Full GPS correction will be implemented next.
        subset = df.drop_duplicates(
            subset=[
                "timestamp_utc",
                "temp_c",
                "rh_pct",
                "pressure_hpa",
                "wind_kmh",
                "wind_dir_deg",
                "rain_mm",
                "ghi_wm2"
            ]
        )

        subset = subset[
            ~subset.duplicated(
                subset=["timestamp_utc"],
                keep=False
            )
        ]

        check_sensors(
            station_id,
            subset,
            interval,
            flags
        )

    result = save_flags(flags)

    print("\n" + "=" * 60)
    print("CHECKER COMPLETED")
    print("=" * 60)

    print("Total flags:", len(result))
    print("Output file: flags.csv")

    if not result.empty:

        print("\nActions:")
        print(result["action"].value_counts())


if __name__ == "__main__":
    main()
