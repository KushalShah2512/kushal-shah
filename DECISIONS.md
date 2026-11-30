# Research Decisions — AI-assisted working notes

**Candidate:** Kushal Shah

These recommendations are AI-assisted and require independent review before submission.

## 1. Technician Visit

Suggested priority: S07 (Riverbend Farm). During the first hour, inspect the replacement anemometer cups, check compatibility and logger settings, and compare readings against a calibrated reference instrument. S04 is a possible runner-up: its rain gauge was cleaned, but its suspected daytime temperature bias remains unresolved. S07 has an ongoing wind measurement problem through the end of the observation period.

## 2. Least Certain Flag

Suggested flag: S07, `wind_kmh`, persistent wind speed scaling change. The median relative wind ratio fell from 0.977 to 0.252 following the March 26 cup replacement. Natural differences in wind and insufficient reference readings during the transition make the precise onset and correction factor uncertain. A controlled comparison with a calibrated anemometer would help establish whether a systematic scaling error exists.

## 3. AI Mistakes

Documented debugging incident: the first boundary refinement left the S02 pressure flag starting on March 22 at 00:50. The supplied code still contained old rolling-median logic that overwrote the refined `start` variable. Removing that logic and rerunning the checker produced March 21 at 17:00. This was an integration problem, not evidence that the new refinement function itself was faulty. Select a genuine AI error and exact quotation from the original logs, and describe your own verification.

## 4. Scaling to 500 Unattended Stations

Suggested changes: centralized storage, incremental processing, parallel station checks and prioritized alerts. Drop routine manual inspection of every station's daily readings in favor of reviewing significant anomalies. Require human verification before applying uncertain calibration corrections or changing disputed station locations.

## 5. Manual Solar Noon Calculation

Station: S04. Date: 20 March 2025.

Complete the approximate solar noon calculation independently, showing manual working, assumptions, units and final time. The assignment prohibits code and AI for this calculation.