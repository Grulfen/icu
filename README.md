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
  current date. Use --mode=full to refresh all data.

Options:
  --mode [incremental|full]  Data collection mode: incremental (default) or
                             full refresh
  --month INTEGER            Months to fetch (e.g., --month 1 --month 2
                             --month 3)
  --year INTEGER             Specific year to fetch (defaults to current year)
  --output TEXT              Output CSV file
  --help                     Show this message and exit.
```

### Examples

```bash
# Show help
uvx --from git+https://github.com/Grulfen/icu.git icu --help

# Collect all missing data up to current date (default)
uvx --from git+https://github.com/Grulfen/icu.git icu

# Collect data for specific year
uvx --from git+https://github.com/Grulfen/icu.git icu --year 2024

# Collect data for specific months
uvx --from git+https://github.com/Grulfen/icu.git icu --year 2024 --month 1 --month 3 --month 6

# Full refresh of all data
uvx --from git+https://github.com/Grulfen/icu.git icu --mode full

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