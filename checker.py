
import argparse

from src.loader import load_data_pack
from src.flags import save_flags
from src.sensor_checks import check_sensors

from src.gps_checks import (
    read_gps,
    correct_clock,
    check_gps_location,
    check_gps_quality
)

from src.integrity_checks import (
    remove_exact_duplicates,
    check_integrity
)

from src.calibration_checks import check_calibration
from src.context_checks import check_context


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
    cleaned_weather = {}

    print("=" * 60)
    print("RIDGELINE WEATHER NETWORK QUALITY CHECKER")
    print("=" * 60)

    print(f"\nLoaded {len(weather)} weather stations")

    # =====================================
    # INDIVIDUAL STATION CHECKS
    # =====================================

    for _, station in stations.iterrows():

        station_id = station["station_id"]

        interval = int(
            station["logger_interval_min"]
        )

        df = weather[station_id].copy()

        print(f"\nChecking {station_id}...")

        # Remove identical duplicate records
        df = remove_exact_duplicates(
            station_id,
            df,
            interval,
            flags
        )

        # GPS checks
        if station_id in gps_files:

            gps = read_gps(
                gps_files[station_id]
            )

            df = correct_clock(
                station_id,
                df,
                gps,
                interval,
                flags
            )

            check_gps_location(
                station,
                gps,
                flags
            )

            check_gps_quality(
                station_id,
                gps_files[station_id],
                flags
            )

        else:
            print("Warning: GPS file unavailable")

        # Data integrity checks
        df = check_integrity(
            station_id,
            df,
            interval,
            flags
        )

        # Temperature and humidity checks
        check_sensors(
            station_id,
            df,
            interval,
            flags
        )

        # Store cleaned station data
        cleaned_weather[station_id] = df

        print("Checks completed.")

    print("\nIndividual station flags:", len(flags))

    # =====================================
    # NETWORK CALIBRATION CHECKS
    # =====================================

    print("\nRunning calibration checks...")

    calibration_flags = []

    check_calibration(
        stations,
        cleaned_weather,
        calibration_flags
    )

    print("Calibration flags:", len(calibration_flags))

    # Add calibration findings to main list
    flags.extend(calibration_flags)

    # =====================================
    # ENVIRONMENTAL CONTEXT CHECKS
    # =====================================

    print("\nRunning environmental context checks...")

    previous_count = len(flags)

    check_context(
        stations,
        cleaned_weather,
        maintenance,
        flags
    )

    print(
        "Context flags:",
        len(flags) - previous_count
    )

    # =====================================
    # SAVE FINAL RESULTS
    # =====================================

    result = save_flags(flags)

    print("\n" + "=" * 60)
    print("CHECKER COMPLETED")
    print("=" * 60)

    print("Total flags:", len(result))
    print("Output file: flags.csv")

    if not result.empty:

        print("\nActions:")
        print(result["action"].value_counts())

        print("\nFlags by station:")
        print(result["station_id"].value_counts())


if __name__ == "__main__":
    main()
