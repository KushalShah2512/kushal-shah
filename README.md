Kushal Shah 
Email: kushalshah2512@gmail.com
Video: https://drive.google.com/file/d/1DIfQNj3_8GZoyqMuHfMPFDG7xjRhKQZ2/view?usp=sharing 
Run: `python checker.py data_pack`

# Ridgeline Weather Network — Data Quality Checker

## Project Overview

An automated weather data quality assessment tool developed for the Aeron Systems AI Research Engineer Intern selection assignment.

The checker identifies unreliable weather observations, sensor malfunctions, calibration changes, GPS inconsistencies, timestamp errors and missing or duplicate records.

It generates actionable recommendations to help the network coordinator prepare a reliable spring climate summary.

## Installation

Requirements: Python 3.12 (tested with Python 3.12.4).

Create a virtual environment:

```bash
python -m venv .venv
```

Activate the environment on Windows:

```powershell
.\.venv\Scripts\Activate.ps1
```

Install dependencies:

```bash
pip install -r requirements.txt
```

## Running the Checker

```bash
python checker.py data_pack
```

The checker accepts a data pack directory as its command-line argument and generates `flags.csv` in the current working directory.

## Implemented Checks

| Check | Description |
|---|---|
| Temperature | Isolated abnormal temperature spikes |
| Humidity | Physically invalid readings and sustained malfunction |
| Pressure | Persistent calibration shifts |
| Wind speed | Persistent scaling changes |
| Rainfall | Potential gauge blockage and accumulated rainfall release |
| GPS location | Disagreement between GPS and station metadata |
| GPS integrity | Recurring NMEA checksum failures |
| Logger clock | Persistent timestamp offsets |
| Missing data | Gaps in expected observations |
| Duplicate data | Identical repeated observations |
| Timestamp conflicts | Conflicting records at identical timestamps |
| Environmental context | Natural elevation-related pressure differences |
| Solar temperature bias | Potential daytime temperature bias reported for manual review |

## Output Format

The generated `flags.csv` contains seven columns:

- station_id
- channel
- start_utc
- end_utc
- issue
- action
- note

The recommended actions are:

- **exclude:** Do not use the affected observations or disputed information.
- **correct:** Apply the correction described in the note.
- **keep:** Retain unusual but physically plausible observations.

The checker generates recommendations without modifying the original data pack.

## Results

The supplied weather network contains eight stations covering six weeks of observations.

| Metric | Result |
|---|---:|
| Total automated flags | 14 |
| Exclude | 10 |
| Correct | 3 |
| Keep | 1 |
| Automated tests passed | 13/13 |

## Testing

Run the complete test suite:

```bash
python -m pytest tests -v
```

Validation includes:

- Twelve unit tests.
- An end-to-end test using an artificial data pack.
- Execution in a fresh Python environment.
- Reproducibility testing using output file hashes.

## Known Limitations

- Calibration corrections restore a relative historical baseline rather than establish absolute instrument accuracy.
- Calibration boundaries are estimated and may not identify the exact ten-minute fault onset.
- Neighboring stations can experience genuine differences in local weather.
- Disputed GPS locations require independent verification.
- Wind speed scaling changes require physical calibration before a correction factor can be trusted.
- Potential sunlight-related temperature bias is reported for manual review and is not included as an automated CSV flag.
- Detection thresholds may require adjustment for other environmental conditions.
- The synthetic end-to-end test does not cover every detection algorithm.

## Project Structure

```text
kushal-shah/
├── checker.py
├── requirements.txt
├── flags.csv
├── report.html
├── DECISIONS.md
├── README.md
├── ai_logs/
├── src/
│   ├── __init__.py
│   ├── loader.py
│   ├── flags.py
│   ├── sensor_checks.py
│   ├── gps_checks.py
│   ├── integrity_checks.py
│   ├── calibration_checks.py
│   └── context_checks.py
└── tests/
    ├── test_checker.py
    └── test_end_to_end.py
```

## Data Confidentiality

The original assignment data pack is intentionally excluded from this repository.

## Author

Shah Kushal

Developed for the Aeron Systems AI Research Engineer Intern selection assignment.