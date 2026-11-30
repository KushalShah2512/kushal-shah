
import pandas as pd


FLAG_COLUMNS = [
    "station_id",
    "channel",
    "start_utc",
    "end_utc",
    "issue",
    "action",
    "note"
]


def add_flag(
    flags,
    station_id,
    channel,
    start,
    end,
    issue,
    action,
    note
):

    if action not in ["exclude", "correct", "keep"]:
        raise ValueError(
            f"Invalid flag action: {action}"
        )

    start = pd.Timestamp(start)
    end = pd.Timestamp(end)

    if pd.isna(start) or pd.isna(end):
        raise ValueError("Flag timestamp is missing")

    if start.tzinfo is not None:
        start = start.tz_convert("UTC").tz_localize(None)

    if end.tzinfo is not None:
        end = end.tz_convert("UTC").tz_localize(None)

    if end < start:
        raise ValueError(
            "Flag end must not precede start"
        )

    flags.append({
        "station_id": station_id,
        "channel": channel,
        "start_utc": start.strftime("%Y-%m-%d %H:%M"),
        "end_utc": end.strftime("%Y-%m-%d %H:%M"),
        "issue": issue,
        "action": action,
        "note": note
    })


def save_flags(flags, output="flags.csv"):

    df = pd.DataFrame(
        flags,
        columns=FLAG_COLUMNS
    )

    df = df.drop_duplicates()

    df = df.sort_values(
        ["station_id", "start_utc", "channel", "issue"]
    )

    df.to_csv(output, index=False)

    return df


def continuous_periods(timestamps, interval_minutes):

    times = pd.DatetimeIndex(
        pd.to_datetime(timestamps)
    ).dropna().unique().sort_values()

    if len(times) == 0:
        return []

    interval = pd.Timedelta(
        minutes=interval_minutes
    )

    periods = []

    start = times[0]
    previous = times[0]

    count = 1

    for current in times[1:]:

        if current - previous == interval:

            count += 1

        else:

            periods.append(
                (start, previous, count)
            )

            start = current
            count = 1

        previous = current

    periods.append(
        (start, previous, count)
    )

    return periods
