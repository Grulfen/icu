# ICU Data Collector

A tool to collect and export intensive care data from the Swedish Intensive Care Registry into CSV format for analysis and visualization.

## Installation

Install and run directly from GitHub using uvx:

```bash
uvx --from git+https://github.com/Grulfen/icu.git icu
```

## Usage

```
Usage: main.py [OPTIONS]

  ICU Registry Data Collection Tool

  Default behavior: Incrementally fetch missing data from latest CSV date to
  current date. Use --from/--to to specify a range. Use --overwrite to re-
  fetch existing months.

  CSV fields emitted:
    hospital, year, month

    mortality_30day_pct      30-day mortality rate (%)
    mortality_30day_count    Deaths within 30 days

    total_admissions         Total ICU admissions
    icu_total_care_days      Sum of all ICU care days
    icu_avg_days             Mean ICU stay (days)
    icu_sd_days              Std dev of ICU stay
    icu_median_days          Median ICU stay
    icu_p25_days             25th percentile of ICU stay
    icu_p75_days             75th percentile of ICU stay
    icu_max_days             Longest ICU stay

    invasive_vent_with_treatment  Patients with invasive ventilation
    invasive_vent_total_duration  Total hours across all patients
    invasive_vent_occurrences     Number of ventilation episodes
    invasive_vent_avg_duration    Mean hours per episode

    noninvasive_vent_with_treatment  Patients with non-invasive ventilation
    noninvasive_vent_total_duration  Total hours across all patients
    noninvasive_vent_occurrences     Number of ventilation episodes
    noninvasive_vent_avg_duration    Mean hours per episode

    crrt_with_treatment   Patients who received CRRT
    crrt_total_duration   Total CRRT hours across all patients
    crrt_occurrences      Number of CRRT episodes
    crrt_avg_duration     Mean hours per episode

    readmission_72h_pct               72-hour readmission rate (%)
    readmission_72h_count             Readmissions within 72 hours
    readmission_72h_index_admissions  Index admissions

Options:
  --from YYYY-MM  Start month (YYYY-MM)
  --to YYYY-MM    End month (YYYY-MM)
  --overwrite     Re-fetch months that already exist in the CSV
  --output PATH   Output CSV file
  --help          Show this message and exit.
```

### Examples

```bash
# Show help
uvx --from git+https://github.com/Grulfen/icu.git icu --help

# Collect all missing data up to current date (default)
uvx --from git+https://github.com/Grulfen/icu.git icu

# Collect data for a specific range
uvx --from git+https://github.com/Grulfen/icu.git icu --from 2024-01 --to 2024-06

# Re-fetch existing months in range
uvx --from git+https://github.com/Grulfen/icu.git icu --from 2024-01 --to 2024-03 --overwrite

# Custom output file
uvx --from git+https://github.com/Grulfen/icu.git icu --output my_data.csv
```

## Output

Data is exported to `icu.csv` (or specified file) with hospital-level monthly metrics in a wide table format suitable for analysis and graphing.
