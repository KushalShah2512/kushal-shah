
from datetime import datetime
import pandas as pd
import numpy as np
import pynmea2

from src.flags import add_flag


def read_gps(file):

    records = []

    with open(file, encoding="utf-8-sig") as f:

        for line in f:

            line = line.strip()

            if ",$" not in line:
                continue

            try:

                logger_text, sentence = line.split(",", 1)

                logger_time = pd.to_datetime(
                    logger_text,
                    utc=True
                )

                message = pynmea2.parse(
                    sentence,
                    check=True
                )

                if message.sentence_type != "RMC":
                    continue

                if message.status != "A":
                    continue

                gps_time = pd.Timestamp(
                    datetime.combine(
                        message.datestamp,
                        message.timestamp
                    )
                )

                if gps_time.tzinfo is None:
                    gps_time = gps_time.tz_localize("UTC")

                gps_time = gps_time.tz_convert("UTC")

                offset = (
                    gps_time - logger_time
                ).total_seconds() / 60

                latitude = (
                    message.latitude
                    if message.lat and message.lat_dir
                    else np.nan
                )

                longitude = (
                    message.longitude
                    if message.lon and message.lon_dir
                    else np.nan
                )

                records.append({
                    "logger_time": logger_time.tz_localize(None),
                    "gps_time": gps_time.tz_localize(None),
                    "offset": round(offset),
                    "latitude": latitude,
                    "longitude": longitude
                })

            except (
                ValueError,
                TypeError,
                AttributeError,
                pynmea2.ParseError
            ):
                continue

    return pd.DataFrame(records)


def correct_clock(station_id, df, gps, interval, flags):

    df = df.copy().reset_index(drop=True)

    if gps.empty or df.empty:
        return df

    step = pd.Timedelta(minutes=interval)

    timestamps = df["timestamp_utc"]

    differences = timestamps.diff()

    backward = df.index[
        differences < pd.Timedelta(0)
    ]

    # Conservative correction:
    # handle one persistent backward clock adjustment.
    if len(backward) != 1:
        return df

    boundary = backward[0]

    if boundary == 0:
        return df

    previous = timestamps.iloc[boundary - 1]

    current = timestamps.iloc[boundary]

    expected = previous + step

    shift = expected - current

    shift_minutes = shift.total_seconds() / 60

    if shift_minutes < interval:
        return df

    # Compare GPS offsets before and after the boundary.
    before = gps[
        gps["gps_time"] < expected
    ]

    after = gps[
        gps["gps_time"] >= expected
    ]

    if len(before) < 3 or len(after) < 3:
        return df

    normal_fraction = (
        before["offset"].abs() <= 1
    ).mean()

    shifted_fraction = (
        (after["offset"] - shift_minutes).abs() <= 1
    ).mean()

    if normal_fraction < 0.95:
        return df

    if shifted_fraction < 0.95:
        return df

    # Require GPS evidence near the change point.
    if expected - before["gps_time"].max() > pd.Timedelta(hours=3):
        return df

    if after["gps_time"].min() - expected > pd.Timedelta(hours=3):
        return df

    affected = df.index >= boundary

    corrected = timestamps.copy()

    corrected.loc[affected] = (
        corrected.loc[affected] + shift
    )

    valid = corrected.dropna()

    # Do not apply a correction that creates conflicts.
    if valid.duplicated().any():
        return df

    if not valid.is_monotonic_increasing:
        return df

    df["timestamp_utc"] = corrected

    supporting = (
        (after["offset"] - shift_minutes).abs() <= 1
    ).sum()

    add_flag(
        flags,
        station_id,
        "all",
        corrected.loc[affected].min(),
        corrected.loc[affected].max(),
        "Persistent logger clock offset",
        "correct",
        (
            f"Add {shift_minutes:.0f} minutes to original "
            f"logger timestamps from source row "
            f"{df.loc[boundary, 'source_row']} onward; "
            f"{supporting} valid GPS readings support "
            "the correction."
        )
    )

    return df


def check_gps_location(station, gps, flags):

    if gps.empty:
        return

    valid = gps.dropna(
        subset=["latitude", "longitude"]
    ).copy()

    if valid.empty:
        return

    lat1 = np.radians(float(station["lat"]))
    lon1 = np.radians(float(station["lon"]))

    lat2 = np.radians(valid["latitude"])
    lon2 = np.radians(valid["longitude"])

    dlat = lat2 - lat1
    dlon = lon2 - lon1

    a = (
        np.sin(dlat / 2) ** 2
        + np.cos(lat1)
        * np.cos(lat2)
        * np.sin(dlon / 2) ** 2
    )

    distance = (
        6371 * 2
        * np.arcsin(np.sqrt(np.clip(a, 0, 1)))
    )

    valid["distance_km"] = distance

    valid = valid.sort_values("gps_time")

    wrong = valid["distance_km"] > 1

    gap = valid["gps_time"].diff() > pd.Timedelta(hours=3)

    groups = (
        wrong.ne(wrong.shift()) | gap
    ).cumsum()

    for _, group in valid[wrong].groupby(groups[wrong]):

        if len(group) < 3:
            continue

        add_flag(
            flags,
            station["station_id"],
            "metadata",
            group["gps_time"].min(),
            group["gps_time"].max(),
            "GPS location disagrees with metadata",
            "exclude",
            (
                f"{len(group)} valid GPS positions differ "
                f"from installation metadata by a median "
                f"{group['distance_km'].median():.2f} km; "
                "exclude disputed position information "
                "pending location verification."
            )
        )

def check_gps_quality(station_id, file, flags):

    total = 0
    errors = 0
    error_times = []
    observed_times = []

    with open(file, encoding="utf-8-sig") as f:

        for line in f:

            line = line.strip()

            if ",$" not in line:
                continue

            timestamp, sentence = line.split(",", 1)

            total += 1

            timestamp = pd.to_datetime(
                timestamp,
                errors="coerce"
            )

            if pd.notna(timestamp):
                observed_times.append(timestamp)

            try:

                pynmea2.parse(
                    sentence,
                    check=True
                )

            except pynmea2.ChecksumError:

                errors += 1

                if pd.notna(timestamp):
                    error_times.append(timestamp)

            except (
                pynmea2.ParseError,
                ValueError
            ):

                continue

    if total == 0:
        return

    rate = errors / total

    print(
        f"GPS checksum failures: "
        f"{errors}/{total} ({rate:.2%})"
    )

    # Flag recurring checksum corruption
    if (
        rate >= 0.02
        and errors >= 10
        and error_times
    ):

        add_flag(
            flags,
            station_id,
            "metadata",
            min(error_times),
            max(error_times),
            "Recurring GPS checksum failures",
            "exclude",
            (
                f"{errors} of {total} GPS sentences "
                f"failed checksum validation "
                f"({rate:.2%}); discard only corrupted "
                "GPS sentences and retain valid weather "
                "observations."
            )
        )

