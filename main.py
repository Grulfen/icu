import requests
import csv
import click
from dataclasses import dataclass
from pathlib import Path
from datetime import date
from typing import List, Dict, Any, Optional
from collections import defaultdict
from tqdm import tqdm


@dataclass(frozen=True, order=True)
class YearMonth:
    year: int
    month: int

    def next(self) -> "YearMonth":
        if self.month == 12:
            return YearMonth(self.year + 1, 1)
        return YearMonth(self.year, self.month + 1)

    def __str__(self) -> str:
        return f"{self.year}-{self.month:02d}"


class YearMonthType(click.ParamType):
    name = "YYYY-MM"

    def convert(self, value, param, ctx):
        if isinstance(value, YearMonth):
            return value
        try:
            parts = value.split("-")
            if len(parts) != 2:
                raise ValueError
            return YearMonth(int(parts[0]), int(parts[1]))
        except (ValueError, IndexError):
            self.fail(f"'{value}' is not a valid YYYY-MM date", param, ctx)


YEAR_MONTH = YearMonthType()


def yearmonth_range(start: YearMonth, end: YearMonth) -> list[YearMonth]:
    result = []
    current = start
    while current <= end:
        result.append(current)
        current = current.next()
    return result


def last_available_month() -> YearMonth:
    today = date.today()
    if today.month == 1:
        return YearMonth(today.year - 1, 12)
    return YearMonth(today.year, today.month - 1)


@dataclass
class Field:
    """A single CSV output field, with its API source column name and description."""

    name: str
    description: str
    column: str
    parse_type: type

    @property
    def default(self) -> Any:
        return 0 if self.parse_type is int else 0.0


@dataclass
class Report:
    """Describes one API report and the CSV fields it produces."""

    report_name: str
    fields: List[Field]

    @property
    def field_defaults(self) -> Dict[str, Any]:
        return {f.name: f.default for f in self.fields}


def fetch_report_data(
    report_name: str, start_date: str, stop_date: str, grouping: str = "Avdelning"
) -> Dict[str, Any]:
    """Fetch data from ICU registry API for a specific report."""
    url = "https://portal.icuregswe.org/utdata/api/reports/generateHighChart"

    data = {
        "language": "sv",
        "startdat": start_date,
        "stopdat": stop_date,
        "currentYear": "true",
        "reportName": report_name,
        "apiBaseUrl": "/utdata",
        "tableUrl": "/api/reports/generateExcel",
        "grouping": grouping,
    }

    headers = {
        "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10.15; rv:147.0) Gecko/20100101 Firefox/147.0"
    }

    try:
        response = requests.post(url, data=data, headers=headers)
        response.raise_for_status()
        return response.json()
    except requests.RequestException as e:
        print(f"Error fetching data for {report_name}: {e}")
        return {}


def parse_report_data(
    data: Dict[str, Any], fields: List[Field]
) -> Dict[str, Dict[str, Any]]:
    """Generic parser: looks up columns by name and parses each field by its type."""
    if not data or "DetailedTable" not in data:
        return {}

    columns = data["DetailedTable"].get("Columns", [])
    col_index = {name: i for i, name in enumerate(columns)}

    results = {}
    for row in data["DetailedTable"]["Rows"]:
        try:
            hospital = row[col_index["Avdelning"]]
        except (KeyError, IndexError):
            continue
        if hospital == "Sverige":
            continue
        try:
            metrics = {}
            for f in fields:
                raw = row[col_index[f.column]]
                cleaned = raw.replace(",", ".").replace("\u00a0", "")
                metrics[f.name] = f.parse_type(cleaned) if cleaned else f.default
            results[hospital] = metrics
        except (ValueError, IndexError, KeyError):
            continue

    return results


REPORTS: List[Report] = [
    Report(
        report_name="mort_mortalitet-30",
        fields=[
            Field(
                "mortality_30day_pct", "30-day mortality rate (%)", "% 30 dagar", float
            ),
            Field(
                "mortality_30day_count", "Deaths within 30 days", "Antal avlidna", int
            ),
        ],
    ),
    Report(
        report_name="prod_vardtid-sum",
        fields=[
            Field("total_admissions", "Total ICU admissions", "Tot antal vtf (n)", int),
            Field(
                "icu_total_care_days",
                "Sum of all ICU care days",
                "Summa (vårddygn)",
                float,
            ),
            Field("icu_avg_days", "Mean ICU stay (days)", "Medel (vd)", float),
            Field("icu_sd_days", "Std dev of ICU stay", "SD (vd)", float),
            Field("icu_median_days", "Median ICU stay", "Median (vd)", float),
            Field("icu_p25_days", "25th percentile of ICU stay", "p25", float),
            Field("icu_p75_days", "75th percentile of ICU stay", "p75", float),
            Field("icu_max_days", "Longest ICU stay", "Max (vd)", float),
        ],
    ),
    Report(
        report_name="atgA05-4",
        fields=[
            Field(
                "invasive_vent_with_treatment",
                "Patients with invasive ventilation",
                "Antal vtf. med åtg.",
                int,
            ),
            Field(
                "invasive_vent_total_duration",
                "Total hours across all patients",
                "Total duration åtg.",
                float,
            ),
        ],
    ),
    Report(
        report_name="atgA05-5",
        fields=[
            Field(
                "invasive_vent_occurrences",
                "Number of ventilation episodes",
                "Antal förekomster av åtg.",
                int,
            ),
            Field(
                "invasive_vent_avg_duration",
                "Mean hours per episode",
                "Medelduration åtg.",
                float,
            ),
        ],
    ),
    Report(
        report_name="atgA07-4",
        fields=[
            Field(
                "noninvasive_vent_with_treatment",
                "Patients with non-invasive ventilation",
                "Antal vtf. med åtg.",
                int,
            ),
            Field(
                "noninvasive_vent_total_duration",
                "Total hours across all patients",
                "Total duration åtg.",
                float,
            ),
        ],
    ),
    Report(
        report_name="atgA07-5",
        fields=[
            Field(
                "noninvasive_vent_occurrences",
                "Number of ventilation episodes",
                "Antal förekomster av åtg.",
                int,
            ),
            Field(
                "noninvasive_vent_avg_duration",
                "Mean hours per episode",
                "Medelduration åtg.",
                float,
            ),
        ],
    ),
    Report(
        report_name="atgD012-4",
        fields=[
            Field(
                "crrt_with_treatment",
                "Patients who received CRRT",
                "Antal vtf. med åtg.",
                int,
            ),
            Field(
                "crrt_total_duration",
                "Total CRRT hours across all patients",
                "Total duration åtg.",
                float,
            ),
        ],
    ),
    Report(
        report_name="atgD012-5",
        fields=[
            Field(
                "crrt_occurrences",
                "Number of CRRT episodes",
                "Antal förekomster av åtg.",
                int,
            ),
            Field(
                "crrt_avg_duration",
                "Mean hours per episode",
                "Medelduration åtg.",
                float,
            ),
        ],
    ),
    Report(
        report_name="kompl_aterin-index",
        fields=[
            Field(
                "readmission_72h_pct",
                "72-hour readmission rate (%)",
                "Andel Åter-in i %",
                float,
            ),
            Field(
                "readmission_72h_count",
                "Readmissions within 72 hours",
                "Antal Åter-in",
                int,
            ),
            Field(
                "readmission_72h_index_admissions",
                "Index admissions",
                "Antal indexvtf",
                int,
            ),
        ],
    ),
]


def fetch_month_data(
    year: int, month: int, pbar: Optional["tqdm[Any]"] = None
) -> Dict[str, Dict[str, float]]:
    """Fetch all report data for a specific month and return combined hospital data."""
    start_date = f"{year}-{month:02d}-01"

    # Calculate end date for the month
    if month == 12:
        end_date = f"{year}-12-31"
    else:
        next_month = month + 1
        if next_month > 12:
            next_month = 1

        # Get last day of current month

        if month in [1, 3, 5, 7, 8, 10, 12]:
            last_day = 31
        elif month in [4, 6, 9, 11]:
            last_day = 30
        else:  # February
            last_day = (
                29 if year % 4 == 0 and (year % 100 != 0 or year % 400 == 0) else 28
            )

        end_date = f"{year}-{month:02d}-{last_day}"

    hospital_data: Dict[str, Dict[str, Any]] = defaultdict(dict)
    for report in REPORTS:
        response = fetch_report_data(report.report_name, start_date, end_date)
        for hospital, metrics in parse_report_data(response, report.fields).items():
            hospital_data[hospital].update(metrics)
        if pbar is not None:
            pbar.update(1)

    return dict(hospital_data)


def last_month_in_file(filename: Path) -> Optional[YearMonth]:
    """Read existing CSV and return the latest YearMonth."""
    if not filename.exists():
        return None

    try:
        latest_year = 0
        latest_month = 0

        with open(filename, "r", encoding="utf-8") as csvfile:
            # Skip comment lines
            for line in csvfile:
                if not line.startswith("#"):
                    break

            # Reset file pointer and skip comments again
            csvfile.seek(0)
            lines = csvfile.readlines()
            data_lines = [line for line in lines if not line.startswith("#")]

            if len(data_lines) < 2:  # No data lines (only header or empty)
                return None

            reader = csv.DictReader(data_lines)
            for row in reader:
                try:
                    year = int(row["year"])
                    month = int(row["month"])
                    if (year, month) > (latest_year, latest_month):
                        latest_year = year
                        latest_month = month
                except (ValueError, KeyError):
                    continue

        return YearMonth(latest_year, latest_month) if latest_year > 0 else None

    except Exception as e:
        print(f"Error reading existing CSV: {e}")
        return None


def get_existing_yearmonths(filename: Path) -> set[YearMonth]:
    """Return all (year, month) pairs present in the CSV."""
    if not filename.exists():
        return set()

    try:
        result: set[YearMonth] = set()

        with open(filename, "r", encoding="utf-8") as csvfile:
            lines = csvfile.readlines()
            data_lines = [line for line in lines if not line.startswith("#")]

            if len(data_lines) < 2:
                return set()

            reader = csv.DictReader(data_lines)
            for row in reader:
                try:
                    result.add(YearMonth(int(row["year"]), int(row["month"])))
                except (ValueError, KeyError):
                    continue

        return result

    except Exception as e:
        print(f"Error reading existing CSV: {e}")
        return set()


def is_data_all_zeros(records: List[Dict[str, Any]]) -> bool:
    """Check if all data records contain only zero values (indicating missing/incomplete data)."""
    if not records:
        return True

    # Check numeric fields that should have non-zero values if data exists
    numeric_fields = [
        "mortality_30day_pct",
        "mortality_30day_count",
        "readmission_72h_pct",
    ]

    total_values = 0
    zero_values = 0

    for record in records:
        for fname in numeric_fields:
            value = record.get(fname, 0)
            if isinstance(value, (int, float)):
                total_values += 1
                if value == 0.0 or value == 0:
                    zero_values += 1

    # Consider data "all zeros" if more than 95% of values are zero
    if total_values == 0:
        return True

    zero_percentage = zero_values / total_values
    return zero_percentage > 0.95


def find_zero_months_to_refetch(
    filename: Path, months_to_check: List[YearMonth]
) -> List[YearMonth]:
    """Find months in the CSV that have all-zero data and should be refetched."""
    if not filename.exists():
        return []

    refetch_months = []

    try:
        with open(filename, "r", encoding="utf-8") as csvfile:
            lines = csvfile.readlines()
            data_lines = [line for line in lines if not line.startswith("#")]

            if len(data_lines) < 2:
                return []

            reader = csv.DictReader(data_lines)

            for ym in months_to_check:
                year, month = ym.year, ym.month
                # Get all records for this specific month
                csvfile.seek(0)
                lines = csvfile.readlines()
                data_lines = [line for line in lines if not line.startswith("#")]
                reader = csv.DictReader(data_lines)

                month_records = []
                for row in reader:
                    try:
                        if int(row["year"]) == year and int(row["month"]) == month:
                            month_records.append(
                                {
                                    "mortality_30day_pct": float(
                                        row["mortality_30day_pct"]
                                    ),
                                    "mortality_30day_count": int(
                                        row["mortality_30day_count"]
                                    ),
                                    "readmission_72h_pct": float(
                                        row["readmission_72h_pct"]
                                    ),
                                }
                            )
                    except (ValueError, KeyError):
                        continue

                if month_records and is_data_all_zeros(month_records):
                    refetch_months.append(YearMonth(year, month))

    except Exception as e:
        print(f"Error checking for zero data: {e}")
        return []

    return refetch_months


def remove_duplicate_records(
    filename: Path, months_to_replace: List[YearMonth]
) -> None:
    """Remove existing records for specific months before adding new data."""
    if not filename.exists() or not months_to_replace:
        return

    try:
        # Read existing data
        with open(filename, "r", encoding="utf-8") as csvfile:
            lines = csvfile.readlines()

        # Separate header/comments from data
        header_lines = []
        data_lines = []

        for line in lines:
            if line.startswith("#") or line.startswith("hospital,"):
                header_lines.append(line)
            else:
                data_lines.append(line)

        # Filter out records for months being replaced
        months_to_remove = set(months_to_replace)
        filtered_lines = []

        if data_lines:
            reader = csv.DictReader(data_lines)
            fieldnames = reader.fieldnames

            for row in reader:
                try:
                    if (
                        YearMonth(int(row["year"]), int(row["month"]))
                        not in months_to_remove
                    ):
                        filtered_lines.append(row)
                except (ValueError, KeyError):
                    # Keep rows with invalid data
                    filtered_lines.append(row)

        # Write back the filtered data
        with open(filename, "w", newline="", encoding="utf-8") as csvfile:
            # Write headers/comments
            for line in header_lines:
                csvfile.write(line)

            # Write filtered data
            if filtered_lines and fieldnames:
                writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
                for row in filtered_lines:
                    writer.writerow(row)

        print(
            f"Removed existing records for months: {[f'{ym.year}-{ym.month:02d}' for ym in months_to_replace]}"
        )

    except Exception as e:
        print(f"Error removing duplicate records: {e}")


def append_to_csv(filename: Path, new_data: List[Dict[str, Any]]) -> None:
    """Append new data to existing CSV file."""
    if not new_data:
        return

    # Check if file exists and has data
    file_exists = filename.exists()

    fieldnames = ["hospital", "year", "month"] + [
        f.name for report in REPORTS for f in report.fields
    ]

    if file_exists:
        # Append to existing file
        with open(filename, "a", newline="", encoding="utf-8") as csvfile:
            writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
            for row in new_data:
                writer.writerow(row)
        print(f"Appended {len(new_data)} new records to {filename}")
    else:
        # Create new file with header
        export_to_csv(new_data, filename)


def collect_specific_months_data(
    months_to_fetch: List[YearMonth],
) -> List[Dict[str, Any]]:
    """Collect data for specific months."""
    all_records = []

    total_calls = len(months_to_fetch) * len(REPORTS)
    with tqdm(total=total_calls, unit="call") as pbar:
        for ym in months_to_fetch:
            year, month = ym.year, ym.month
            pbar.set_description(f"{ym}")
            month_data = fetch_month_data(year, month, pbar)

            for hospital, metrics in month_data.items():
                record: Dict[str, Any] = {
                    "hospital": hospital,
                    "year": year,
                    "month": month,
                }
                for report in REPORTS:
                    for f, default in report.field_defaults.items():
                        record[f] = metrics.get(f, default)
                all_records.append(record)

    return all_records


def export_to_csv(data: List[Dict[str, Any]], filename: Path) -> None:
    """Export data to CSV in wide format."""
    if not data:
        print("No data to export")
        return

    fieldnames = ["hospital", "year", "month"] + [
        f.name for report in REPORTS for f in report.fields
    ]

    with open(filename, "w", newline="", encoding="utf-8") as csvfile:
        writer = csv.DictWriter(csvfile, fieldnames=fieldnames)

        writer.writeheader()
        for row in data:
            writer.writerow(row)

    print(f"Data exported to {filename} ({len(data)} records)")


def _build_help() -> str:
    """Generate the --help text from Field descriptions."""
    intro = (
        "ICU Registry Data Collection Tool\n\n"
        "Default behavior: Incrementally fetch missing data from latest CSV date to "
        "current date. Use --from/--to to specify a range. Use --overwrite to re-fetch "
        "existing months.\n\n"
        "\b\nCSV fields emitted:\n  hospital, year, month"
    )
    sections = []
    for report in REPORTS:
        block = "\b\n" + "\n".join(
            f"  {f.name:<38} {f.description}" for f in report.fields
        )
        sections.append(block)
    return intro + "\n\n" + "\n\n".join(sections)


def determine_months_to_fetch(
    from_month: YearMonth | None,
    to_month: YearMonth | None,
    overwrite: bool,
    output: Path,
) -> list[YearMonth]:
    """Determine which months to fetch based on CLI flags."""

    # Determine start
    latest: YearMonth | None = None
    if from_month:
        start = from_month
    else:
        latest = last_month_in_file(output)
        if latest:
            start = latest.next()
        else:
            start = YearMonth(date.today().year, 1)

    # Determine end
    end = last_available_month()
    if to_month:
        end = min(to_month, end)

    if start > end:
        click.echo("No valid months to fetch")
        return []

    # Build candidates
    candidates = yearmonth_range(start, end)

    # In non-overwrite mode, skip months already in file (unless they have zero data)
    if not overwrite and output.exists():
        existing = get_existing_yearmonths(output)

        # Check recent existing months for zero data (refetch candidates)
        if latest and not from_month:
            recent = [ym for ym in existing if ym <= latest and ym >= start]
            # Also check the last few months before our range
            check_month = start
            for _ in range(3):
                if check_month.month == 1:
                    check_month = YearMonth(check_month.year - 1, 12)
                else:
                    check_month = YearMonth(check_month.year, check_month.month - 1)
                if check_month in existing:
                    recent.append(check_month)
            zero_data_refetch = find_zero_months_to_refetch(output, recent)
            # Prepend zero-data months that are before our range
            for ym in sorted(zero_data_refetch):
                if ym not in candidates:
                    candidates.insert(0, ym)

        # Filter out months already in file with good data
        already_in_file = [ym for ym in candidates if ym in existing]
        zero_data = find_zero_months_to_refetch(output, already_in_file)
        zero_set = set(zero_data)
        candidates = [ym for ym in candidates if ym not in existing or ym in zero_set]

    if not candidates:
        click.echo("No missing data - all up to date!")
        return []

    click.echo(f"Fetching: {[str(ym) for ym in candidates]}")
    return candidates


@click.command(help=_build_help())
@click.option(
    "--from", "from_month", type=YEAR_MONTH, default=None, help="Start month (YYYY-MM)"
)
@click.option(
    "--to", "to_month", type=YEAR_MONTH, default=None, help="End month (YYYY-MM)"
)
@click.option(
    "--overwrite", is_flag=True, help="Re-fetch months that already exist in the CSV"
)
@click.option(
    "--output",
    default="icu.csv",
    type=click.Path(path_type=Path),
    help="Output CSV file",
)
def main(
    from_month: YearMonth | None,
    to_month: YearMonth | None,
    overwrite: bool,
    output: Path,
):

    months_to_fetch = determine_months_to_fetch(from_month, to_month, overwrite, output)
    if not months_to_fetch:
        return

    data = collect_specific_months_data(months_to_fetch)

    if not data:
        click.echo("No data collected")
        return

    remove_duplicate_records(output, months_to_fetch)
    append_to_csv(output, data)

    hospitals = set(record["hospital"] for record in data)
    click.echo(
        f"Data collected for {len(hospitals)} hospitals across {len(months_to_fetch)} months"
    )


if __name__ == "__main__":
    main()
