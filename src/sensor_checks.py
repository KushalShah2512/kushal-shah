
import pandas as pd

from src.flags import add_flag, continuous_periods


def check_sensors(station_id, df, interval, flags):

    df = df.dropna(
        subset=["timestamp_utc"]
    ).sort_values("timestamp_utc").reset_index(drop=True)

    # =====================================
    # CHECK 1: ISOLATED TEMPERATURE SPIKES
    # =====================================

    temp = df["temp_c"]

    previous = temp.shift(1)
    following = temp.shift(-1)

    expected = (previous + following) / 2

    interval_delta = pd.Timedelta(minutes=interval)

    consecutive = (
        df["timestamp_utc"].diff().eq(interval_delta)
        &
        (
            df["timestamp_utc"].shift(-1)
            - df["timestamp_utc"]
        ).eq(interval_delta)
    )

    spikes = (
        consecutive
        & ((temp - expected).abs() >= 20)
        & ((previous - following).abs() <= 3)
    )

    for index in df.index[spikes]:

        timestamp = df.loc[index, "timestamp_utc"]

        add_flag(
            flags,
            station_id,
            "temp_c",
            timestamp,
            timestamp,
            "Isolated temperature spike",
            "exclude",
            (
                f"Temperature {temp.iloc[index]:.1f} C "
                f"between adjacent readings of "
                f"{previous.iloc[index]:.1f} and "
                f"{following.iloc[index]:.1f} C."
            )
        )

    # =====================================
    # CHECK 2: SUSTAINED HUMIDITY FAULT
    # =====================================

    rh = df["rh_pct"]

    high_rh = rh >= 98

    time_gap = df["timestamp_utc"].diff().ne(
        interval_delta
    )

    groups = (
        high_rh.ne(high_rh.shift()) | time_gap
    ).cumsum()

    covered = pd.Series(False, index=df.index)

    for _, group in df[high_rh].groupby(groups[high_rh]):

        hours = len(group) * interval / 60

        invalid_count = (
            group["rh_pct"] > 100
        ).sum()

        temperature_range = (
            group["temp_c"].max()
            - group["temp_c"].min()
        )

        max_sunlight = group["ghi_wm2"].max()

        invalid_fraction = invalid_count / len(group)

        # Require multiple independent indicators
        if (
            hours >= 12
            and invalid_fraction >= 0.25
            and temperature_range >= 10
            and max_sunlight >= 300
        ):

            add_flag(
                flags,
                station_id,
                "rh_pct",
                group["timestamp_utc"].iloc[0],
                group["timestamp_utc"].iloc[-1],
                "Sustained humidity malfunction",
                "exclude",
                (
                    f"{len(group)} near-saturated readings "
                    f"including {invalid_count} above 100%, "
                    f"despite {temperature_range:.1f} C "
                    f"temperature variation and sunlight."
                )
            )

            covered.loc[group.index] = True

    # =====================================
    # CHECK 3: REMAINING INVALID HUMIDITY
    # =====================================

    invalid = (
        ((rh < 0) | (rh > 100))
        & ~covered
    )

    periods = continuous_periods(
        df.loc[invalid, "timestamp_utc"],
        interval
    )

    for start, end, count in periods:

        add_flag(
            flags,
            station_id,
            "rh_pct",
            start,
            end,
            "Humidity outside valid range",
            "exclude",
            (
                f"{count} observation timestamps contain "
                "reported humidity outside 0-100%."
            )
        )
