
import pandas as pd
import numpy as np

from src.flags import add_flag


def channel_table(weather, channel):

    return pd.concat(
        {
            station_id: df.set_index(
                "timestamp_utc"
            )[channel]
            for station_id, df in weather.items()
        },
        axis=1
    ).sort_index()


def nearby_stations(stations, station_id, count=4):

    target = stations[
        stations["station_id"] == station_id
    ].iloc[0]

    others = stations[
        stations["station_id"] != station_id
    ].copy()

    others["distance"] = np.sqrt(
        (others["lat"] - target["lat"]) ** 2
        +
        (
            (others["lon"] - target["lon"])
            * np.cos(np.radians(target["lat"]))
        ) ** 2
    )

    return others.sort_values(
        "distance"
    )["station_id"].head(count).tolist()


def find_change(series, minimum_days=7):

    daily = series.resample("D").median().dropna()

    if len(daily) < minimum_days * 2:
        return None

    best = None

    for i in range(
        minimum_days,
        len(daily) - minimum_days + 1
    ):

        before = daily.iloc[:i]
        after = daily.iloc[i:]

        before_median = before.median()
        after_median = after.median()

        change = after_median - before_median

        before_mad = (
            before - before_median
        ).abs().median()

        after_mad = (
            after - after_median
        ).abs().median()

        noise = max(
            before_mad + after_mad,
            0.05
        )

        score = abs(change) / noise

        midpoint = (
            before_median + after_median
        ) / 2

        if change > 0:

            persistence = (
                after > midpoint
            ).mean()

        else:

            persistence = (
                after < midpoint
            ).mean()

        if persistence < 0.85:
            continue

        candidate = {
            "date": daily.index[i],
            "before": before_median,
            "after": after_median,
            "change": change,
            "score": score
        }

        if best is None or score > best["score"]:
            best = candidate

    return best


def check_calibration(stations, weather, flags):

    pressure = channel_table(
        weather, "pressure_hpa"
    )

    wind = channel_table(
        weather, "wind_kmh"
    )

    for station_id in weather:

        refs = nearby_stations(
            stations, station_id
        )

        refs = [
            r for r in refs if r in weather
        ]

        if len(refs) < 3:
            continue

        # ================================
        # PRESSURE CALIBRATION
        # ================================

        reference_pressure = pressure[refs].median(
            axis=1
        )

        residual = (
            pressure[station_id]
            - reference_pressure
        ).dropna()

        result = find_change(residual)

        if result is not None:

            change = result["change"]
            date = result["date"]

            if (
                abs(change) >= 4
                and result["score"] >= 4
            ):

                # Verify against individual stations
                supporting = 0

                for ref in refs:

                    pair = (
                        pressure[station_id]
                        - pressure[ref]
                    ).dropna()

                    before = pair.loc[
                        pair.index < date - pd.Timedelta(days=1)
                    ]

                    after = pair.loc[
                        pair.index >= date
                    ]

                    if len(before) == 0 or len(after) == 0:
                        continue

                    pair_change = (
                        after.median()
                        - before.median()
                    )

                    if abs(pair_change - change) <= 2:

                        supporting += 1

                if supporting >= 3:

                    # Refine boundary around detected day
                    midpoint = (
                        result["before"]
                        + result["after"]
                    ) / 2

                    window = residual.loc[
                        date - pd.Timedelta(days=1):
                        date + pd.Timedelta(days=1)
                    ]

                    smooth = window.rolling(
                        6, min_periods=6
                    ).median()

                    if change > 0:

                        candidates = smooth[
                            smooth > midpoint
                        ]

                    else:

                        candidates = smooth[
                            smooth < midpoint
                        ]

                    start = date

                    if not candidates.empty:

                        start = candidates.index[0]

                    # Re-estimate shift using stable periods
                    before = residual.loc[
                        residual.index <
                        date - pd.Timedelta(days=1)
                    ]

                    after = residual.loc[
                        residual.index >= date
                    ]

                    offset = (
                        after.median()
                        - before.median()
                    )

                    add_flag(
                        flags,
                        station_id,
                        "pressure_hpa",
                        start,
                        residual.index.max(),
                        "Persistent pressure calibration shift",
                        "correct",
                        (
                            f"Pressure residual shifted by "
                            f"{offset:+.2f} hPa against "
                            f"{supporting} reference stations; "
                            f"subtract the signed offset "
                            f"({offset:+.2f} hPa) to restore "
                            "the earlier relative baseline."
                        )
                    )

        # ================================
        # WIND SPEED CALIBRATION
        # ================================

        reference_wind = wind[refs].median(
            axis=1
        )

        reference_wind = reference_wind.where(
            reference_wind >= 5
        )

        ratio = (
            wind[station_id]
            / reference_wind
        ).dropna()

        result = find_change(ratio)

        if result is None:
            continue

        before = result["before"]
        after = result["after"]

        if before <= 0 or after <= 0:
            continue

        scale = after / before

        if (
            (scale <= 0.5 or scale >= 2)
            and result["score"] >= 2.5
        ):

            date = result["date"]

            add_flag(
                flags,
                station_id,
                "wind_kmh",
                date,
                weather[station_id][
                    "timestamp_utc"
                ].max(),
                "Persistent wind speed scaling change",
                "exclude",
                (
                    f"Median daily wind ratio changed "
                    f"from {before:.3f} to {after:.3f}; "
                    f"relative scale {scale:.3f}, "
                    "exclude from first detected affected "
                    "day until sensor calibration is verified."
                )
            )