
import pandas as pd

from src.flags import add_flag, continuous_periods
from src.loader import WEATHER_COLUMNS


def remove_exact_duplicates(station_id, df, interval, flags):

    duplicates = df[
        df.duplicated(
            subset=WEATHER_COLUMNS,
            keep="first"
        )
    ]

    periods = continuous_periods(
        duplicates["timestamp_utc"],
        interval
    )

    for start, end, count in periods:

        add_flag(
            flags,
            station_id,
            "all",
            start,
            end,
            "Repeated identical observations",
            "correct",
            (
                f"{count} timestamps contain identical "
                "repeated observations; retain one copy "
                "of each identical record."
            )
        )

    return df.drop_duplicates(
        subset=WEATHER_COLUMNS,
        keep="first"
    ).copy()


def check_integrity(station_id, df, interval, flags):

    df = df.copy()

    invalid_times = df["timestamp_utc"].isna()

    if invalid_times.any():

        print(
            f"Warning: {station_id} has "
            f"{invalid_times.sum()} unparseable timestamps."
        )

    df = df.dropna(subset=["timestamp_utc"])

    # Conflicting timestamps remaining after GPS correction
    conflicts = df.duplicated(
        subset=["timestamp_utc"],
        keep=False
    )

    periods = continuous_periods(
        df.loc[conflicts, "timestamp_utc"],
        interval
    )

    for start, end, count in periods:

        add_flag(
            flags,
            station_id,
            "all",
            start,
            end,
            "Conflicting timestamps",
            "exclude",
            (
                f"{count} timestamps contain conflicting "
                "observations that could not be resolved."
            )
        )

    # Find missing observations
    times = pd.DatetimeIndex(
        df["timestamp_utc"].unique()
    ).sort_values()

    step = pd.Timedelta(minutes=interval)

    for previous, current in zip(times[:-1], times[1:]):

        difference = current - previous

        if difference <= step:
            continue

        if difference % step != pd.Timedelta(0):
            print(
                f"Warning: {station_id} has "
                f"an irregular timestamp gap near {current}."
            )
            continue

        count = int(difference / step) - 1

        add_flag(
            flags,
            station_id,
            "all",
            previous + step,
            current - step,
            "Missing observations",
            "exclude",
            (
                f"{count} expected observations are absent "
                f"from the {interval}-minute logging sequence."
            )
        )

    # Remove unresolved conflicts from analytical copy
    df = df.loc[~conflicts].copy()

    # Find missing or invalid numeric sensor readings
    for channel in WEATHER_COLUMNS[1:]:

        missing = df[channel].isna()

        periods = continuous_periods(
            df.loc[missing, "timestamp_utc"],
            interval
        )

        for start, end, count in periods:

            add_flag(
                flags,
                station_id,
                channel,
                start,
                end,
                "Missing or nonnumeric sensor value",
                "exclude",
                (
                    f"{count} observation timestamps contain "
                    "missing or nonnumeric sensor measurements."
                )
            )

    return df.sort_values(
        "timestamp_utc"
    ).reset_index(drop=True)
