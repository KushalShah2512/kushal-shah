
import pandas as pd
import numpy as np
import re

from src.flags import add_flag
from src.calibration_checks import (
    channel_table,
    nearby_stations
)


def check_context(stations, weather, maintenance, flags):

    rain = channel_table(weather, "rain_mm")

    temperature = channel_table(
        weather, "temp_c"
    )

    pressure = channel_table(
        weather, "pressure_hpa"
    )

    temperature = temperature.where(
        (temperature >= -30)
        & (temperature <= 50)
    )

    # Require substantially complete daily rainfall records
    daily_rain = rain.resample("D").sum(min_count=1)

    for station_id, df in weather.items():

        interval = int(
            stations.loc[
                stations["station_id"] == station_id,
                "logger_interval_min"
            ].iloc[0]
        )

        expected = 1440 / interval

        counts = rain[station_id].resample("D").count()

        daily_rain[station_id] = daily_rain[
            station_id
        ].where(counts >= expected * 0.95)

    for station_id, df in weather.items():

        refs = nearby_stations(
            stations, station_id
        )

        refs = [
            r for r in refs if r in weather
        ]

        if len(refs) < 3:
            continue

        # Read relevant maintenance entries
        entries = []

        for line in maintenance.splitlines():

            match = re.match(
                r"^\s*(\d{4}-\d{2}-\d{2})\s+(\S+)\s+(.*)",
                line
            )

            if match and match.group(2) == station_id:

                entries.append((
                    pd.Timestamp(match.group(1)),
                    match.group(3).lower()
                ))

        # ================================
        # RAIN GAUGE BLOCKAGE
        # ================================

        for date, note in entries:

            blockage = (
                any(
                    word in note
                    for word in ["gauge", "funnel"]
                )
                and any(
                    word in note
                    for word in [
                        "blocked", "leaves",
                        "nest", "clog"
                    ]
                )
            )

            if not blockage:
                continue

            prior = daily_rain.loc[
                date - pd.Timedelta(days=7):
                date - pd.Timedelta(days=1)
            ]

            wet_neighbors = (
                prior[refs] >= 5
            ).sum(axis=1)

            suspect_days = prior.index[
                (prior[station_id] <= 0.2)
                & (wet_neighbors >= 2)
            ]

            if len(suspect_days) == 0:
                continue

            start = suspect_days.min()

            burst_window = df[
                (
                    df["timestamp_utc"]
                    >= date
                )
                &
                (
                    df["timestamp_utc"]
                    < date + pd.Timedelta(days=1)
                )
            ]

            burst = burst_window[
                burst_window["rain_mm"] >= 5
            ]

            reference_daily = daily_rain[
                refs
            ].median(axis=1)

            target_total = daily_rain[
                station_id
            ].get(date, np.nan)

            reference_total = reference_daily.get(
                date, np.nan
            )

            if (
                len(burst) >= 2
                and burst["rain_mm"].sum() >= 15
                and pd.notna(reference_total)
                and pd.notna(target_total)
                and target_total >=
                max(15, 5 * reference_total)
            ):

                end = burst["timestamp_utc"].max()

                add_flag(
                    flags,
                    station_id,
                    "rain_mm",
                    start,
                    end,
                    "Blocked rain gauge and release",
                    "exclude",
                    (
                        f"Gauge recorded almost no rain on "
                        f"{len(suspect_days)} days when "
                        "multiple neighbors were wet, then "
                        f"reported {burst['rain_mm'].sum():.1f} "
                        "mm in large readings on the "
                        "documented cleaning date."
                    )
                )

        # ================================
        # SOLAR TEMPERATURE BIAS
        # ================================

        reference_temp = temperature[refs].median(
            axis=1
        )

        residual = (
            temperature[station_id]
            - reference_temp
        )

        sunlight = df.set_index(
            "timestamp_utc"
        )["ghi_wm2"]

        combined = pd.DataFrame({
            "residual": residual,
            "sunlight": sunlight
        })

        for date, note in entries:

            environmental_change = any(
                word in note
                for word in [
                    "paint", "shield",
                    "relocat", "fence"
                ]
            )

            if not environmental_change:
                continue

            day = combined[
                combined["sunlight"] > 500
            ]["residual"]

            night = combined[
                combined["sunlight"] == 0
            ]["residual"]

            before_day = day.loc[day.index < date]

            after_day = day.loc[
                day.index >= date + pd.Timedelta(days=1)
            ]

            before_night = night.loc[night.index < date]

            after_night = night.loc[
                night.index >= date + pd.Timedelta(days=1)
            ]

            if min(
                len(before_day),
                len(after_day),
                len(before_night),
                len(after_night)
            ) < 30:

                continue

            day_change = (
                after_day.median()
                - before_day.median()
            )

            night_change = (
                after_night.median()
                - before_night.median()
            )

            if (
                day_change >= 1.5
                and abs(night_change) <= 1
            ):

                print(
                    f"Review {station_id}: possible solar "
                    f"temperature bias; daytime change "
                    f"{day_change:.2f} C, nighttime "
                    f"change {night_change:.2f} C."
                )

        # ================================
        # GENUINE HIGH-ALTITUDE PRESSURE
        # ================================

        target = stations[
            stations["station_id"] == station_id
        ].iloc[0]

        peer_metadata = stations[
            stations["station_id"].isin(refs)
        ]

        reference_height = peer_metadata[
            "elevation_m"
        ].median()

        height_difference = (
            target["elevation_m"]
            - reference_height
        )

        if height_difference < 800:
            continue

        reference_pressure = pressure[
            refs
        ].median(axis=1)

        observed_ratio = (
            pressure[station_id]
            / reference_pressure
        ).dropna().median()

        # Approximate atmospheric scale-height relationship
        expected_ratio = np.exp(
            -height_difference / 8400
        )

        existing_problem = any(
            flag["station_id"] == station_id
            and flag["channel"] in [
                "pressure_hpa", "all"
            ]
            and flag["action"] == "exclude"
            for flag in flags
        )

        pressure_correction = any(
            flag["station_id"] == station_id
            and flag["channel"] == "pressure_hpa"
            and flag["action"] == "correct"
            for flag in flags
        )

        if (
            abs(observed_ratio - expected_ratio) <= 0.03
            and not existing_problem
            and not pressure_correction
            and df["pressure_hpa"].notna().all()
        ):

            add_flag(
                flags,
                station_id,
                "pressure_hpa",
                df["timestamp_utc"].min(),
                df["timestamp_utc"].max(),
                "Natural high-altitude pressure",
                "keep",
                (
                    f"Station is approximately "
                    f"{height_difference:.0f} m above "
                    f"reference stations; observed pressure "
                    f"ratio {observed_ratio:.3f} agrees "
                    f"with approximate elevation-based "
                    f"ratio {expected_ratio:.3f}."
                )
            )
