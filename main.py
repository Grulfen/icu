import requests
import csv
import click
from dataclasses import dataclass
from pathlib import Path
from datetime import date
from typing import List, Dict, Any, Optional
from collections import defaultdict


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


def parse_mortality_data(data: Dict[str, Any]) -> Dict[str, Dict[str, float]]:
    """Parse mortality data and return hospital -> metrics dict."""
    if not data or "DetailedTable" not in data:
        return {}

    results = {}
    for row in data["DetailedTable"]["Rows"]:
        hospital = row[0]
        if hospital == "Sverige":  # Skip national summary
            continue

        percentage_str = row[1].replace(",", ".")
        count_str = row[2]

        try:
            percentage = float(percentage_str) if percentage_str else 0.0
            count = int(count_str) if count_str else 0

            results[hospital] = {
                "mortality_30day_pct": percentage,
                "mortality_30day_count": count,
            }
        except (ValueError, IndexError):
            continue

    return results


def parse_care_time_data(data: Dict[str, Any]) -> Dict[str, Dict[str, float]]:
    """Parse comprehensive ICU care time data and return hospital -> metrics dict."""
    if not data or "DetailedTable" not in data:
        return {}

    results = {}
    for row in data["DetailedTable"]["Rows"]:
        hospital = row[0]
        if hospital == "Sverige":  # Skip national summary
            continue

        try:
            # Parse all ICU time fields from prod_vardtid-sum
            total_admissions = int(row[1]) if row[1] else 0
            total_care_days_str = row[2].replace(",", ".").replace("\u00a0", "")
            total_care_days = float(total_care_days_str) if total_care_days_str else 0.0

            avg_days_str = row[3].replace(",", ".").replace("\u00a0", "")
            avg_days = float(avg_days_str) if avg_days_str else 0.0

            sd_days_str = row[4].replace(",", ".").replace("\u00a0", "")
            sd_days = float(sd_days_str) if sd_days_str else 0.0

            median_days_str = row[5].replace(",", ".").replace("\u00a0", "")
            median_days = float(median_days_str) if median_days_str else 0.0

            p25_days_str = row[6].replace(",", ".").replace("\u00a0", "")
            p25_days = float(p25_days_str) if p25_days_str else 0.0

            p75_days_str = row[7].replace(",", ".").replace("\u00a0", "")
            p75_days = float(p75_days_str) if p75_days_str else 0.0

            max_days_str = row[8].replace(",", ".").replace("\u00a0", "")
            max_days = float(max_days_str) if max_days_str else 0.0

            results[hospital] = {
                "total_admissions": total_admissions,
                "icu_total_care_days": total_care_days,
                "icu_avg_days": avg_days,
                "icu_sd_days": sd_days,
                "icu_median_days": median_days,
                "icu_p25_days": p25_days,
                "icu_p75_days": p75_days,
                "icu_max_days": max_days,
            }
        except (ValueError, IndexError):
            continue

    return results


def parse_average_data(
    data: Dict[str, Any], metric_name: str
) -> Dict[str, Dict[str, float]]:
    """Parse average data and return hospital -> metrics dict."""
    if not data or "DetailedTable" not in data:
        return {}

    results = {}
    for row in data["DetailedTable"]["Rows"]:
        hospital = row[0]
        if hospital == "Sverige":  # Skip national summary
            continue

        try:
            # Column 3 is average duration for ventilation/treatment reports
            avg_hours_str = row[3].replace(",", ".").replace("\u00a0", "")
            avg_hours = float(avg_hours_str) if avg_hours_str else 0.0

            results[hospital] = {metric_name: avg_hours}
        except (ValueError, IndexError):
            continue

    return results


def parse_treatment_data(
    data: Dict[str, Any], treatment_prefix: str
) -> Dict[str, Dict[str, float]]:
    """Parse treatment data (invasive/non-invasive vent, CRRT) and return hospital -> metrics dict."""
    if not data or "DetailedTable" not in data:
        return {}

    results = {}
    for row in data["DetailedTable"]["Rows"]:
        hospital = row[0]
        if hospital == "Sverige":  # Skip national summary
            continue

        try:
            # Column 2: Antal vtf. med åtg. (Number with treatment)
            with_treatment = int(row[2]) if row[2] else 0

            # Column 3: Total duration åtg. (Total duration)
            total_duration_str = row[3].replace(",", ".").replace("\u00a0", "")
            total_duration = float(total_duration_str) if total_duration_str else 0.0

            results[hospital] = {
                f"{treatment_prefix}_with_treatment": with_treatment,
                f"{treatment_prefix}_total_duration": total_duration,
            }
        except (ValueError, IndexError):
            continue

    return results


def parse_treatment_occurrence_data(
    data: Dict[str, Any], treatment_prefix: str
) -> Dict[str, Dict[str, Any]]:
    """Parse treatment occurrence data (-5 reports) returning occurrence count and avg duration."""
    if not data or "DetailedTable" not in data:
        return {}

    results = {}
    for row in data["DetailedTable"]["Rows"]:
        hospital = row[0]
        if hospital == "Sverige":
            continue

        try:
            # Column 2: Antal förekomster av åtg. (Number of treatment occurrences)
            occurrences = int(row[2]) if row[2] else 0

            # Column 3: Medelduration åtg. (Average duration per occurrence)
            avg_duration_str = row[3].replace(",", ".").replace("\u00a0", "")
            avg_duration = float(avg_duration_str) if avg_duration_str else 0.0

            results[hospital] = {
                f"{treatment_prefix}_occurrences": occurrences,
                f"{treatment_prefix}_avg_duration": avg_duration,
            }
        except (ValueError, IndexError):
            continue

    return results


def parse_readmission_data(data: Dict[str, Any]) -> Dict[str, Dict[str, float]]:
    """Parse readmission data and return hospital -> metrics dict."""
    if not data or "DetailedTable" not in data:
        return {}

    results = {}
    for row in data["DetailedTable"]["Rows"]:
        hospital = row[0]
        if hospital == "Sverige":  # Skip national summary
            continue

        try:
            # Parse readmission fields from kompl_aterin-index
            readmission_pct_str = row[1].replace(",", ".").replace("\u00a0", "")
            readmission_pct = float(readmission_pct_str) if readmission_pct_str else 0.0

            readmission_count = int(row[2]) if row[2] else 0
            index_admissions = int(row[3]) if row[3] else 0

            results[hospital] = {
                "readmission_72h_pct": readmission_pct,
                "readmission_72h_count": readmission_count,
                "readmission_72h_index_admissions": index_admissions,
            }
        except (ValueError, IndexError):
            continue

    return results


def fetch_month_data(year: int, month: int) -> Dict[str, Dict[str, float]]:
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

    print(f"Fetching data for {year}-{month:02d} ({start_date} to {end_date})")

    # Initialize combined data structure
    hospital_data = defaultdict(dict)

    # Fetch mortality data
    mortality_response = fetch_report_data("mort_mortalitet-30", start_date, end_date)
    mortality_data = parse_mortality_data(mortality_response)
    for hospital, metrics in mortality_data.items():
        hospital_data[hospital].update(metrics)

    # Fetch care time data
    care_time_response = fetch_report_data("prod_vardtid-sum", start_date, end_date)
    care_time_data = parse_care_time_data(care_time_response)
    for hospital, metrics in care_time_data.items():
        hospital_data[hospital].update(metrics)

    # Fetch invasive ventilation data
    invasive_vent_response = fetch_report_data("atgA05-4", start_date, end_date)
    invasive_vent_data = parse_treatment_data(invasive_vent_response, "invasive_vent")
    for hospital, metrics in invasive_vent_data.items():
        hospital_data[hospital].update(metrics)

    # Fetch non-invasive ventilation data
    noninvasive_vent_response = fetch_report_data("atgA07-4", start_date, end_date)
    noninvasive_vent_data = parse_treatment_data(
        noninvasive_vent_response, "noninvasive_vent"
    )
    for hospital, metrics in noninvasive_vent_data.items():
        hospital_data[hospital].update(metrics)

    # Fetch CRRT data
    crrt_response = fetch_report_data("atgD012-4", start_date, end_date)
    crrt_data = parse_treatment_data(crrt_response, "crrt")
    for hospital, metrics in crrt_data.items():
        hospital_data[hospital].update(metrics)

    # Fetch invasive ventilation occurrence data
    invasive_vent_occ_response = fetch_report_data("atgA05-5", start_date, end_date)
    invasive_vent_occ_data = parse_treatment_occurrence_data(
        invasive_vent_occ_response, "invasive_vent"
    )
    for hospital, metrics in invasive_vent_occ_data.items():
        hospital_data[hospital].update(metrics)

    # Fetch non-invasive ventilation occurrence data
    noninvasive_vent_occ_response = fetch_report_data("atgA07-5", start_date, end_date)
    noninvasive_vent_occ_data = parse_treatment_occurrence_data(
        noninvasive_vent_occ_response, "noninvasive_vent"
    )
    for hospital, metrics in noninvasive_vent_occ_data.items():
        hospital_data[hospital].update(metrics)

    # Fetch CRRT occurrence data
    crrt_occ_response = fetch_report_data("atgD012-5", start_date, end_date)
    crrt_occ_data = parse_treatment_occurrence_data(crrt_occ_response, "crrt")
    for hospital, metrics in crrt_occ_data.items():
        hospital_data[hospital].update(metrics)

    # Fetch readmission data
    readmission_response = fetch_report_data("kompl_aterin-index", start_date, end_date)
    readmission_data = parse_readmission_data(readmission_response)
    for hospital, metrics in readmission_data.items():
        hospital_data[hospital].update(metrics)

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
        for field in numeric_fields:
            value = record.get(field, 0)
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

    fieldnames = [
        "hospital",
        "year",
        "month",
        # Mortality fields
        "mortality_30day_pct",
        "mortality_30day_count",
        # ICU time fields
        "total_admissions",
        "icu_total_care_days",
        "icu_avg_days",
        "icu_sd_days",
        "icu_median_days",
        "icu_p25_days",
        "icu_p75_days",
        "icu_max_days",
        # Invasive ventilation fields
        "invasive_vent_with_treatment",
        "invasive_vent_total_duration",
        "invasive_vent_occurrences",
        "invasive_vent_avg_duration",
        # Non-invasive ventilation fields
        "noninvasive_vent_with_treatment",
        "noninvasive_vent_total_duration",
        "noninvasive_vent_occurrences",
        "noninvasive_vent_avg_duration",
        # CRRT fields
        "crrt_with_treatment",
        "crrt_total_duration",
        "crrt_occurrences",
        "crrt_avg_duration",
        # Readmission fields
        "readmission_72h_pct",
        "readmission_72h_count",
        "readmission_72h_index_admissions",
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

    for ym in months_to_fetch:
        year, month = ym.year, ym.month
        month_data = fetch_month_data(year, month)

        for hospital, metrics in month_data.items():
            record = {
                "hospital": hospital,
                "year": year,
                "month": month,
                # Mortality fields
                "mortality_30day_pct": metrics.get("mortality_30day_pct", 0.0),
                "mortality_30day_count": metrics.get("mortality_30day_count", 0),
                # ICU time fields
                "total_admissions": metrics.get("total_admissions", 0),
                "icu_total_care_days": metrics.get("icu_total_care_days", 0.0),
                "icu_avg_days": metrics.get("icu_avg_days", 0.0),
                "icu_sd_days": metrics.get("icu_sd_days", 0.0),
                "icu_median_days": metrics.get("icu_median_days", 0.0),
                "icu_p25_days": metrics.get("icu_p25_days", 0.0),
                "icu_p75_days": metrics.get("icu_p75_days", 0.0),
                "icu_max_days": metrics.get("icu_max_days", 0.0),
                # Invasive ventilation fields
                "invasive_vent_with_treatment": metrics.get(
                    "invasive_vent_with_treatment", 0
                ),
                "invasive_vent_total_duration": metrics.get(
                    "invasive_vent_total_duration", 0.0
                ),
                # Non-invasive ventilation fields
                "noninvasive_vent_with_treatment": metrics.get(
                    "noninvasive_vent_with_treatment", 0
                ),
                "noninvasive_vent_total_duration": metrics.get(
                    "noninvasive_vent_total_duration", 0.0
                ),
                # CRRT fields
                "crrt_with_treatment": metrics.get("crrt_with_treatment", 0),
                "crrt_total_duration": metrics.get("crrt_total_duration", 0.0),
                # Treatment occurrence fields
                "invasive_vent_occurrences": metrics.get(
                    "invasive_vent_occurrences", 0
                ),
                "invasive_vent_avg_duration": metrics.get(
                    "invasive_vent_avg_duration", 0.0
                ),
                "noninvasive_vent_occurrences": metrics.get(
                    "noninvasive_vent_occurrences", 0
                ),
                "noninvasive_vent_avg_duration": metrics.get(
                    "noninvasive_vent_avg_duration", 0.0
                ),
                "crrt_occurrences": metrics.get("crrt_occurrences", 0),
                "crrt_avg_duration": metrics.get("crrt_avg_duration", 0.0),
                # Readmission fields
                "readmission_72h_pct": metrics.get("readmission_72h_pct", 0.0),
                "readmission_72h_count": metrics.get("readmission_72h_count", 0),
                "readmission_72h_index_admissions": metrics.get(
                    "readmission_72h_index_admissions", 0
                ),
            }
            all_records.append(record)

    return all_records


def export_to_csv(data: List[Dict[str, Any]], filename: Path) -> None:
    """Export data to CSV in wide format."""
    if not data:
        print("No data to export")
        return

    fieldnames = [
        "hospital",
        "year",
        "month",
        # Mortality fields
        "mortality_30day_pct",
        "mortality_30day_count",
        # ICU time fields
        "total_admissions",
        "icu_total_care_days",
        "icu_avg_days",
        "icu_sd_days",
        "icu_median_days",
        "icu_p25_days",
        "icu_p75_days",
        "icu_max_days",
        # Invasive ventilation fields
        "invasive_vent_with_treatment",
        "invasive_vent_total_duration",
        "invasive_vent_occurrences",
        "invasive_vent_avg_duration",
        # Non-invasive ventilation fields
        "noninvasive_vent_with_treatment",
        "noninvasive_vent_total_duration",
        "noninvasive_vent_occurrences",
        "noninvasive_vent_avg_duration",
        # CRRT fields
        "crrt_with_treatment",
        "crrt_total_duration",
        "crrt_occurrences",
        "crrt_avg_duration",
        # Readmission fields
        "readmission_72h_pct",
        "readmission_72h_count",
        "readmission_72h_index_admissions",
    ]

    with open(filename, "w", newline="", encoding="utf-8") as csvfile:
        writer = csv.DictWriter(csvfile, fieldnames=fieldnames)

        writer.writeheader()
        for row in data:
            writer.writerow(row)

    print(f"Data exported to {filename} ({len(data)} records)")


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


@click.command()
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
    """ICU Registry Data Collection Tool

    Default behavior: Incrementally fetch missing data from latest CSV date to current date.
    Use --from/--to to specify a range. Use --overwrite to re-fetch existing months.

    \b
    CSV fields emitted:
      hospital, year, month

    \b
      mortality_30day_pct      30-day mortality rate (%)
      mortality_30day_count    Deaths within 30 days

    \b
      total_admissions         Total ICU admissions
      icu_total_care_days      Sum of all ICU care days
      icu_avg_days             Mean ICU stay (days)
      icu_sd_days              Std dev of ICU stay
      icu_median_days          Median ICU stay
      icu_p25_days             25th percentile of ICU stay
      icu_p75_days             75th percentile of ICU stay
      icu_max_days             Longest ICU stay

    \b
      invasive_vent_with_treatment  Patients with invasive ventilation
      invasive_vent_total_duration  Total hours across all patients
      invasive_vent_occurrences     Number of ventilation episodes
      invasive_vent_avg_duration    Mean hours per episode

    \b
      noninvasive_vent_with_treatment  Patients with non-invasive ventilation
      noninvasive_vent_total_duration  Total hours across all patients
      noninvasive_vent_occurrences     Number of ventilation episodes
      noninvasive_vent_avg_duration    Mean hours per episode

    \b
      crrt_with_treatment   Patients who received CRRT
      crrt_total_duration   Total CRRT hours across all patients
      crrt_occurrences      Number of CRRT episodes
      crrt_avg_duration     Mean hours per episode

    \b
      readmission_72h_pct               72-hour readmission rate (%)
      readmission_72h_count             Readmissions within 72 hours
      readmission_72h_index_admissions  Index admissions
    """

    months_to_fetch = determine_months_to_fetch(from_month, to_month, overwrite, output)
    if not months_to_fetch:
        return

    click.echo(
        f"This will make {len(months_to_fetch) * 9} API calls ({len(months_to_fetch)} months × 9 report types)"
    )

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
