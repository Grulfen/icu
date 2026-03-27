# ICU Data Collector

A tool to collect and export intensive care data from the Swedish Intensive Care Registry into CSV format for analysis and visualization.

## Installation

Install and run directly from GitHub using uvx:

```bash
uvx --from git+https://github.com/Grulfen/icu.git icu
```

## Usage

```
Usage: icu [OPTIONS]

  ICU Registry Data Collection Tool

  Default behavior: Incrementally fetch missing data from latest CSV date to
  current date. Use --from/--to to specify a range. Use --overwrite to
  re-fetch existing months.

Options:
  --from TEXT       Start month (YYYY-MM)
  --to TEXT         End month (YYYY-MM)
  --overwrite       Re-fetch months that already exist in the CSV
  --output PATH     Output CSV file
  --help            Show this message and exit.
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

## Data Collected

The tool collects monthly hospital-level data including:

- **30-day mortality rates** - Percentage and absolute numbers
- **ICU stay duration** - Average, median, percentiles, and totals
- **Invasive ventilation** - Usage counts and total duration
- **Non-invasive ventilation** - Usage counts and total duration
- **CRRT (dialysis)** - Usage counts and total duration
- **Readmission rates** - 72-hour readmission statistics

## Output

Data is exported to `icu.csv` (or specified file) with hospital-level monthly metrics in a wide table format suitable for analysis and graphing.
